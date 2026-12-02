#!/usr/bin/env python3
"""Ricrea ~/.garminconnect nel cloud dalla variabile GARMIN_TOKENS_B64.

La variabile contiene, in base64, un JSON {nome_file: contenuto} con i file della
cartella .garminconnect del PC. Non stampa mai i contenuti.
"""
import base64, json, os, sys
from pathlib import Path

raw = os.getenv("GARMIN_TOKENS_B64", "").strip()
if not raw:
    print("GARMIN_TOKENS_B64 assente", file=sys.stderr); sys.exit(2)
files = json.loads(base64.b64decode(raw).decode("utf-8"))
dest = Path.home() / ".garminconnect"
dest.mkdir(parents=True, exist_ok=True)
for name, content in files.items():
    if isinstance(content, dict):          # ConvertTo-Json di PowerShell: testo nel campo "value"
        content = content.get("value", "")
    p = dest / Path(name).name
    p.write_text(content, encoding="utf-8")
    os.chmod(p, 0o600)
print(f"Token Garmin ripristinati: {len(files)} file in {dest}", file=sys.stderr)
