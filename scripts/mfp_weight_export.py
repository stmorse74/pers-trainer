#!/usr/bin/env python3
"""
mfp_weight_export.py - Scarica le PESATE da MyFitnessPal e le accumula in peso.csv
(formato TrainerStefano: data,kg,note). Versione adattata per il progetto:
- scrive nella FONTE UNICA peso.csv (non in un file separato);
- preserva le righe di commento '#' e le pesate gia' presenti;
- NON sovrascrive le date gia' registrate (le note manuali restano), aggiunge solo le nuove.
AUTH: niente email/password; usa i cookie del browser loggato su myfitnesspal.com
      (Firefox consigliato su Windows). I cookie scadono: rifare login quando serve.
NOTA: l'account MFP deve essere in unita' METRICHE (kg). Dipendenze: pip install myfitnesspal
"""
import os, sys, csv, json, logging
from pathlib import Path
from datetime import date, timedelta
import myfitnesspal

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / "mfp_config.json"
RECHECK_DAYS = 7
LOG_PATH = SCRIPT_DIR / "mfp_weight_export.log"
logging.basicConfig(level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler(sys.stdout)])
log = logging.getLogger("mfp_weight")

def load_config() -> dict:
    if not CONFIG_PATH.exists():
        log.error("Config non trovato: %s", CONFIG_PATH); sys.exit(2)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    out_dir = Path(cfg.get("output_dir", str(SCRIPT_DIR))).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg["output_dir"] = out_dir
    cfg["csv_path"] = out_dir / cfg.get("csv_filename", "peso.csv")
    cfg.setdefault("history_start", "2026-05-01")
    cfg.setdefault("measurement", "Weight")
    return cfg

def read_existing(csv_path: Path):
    """(comments, data{iso:(kg,note)}) preservando commenti e righe presenti."""
    comments, data = [], {}
    if csv_path.exists():
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            for line in f:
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
                note = parts[2] if len(parts) >= 3 else ""
                data[d.isoformat()] = (round(kg, 1), note)
    return comments, data

def write_csv(csv_path: Path, comments, data):
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        f.write("data,kg,note\n")
        for c in comments:
            f.write(c + "\n")
        for d in sorted(data.keys()):
            kg, note = data[d]
            f.write(f"{d},{kg:.1f},{note}\n")

def main() -> int:
    log.info("=== Avvio export pesate MyFitnessPal -> peso.csv ===")
    cfg = load_config()
    csv_path = cfg["csv_path"]; measurement = cfg["measurement"]
    comments, existing = read_existing(csv_path)
    log.info("Pesate gia' presenti: %d", len(existing))
    today = date.today()
    if existing:
        last = max(date.fromisoformat(d) for d in existing.keys())
        lower = last - timedelta(days=RECHECK_DAYS)
        log.info("Incrementale dal %s.", lower.isoformat())
    else:
        lower = date.fromisoformat(cfg["history_start"])
        log.info("Primo run: storico dal %s.", lower.isoformat())
    try:
        client = myfitnesspal.Client()
    except Exception as e:  # noqa: BLE001
        log.error("Auth/conn MFP fallita: %s", e)
        log.error("Verifica login su myfitnesspal.com in Firefox; se i cookie sono scaduti rifai login.")
        return 3
    try:
        measures = client.get_measurements(measurement, lower, today)
    except Exception as e:  # noqa: BLE001
        log.exception("Errore recupero misure '%s': %s", measurement, e); return 4
    new = 0
    for d, value in measures.items():
        iso = d.isoformat()
        if iso not in existing:               # non sovrascrive date/note esistenti
            existing[iso] = (round(float(value), 1), "mfp"); new += 1
    write_csv(csv_path, comments, existing)
    log.info("Nuove pesate: %d | Totale: %d | File: %s", new, len(existing), csv_path)
    log.info("=== Fine ===")
    return 0

if __name__ == "__main__":
    sys.exit(main())
