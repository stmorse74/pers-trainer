#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
garmin_wellness.py - Scarica i dati "wellness" giornalieri da Garmin Connect
(sonno, HRV notturna, FC a riposo, Body Battery, stress, SpO2, respiro) in
wellness.csv (upsert per data), con la stessa logica di peso.csv.

Usa la libreria `garminconnect` (>=0.3), che gestisce da sola l'anti-bot
Cloudflare (curl_cffi + ua-generator) e NON dipende piu' da garth.

Uso (dal TUO PC, NON da Cowork):
  1) Installazione una tantum:
       py -m pip install --upgrade garminconnect
  2) Primo login (una tantum; salva il TOKEN in %USERPROFILE%\.garminconnect):
       py garmin_wellness.py --login
     Chiede email, password ed eventuale codice MFA (email/app).
     ATTENZIONE 429: se ricevi "Too Many Requests" e' un blocco IP temporaneo.
     NON ritentare a raffica: aspetta (anche qualche ora) o cambia rete (hotspot).
  3) Uso normale (ultimi 7 giorni -> wellness.csv):
       py garmin_wellness.py

  Opzioni:
     --days N            giorni indietro (default 7)
     --date YYYY-MM-DD   solo quel giorno
     --out PERCORSO      CSV di destinazione (default: wellness.csv accanto allo script)
     --token-dir PERC    cartella token (default %USERPROFILE%\.garminconnect)
"""
import argparse, csv, os, sys, datetime as dt

CSV_HEADER = [
    "data", "sonno_h", "sonno_score", "deep_h", "light_h", "rem_h", "awake_h",
    "hrv_notte", "hrv_status", "fc_riposo", "stress_medio",
    "bb_max", "bb_min", "spo2_notte", "resp_notte", "note",
]


def log(*a):
    print(*a, file=sys.stderr)


def hours(seconds):
    if seconds in (None, ""):
        return ""
    try:
        return round(float(seconds) / 3600.0, 2)
    except (TypeError, ValueError):
        return ""


def safe(d, *keys, default=""):
    cur = d
    for k in keys:
        if isinstance(cur, dict) and k in cur and cur[k] is not None:
            cur = cur[k]
        else:
            return default
    return cur


def _prompt_mfa():
    return input("Codice MFA (ricevuto via email/app): ").strip()


def do_login(email, pw, token_dir):
    from garminconnect import Garmin
    os.makedirs(token_dir, exist_ok=True)
    g = Garmin(email=email, password=pw, prompt_mfa=_prompt_mfa)
    g.login(token_dir)                 # autentica (MFA via prompt) e SALVA il token
    return g


def make_client(token_dir):
    from garminconnect import Garmin
    g = Garmin()
    g.login(token_dir)                 # resume dai token salvati (nessun login SSO)
    return g


def fetch_day(g, date):
    row = {k: "" for k in CSV_HEADER}
    row["data"] = date

    # --- Sonno ---
    try:
        s = g.get_sleep_data(date) or {}
        dto = safe(s, "dailySleepDTO", default={}) or {}
        row["sonno_h"] = hours(safe(dto, "sleepTimeSeconds"))
        row["deep_h"] = hours(safe(dto, "deepSleepSeconds"))
        row["light_h"] = hours(safe(dto, "lightSleepSeconds"))
        row["rem_h"] = hours(safe(dto, "remSleepSeconds"))
        row["awake_h"] = hours(safe(dto, "awakeSleepSeconds"))
        row["sonno_score"] = safe(dto, "sleepScores", "overall", "value")
    except Exception as e:
        log(f"WARN sonno {date}:", e)

    # --- HRV notturna ---
    try:
        h = g.get_hrv_data(date) or {}
        row["hrv_notte"] = safe(h, "hrvSummary", "lastNightAvg")
        row["hrv_status"] = safe(h, "hrvSummary", "status")
    except Exception as e:
        log(f"WARN hrv {date}:", e)

    # --- Riepilogo giornaliero: FC riposo, stress, Body Battery, SpO2, respiro ---
    try:
        u = g.get_stats(date) or {}
        row["fc_riposo"] = safe(u, "restingHeartRate")
        row["stress_medio"] = safe(u, "averageStressLevel")
        row["bb_max"] = safe(u, "bodyBatteryHighestValue")
        row["bb_min"] = safe(u, "bodyBatteryLowestValue")
        row["spo2_notte"] = safe(u, "averageSpo2") or safe(u, "averageSpO2")
        row["resp_notte"] = (safe(u, "avgWakingRespirationValue")
                             or safe(u, "avgSleepRespirationValue"))
    except Exception as e:
        log(f"WARN stats {date}:", e)

    return row


def load_csv(path):
    rows = {}
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                key = (r.get("data") or "").strip()
                if key and not key.startswith("#"):
                    rows[key] = r
    return rows


def write_csv(path, rows):
    ordered = sorted(rows.values(), key=lambda r: r.get("data", ""))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_HEADER)
        w.writeheader()
        for r in ordered:
            w.writerow({k: r.get(k, "") for k in CSV_HEADER})


def main():
    ap = argparse.ArgumentParser(description="Scarica wellness Garmin -> wellness.csv")
    ap.add_argument("--login", action="store_true", help="Primo login e salvataggio token")
    ap.add_argument("--days", type=int, default=7, help="Giorni indietro (default 7)")
    ap.add_argument("--date", help="Solo questo giorno (YYYY-MM-DD)")
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "wellness.csv"))
    ap.add_argument("--token-dir", default=os.path.join(
        os.path.expanduser("~"), ".garminconnect"))
    args = ap.parse_args()

    try:
        import garminconnect  # noqa: F401
    except ImportError:
        log("garminconnect non installato. Esegui:  py -m pip install --upgrade garminconnect")
        return 2

    if args.login:
        log("Login Garmin Connect (le credenziali NON vengono salvate, solo il token).")
        email = input("Email Garmin: ").strip()
        import getpass
        pw = getpass.getpass("Password Garmin: ")
        try:
            do_login(email, pw, args.token_dir)
        except Exception as e:
            log("Login fallito:", e)
            log("Se e' un 429/IP rate limit: aspetta qualche ora o usa un'altra rete (hotspot).")
            log("Non ritentare a raffica: peggiora il blocco.")
            return 2
        log(f"OK. Token salvato in {args.token_dir}")
        return 0

    try:
        g = make_client(args.token_dir)
    except Exception:
        log("Sessione assente o scaduta. Esegui prima:  py garmin_wellness.py --login")
        return 2

    if args.date:
        dates = [args.date]
    else:
        today = dt.date.today()
        dates = [(today - dt.timedelta(days=i)).isoformat()
                 for i in range(args.days, -1, -1)]

    rows = load_csv(args.out)
    for d in dates:
        try:
            row = fetch_day(g, d)
        except Exception as e:
            log(f"WARN giorno {d}:", e)
            continue
        rows[d] = row
        log(f"{d}  sonno={row['sonno_h']}h score={row['sonno_score']}  "
            f"HRV={row['hrv_notte']}  FCrip={row['fc_riposo']}  "
            f"stress={row['stress_medio']}  BB={row['bb_max']}/{row['bb_min']}")
    write_csv(args.out, rows)
    log(f"Scritto {args.out} ({len(rows)} giorni totali).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
