#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
restore_garmin_tokens.py - Ricostruisce ~/.garminconnect nel cloud dal segreto GARMIN_TOKENS_B64.

Il segreto (variabile d'ambiente dell'ambiente cloud, mai nel repository) puo' essere:
  - la stringa prodotta da garth  `client.dumps()`  (base64 di un JSON con i token OAuth1/OAuth2);
  - il base64 di uno zip o tar.gz della cartella ~/.garminconnect del PC;
  - il base64 di un JSON {nome_file: contenuto} (es. oauth1_token.json, oauth2_token.json).
Non stampa mai il contenuto del segreto (DEC-017).

Uso:  python cloud/restore_garmin_tokens.py [--token-dir ~/.garminconnect]
Esce con 0 se la cartella contiene i token, 2 altrimenti.
"""
import argparse, base64, io, json, os, sys, tarfile, zipfile
from pathlib import Path

def log(*a): print(*a, file=sys.stderr)

def restore(raw, token_dir):
    raw = raw.strip()
    if not raw:
        log("GARMIN_TOKENS_B64 assente o vuota."); return False
    if len(raw) < 100:
        log(f"GARMIN_TOKENS_B64 troppo corta ({len(raw)} caratteri): sembra un segnaposto, non un token.")
        return False
    token_dir.mkdir(parents=True, exist_ok=True)
    # 1) formato garth (client.dumps): lo riconosce la libreria stessa
    try:
        from garminconnect import Garmin
        g = Garmin()
        g.client.loads(raw)
        g.client.dump(str(token_dir))
        log("Token Garmin ripristinati (formato garth).")
        return True
    except Exception as e:  # noqa: BLE001
        log(f"Non e' nel formato garth ({type(e).__name__}); provo zip/tar/json.")
    try:
        data = base64.b64decode(raw + "=" * (-len(raw) % 4))
    except Exception as e:  # noqa: BLE001
        log("Base64 non valido:", type(e).__name__); return False
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for n in zf.namelist():
                if n.endswith("/"): continue
                (token_dir / Path(n).name).write_bytes(zf.read(n))
        log("Token Garmin ripristinati (zip).")
    elif data[:2] == b"\x1f\x8b":
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
            for m in tf.getmembers():
                if not m.isfile(): continue
                f = tf.extractfile(m)
                (token_dir / Path(m.name).name).write_bytes(f.read())
        log("Token Garmin ripristinati (tar.gz).")
    else:
        try:
            obj = json.loads(data.decode("utf-8"))
        except Exception:  # noqa: BLE001
            log("Formato del segreto non riconosciuto."); return False
        if isinstance(obj, dict) and all(isinstance(v, str) for v in obj.values()):
            for name, content in obj.items():
                (token_dir / Path(name).name).write_text(content, encoding="utf-8")
        else:
            (token_dir / "oauth2_token.json").write_text(json.dumps(obj), encoding="utf-8")
        log("Token Garmin ripristinati (json).")
    return True

def main():
    ap = argparse.ArgumentParser(description="Ripristina ~/.garminconnect da GARMIN_TOKENS_B64")
    ap.add_argument("--token-dir", default=os.path.join(os.path.expanduser("~"), ".garminconnect"))
    args = ap.parse_args()
    token_dir = Path(args.token_dir)
    ok = restore(os.environ.get("GARMIN_TOKENS_B64", ""), token_dir)
    files = sorted(p.name for p in token_dir.glob("*")) if token_dir.exists() else []
    log(f"Cartella {token_dir}: {len(files)} file" + (f" ({', '.join(files)})" if files else ""))
    if not ok or not files:
        return 2
    for p in token_dir.iterdir():
        os.chmod(p, 0o600)
    return 0

if __name__ == "__main__":
    sys.exit(main())
