#!/usr/bin/env python3
"""Ricrea ~/.garminconnect nel cloud.

Due fonti possibili, stesso formato JSON {nome_file: contenuto} con i file della
cartella .garminconnect:
  - la variabile GARMIN_TOKENS_B64 (JSON in base64, caricata a mano dopo un login sul PC);
  - il file indicato da --from-file (JSON in chiaro: il token salvato a fine giro da
    cloud/garmin_save.py e conservato in DRIVE/_auth come garmin_token_*.json).

Garmin ruota il refresh token a ogni rinnovo: quello vecchio smette di valere. Per questo
con --source auto (default) si usa la fonte con il token emesso PIU' DI RECENTE (campo iat
del token di accesso). A parita' o se la data non si legge, vince il file.

Non stampa mai i contenuti: solo fonte scelta e data di emissione.

Uso:
  python cloud/garmin_restore.py [--from-file SCRATCH/garmin_token.json] [--source auto|file|env]
Uscita: 0 ok, 2 nessuna fonte utilizzabile.
"""
import argparse, base64, hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

DEST = Path.home() / ".garminconnect"
MARKER = ".restored_sha256"          # impronta di cio' che e' stato ripristinato (per garmin_save.py)


def log(*a):
    print(*a, file=sys.stderr)


def normalize(files):
    """{nome: contenuto} con contenuto sempre testo (ConvertTo-Json di PowerShell usa {"value": ...})."""
    out = {}
    for name, content in files.items():
        if isinstance(content, dict):
            content = content.get("value", "")
        out[Path(name).name] = content if isinstance(content, str) else json.dumps(content)
    return out


def issued_at(files):
    """Data di emissione (epoch) del token di accesso, 0 se non leggibile."""
    best = 0
    for content in files.values():
        try:
            tok = json.loads(content).get("di_token") or ""
            payload = tok.split(".")[1]
            payload += "=" * (-len(payload) % 4)
            claims = json.loads(base64.urlsafe_b64decode(payload))
            best = max(best, int(claims.get("iat") or 0))
        except Exception:
            continue
    return best


def fingerprint(files):
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(name.encode("utf-8")); h.update(b"\0")
        h.update(files[name].encode("utf-8")); h.update(b"\0")
    return h.hexdigest()


def load_env():
    raw = os.getenv("GARMIN_TOKENS_B64", "").strip()
    if not raw:
        return None
    try:
        return normalize(json.loads(base64.b64decode(raw).decode("utf-8")))
    except Exception:
        log("GARMIN_TOKENS_B64 presente ma non leggibile")
        return None


def load_file(path):
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        log(f"File token assente: {p.name}")
        return None
    try:
        return normalize(json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        log(f"File token non leggibile: {p.name}")
        return None


def fmt(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%d/%m/%Y %H:%M UTC") if ts else "data non leggibile"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-file", help="JSON {nome: contenuto} scaricato da DRIVE/_auth")
    ap.add_argument("--source", choices=["auto", "file", "env"], default="auto")
    args = ap.parse_args()

    sources = {}
    if args.source in ("auto", "file"):
        f = load_file(args.from_file)
        if f:
            sources["file"] = f
    if args.source in ("auto", "env"):
        e = load_env()
        if e:
            sources["env"] = e
    if not sources:
        log("Nessun token Garmin disponibile (ne' file ne' GARMIN_TOKENS_B64)")
        return 2

    for name, files in sources.items():
        log(f"Fonte {name}: {len(files)} file, token emesso il {fmt(issued_at(files))}")
    # il piu' recente vince; a parita' vince il file (ordine di inserimento: file, poi env)
    chosen = max(sources, key=lambda n: (issued_at(sources[n]), n == "file"))
    files = sources[chosen]

    DEST.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, content in files.items():
        p = DEST / name
        p.write_text(content, encoding="utf-8")
        os.chmod(p, 0o600)
    (DEST / MARKER).write_text(fingerprint(files), encoding="utf-8")
    log(f"Token Garmin ripristinati dalla fonte '{chosen}': {len(files)} file in {DEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
