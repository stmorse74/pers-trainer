#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
withings_weight.py - Legge le pesate dall'API ufficiale Withings e le aggiunge a peso.csv
(formato TrainerStefano: data,kg,note), con le stesse regole di mfp_weight_export.py:
preserva i commenti '#', non sovrascrive le date gia' presenti, aggiunge solo le nuove.

Sostituisce MyFitnessPal come fonte del peso per la versione cloud (sessione 16, The Core).
Solo libreria standard: nessuna dipendenza.

AUTENTICAZIONE (OAuth2 Withings)
  Serve un'app sviluppatore su developer.withings.com (client_id e client_secret).
  1) Una tantum, sul PC:
       py withings_weight.py --init
     Apre il link di autorizzazione, incolli il "code" ricevuto, salva il refresh token.
  2) Uso normale:
       py withings_weight.py --csv peso.csv
  Credenziali lette da variabili d'ambiente oppure dal file _auth/withings_app.json
  (mai nel codice, mai nel repository):
       WITHINGS_CLIENT_ID, WITHINGS_CLIENT_SECRET, WITHINGS_REDIRECT_URI
       WITHINGS_REFRESH_TOKEN  (oppure file indicato da --token-file)
  ATTENZIONE: Withings ruota il refresh token a ogni rinnovo. Lo script scrive sempre
  il NUOVO refresh token in --token-file (default withings_token.json): chi lo esegue
  deve conservarlo per il giro successivo, altrimenti l'accesso va riautorizzato.
"""
import argparse, json, os, sys, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TOKEN_URL = "https://wbsapi.withings.net/v2/oauth2"
MEASURE_URL = "https://wbsapi.withings.net/measure"
AUTH_URL = "https://account.withings.com/oauth2_user/authorize2"
RECHECK_DAYS = 7
HISTORY_START = "2026-05-01"


def log(*a):
    print(*a, file=sys.stderr)


APP_FILE = os.path.join("_auth", "withings_app.json")


def env(name):
    """Prima la variabile d'ambiente, poi il file _auth/withings_app.json (fuori dal repository)."""
    v = os.getenv(name, "").strip().strip('"').strip("'")
    if not v and os.path.exists(APP_FILE):
        with open(APP_FILE, encoding="utf-8-sig") as f:
            v = str(json.load(f).get(name, "")).strip().strip('"').strip("'")
    if not v:
        log(f"Valore mancante: {name} (variabile d'ambiente o {APP_FILE})")
        sys.exit(2)
    return v


def post(url, data, token=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode())
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.loads(r.read().decode())
    if body.get("status") != 0:
        raise RuntimeError(f"Withings status {body.get('status')}: {body.get('error', '')}")
    return body["body"]


def save_token(path, body):
    Path(path).write_text(json.dumps({
        "refresh_token": body["refresh_token"],
        "userid": body.get("userid"),
        "aggiornato": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }, indent=2), encoding="utf-8")


def load_refresh_token(path):
    if os.getenv("WITHINGS_REFRESH_TOKEN"):
        return os.getenv("WITHINGS_REFRESH_TOKEN").strip()
    p = Path(path)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))["refresh_token"]
    log("Refresh token assente: esegui prima  py withings_weight.py --init")
    sys.exit(2)


def do_init(token_file):
    cid, redirect = env("WITHINGS_CLIENT_ID"), env("WITHINGS_REDIRECT_URI")
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": cid, "redirect_uri": redirect,
        "scope": "user.metrics", "state": "pers-trainer"})
    print("Apri questo link, autorizza e copia il parametro 'code' dall'indirizzo di ritorno:")
    print(url)
    code = input("code: ").strip()
    body = post(TOKEN_URL, {
        "action": "requesttoken", "grant_type": "authorization_code",
        "client_id": cid, "client_secret": env("WITHINGS_CLIENT_SECRET"),
        "code": code, "redirect_uri": redirect})
    save_token(token_file, body)
    log(f"OK. Refresh token salvato in {token_file}")
    return 0


def access_token(token_file):
    body = post(TOKEN_URL, {
        "action": "requesttoken", "grant_type": "refresh_token",
        "client_id": env("WITHINGS_CLIENT_ID"),
        "client_secret": env("WITHINGS_CLIENT_SECRET"),
        "refresh_token": load_refresh_token(token_file)})
    save_token(token_file, body)          # il refresh token ruota: va conservato
    return body["access_token"]


def fetch_weights(token, start, end):
    """{iso_date: kg} con l'ultima pesata del giorno."""
    out, offset = {}, None
    while True:
        data = {"action": "getmeas", "meastype": 1, "category": 1,
                "startdate": int(datetime.combine(start, datetime.min.time()).timestamp()),
                "enddate": int(datetime.combine(end + timedelta(days=1), datetime.min.time()).timestamp())}
        if offset:
            data["offset"] = offset
        body = post(MEASURE_URL, data, token)
        for grp in sorted(body.get("measuregrps", []), key=lambda g: g["date"]):
            for m in grp.get("measures", []):
                if m.get("type") == 1:
                    d = datetime.fromtimestamp(grp["date"]).date().isoformat()
                    out[d] = round(m["value"] * (10 ** m["unit"]), 1)
        if not body.get("more"):
            return out
        offset = body.get("offset")


def read_existing(csv_path):
    comments, data = [], {}
    if csv_path.exists():
        for line in csv_path.read_text(encoding="utf-8").splitlines():
            t = line.strip()
            if not t:
                continue
            if t.startswith("#"):
                comments.append(t); continue
            parts = [c.strip() for c in t.split(",")]
            if parts[0].lower() in ("data", "date"):
                continue
            try:
                d = date.fromisoformat(parts[0]); kg = float(parts[1].replace(",", "."))
            except (ValueError, IndexError):
                continue
            data[d.isoformat()] = (round(kg, 1), parts[2] if len(parts) >= 3 else "")
    return comments, data


def write_csv(csv_path, comments, data):
    lines = ["data,kg,note"] + comments + [
        f"{d},{data[d][0]:.1f},{data[d][1]}" for d in sorted(data)]
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Pesate Withings -> peso.csv")
    ap.add_argument("--init", action="store_true", help="Autorizzazione iniziale (una tantum)")
    ap.add_argument("--csv", default="peso.csv", help="peso.csv da aggiornare")
    ap.add_argument("--token-file", default="withings_token.json")
    args = ap.parse_args()

    if args.init:
        try:
            return do_init(args.token_file)
        except Exception as e:  # noqa: BLE001
            log("Autorizzazione non riuscita:", e)
            log("Se dice 'invalid client id/secret': controlla il secret in", APP_FILE,
                "e rilancia --init (il code precedente non vale piu').")
            return 3

    csv_path = Path(args.csv)
    comments, existing = read_existing(csv_path)
    start = (max(date.fromisoformat(d) for d in existing) - timedelta(days=RECHECK_DAYS)
             if existing else date.fromisoformat(HISTORY_START))
    try:
        token = access_token(args.token_file)
        weights = fetch_weights(token, start, date.today())
    except Exception as e:  # noqa: BLE001
        log("Errore Withings:", e)
        return 3
    new = 0
    for d, kg in weights.items():
        if d not in existing:              # non sovrascrive date e note esistenti
            existing[d] = (kg, "withings"); new += 1
    write_csv(csv_path, comments, existing)
    log(f"Nuove pesate: {new} | Totale: {len(existing)} | File: {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
