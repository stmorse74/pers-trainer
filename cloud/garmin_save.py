#!/usr/bin/env python3
"""Impacchetta ~/.garminconnect in un file, per non perdere il token ruotato da Garmin.

Garmin ruota il refresh token a ogni rinnovo e la libreria garminconnect riscrive
garmin_tokens.json nella cartella dei token. Nel cloud il contenitore e' usa e getta:
senza questo passo il token nuovo si perde e il giro del giorno dopo fallisce
(400 invalid_grant, poi 401).

Uso nel cloud, dopo gli script Garmin:
  python cloud/garmin_save.py --out SCRATCH/garmin_token.json
  -> JSON in chiaro {nome_file: contenuto}, da caricare in DRIVE/_auth come
     garmin_token_<AAAAMMGG_HHMM>.json

Uso sul PC, dopo un nuovo login (py scripts/garmin_wellness.py --login):
  py cloud/garmin_save.py --b64-out garmin_b64.txt
  -> il testo del file e' il nuovo valore della variabile GARMIN_TOKENS_B64 dell'ambiente
     cloud. Cancella il file dopo averlo copiato.

Non stampa mai i contenuti. Uscita:
  0 = file scritto, token diverso da quello ripristinato a inizio giro (da caricare)
  3 = token identico a quello ripristinato: nessun file scritto, niente da caricare
  2 = cartella dei token assente o vuota
"""
import argparse, base64, hashlib, json, os, sys
from pathlib import Path

SRC = Path.home() / ".garminconnect"
MARKER = ".restored_sha256"


def log(*a):
    print(*a, file=sys.stderr)


def fingerprint(files):
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(name.encode("utf-8")); h.update(b"\0")
        h.update(files[name].encode("utf-8")); h.update(b"\0")
    return h.hexdigest()


def write_private(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="JSON in chiaro {nome: contenuto} (per DRIVE/_auth)")
    ap.add_argument("--b64-out", help="stesso JSON in base64 (valore di GARMIN_TOKENS_B64)")
    ap.add_argument("--token-dir", default=str(SRC))
    args = ap.parse_args()
    if not args.out and not args.b64_out:
        ap.error("indica --out oppure --b64-out")

    src = Path(args.token_dir)
    files = {}
    if src.is_dir():
        for p in sorted(src.iterdir()):
            if p.is_file() and not p.is_symlink() and not p.name.startswith("."):
                files[p.name] = p.read_text(encoding="utf-8")
    if not files:
        log(f"Nessun token in {src}")
        return 2

    marker = src / MARKER
    if args.out and marker.is_file() and marker.read_text(encoding="utf-8").strip() == fingerprint(files):
        log("Token Garmin invariato rispetto al ripristino: niente da salvare")
        return 3

    payload = json.dumps(files)
    if args.out:
        write_private(args.out, payload)
        log(f"Token Garmin salvati: {len(files)} file in {Path(args.out).name} (da caricare in DRIVE/_auth)")
    if args.b64_out:
        write_private(args.b64_out, base64.b64encode(payload.encode("utf-8")).decode("ascii"))
        log(f"Valore per GARMIN_TOKENS_B64 scritto in {Path(args.b64_out).name}: copialo e cancella il file")
    return 0


if __name__ == "__main__":
    sys.exit(main())
