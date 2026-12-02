#!/usr/bin/env python3
"""
garmin_tcx_export.py — Scarica i TCX delle attività RECENTI da Garmin Connect.

Esporta TUTTE le attività degli ultimi N giorni (default 2), così cattura anche
più allenamenti nello stesso giorno (es. corsa + camminata) e i sync tardivi.
Primo run: email/password dal config -> salva token in %USERPROFILE%\\.garminconnect
Run successivi: riusa il token (nessuna password, valido ~1 anno).
De-duplica per activity_id: se il TCX dell'attività esiste già, NON riscarica.
Dipendenze: pip install garminconnect
"""

import os
import sys
import json
import glob
import logging
from pathlib import Path
from datetime import datetime, timedelta

from garminconnect import (
    Garmin,
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / "garmin_config.json"
TOKENSTORE = os.path.expanduser("~/.garminconnect")
DEFAULT_LOOKBACK_DAYS = 2

LOG_PATH = Path(os.getenv("TCX_LOG", str(SCRIPT_DIR / "garmin_tcx_export.log")))
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("garmin_tcx")


def load_config() -> dict:
    """Config opzionale: nel cloud non c'e' garmin_config.json e si usano solo i token salvati.
    Variabili TCX_OUT_DIR e TCX_LOOKBACK_DAYS sostituiscono output_dir e lookback_days."""
    cfg = {}
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    if os.getenv("TCX_OUT_DIR"):
        cfg["output_dir"] = os.getenv("TCX_OUT_DIR")
    if os.getenv("TCX_LOOKBACK_DAYS"):
        cfg["lookback_days"] = os.getenv("TCX_LOOKBACK_DAYS")
    out_dir = Path(cfg.get("output_dir", str(SCRIPT_DIR / "tcx"))).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg["output_dir"] = out_dir
    cfg["lookback_days"] = int(cfg.get("lookback_days", DEFAULT_LOOKBACK_DAYS))
    return cfg


def connect(cfg: dict) -> Garmin:
    email = cfg.get("email") or os.getenv("GARMIN_EMAIL")
    password = cfg.get("password") or os.getenv("GARMIN_PASSWORD")
    garmin = Garmin(email=email, password=password)
    garmin.login(TOKENSTORE)
    return garmin


def safe_name(s: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in str(s)).strip("_")


def export_one(garmin: Garmin, output_dir: Path, act: dict) -> bool:
    """Scarica il TCX di UNA attività se non già presente. True se scaricato."""
    activity_id = str(act["activityId"])
    type_key = (act.get("activityType") or {}).get("typeKey", "activity")
    start = act.get("startTimeLocal", "")
    date_tag = start.replace(":", "").replace(" ", "_")[:13] or datetime.now().strftime("%Y-%m-%d_%H%M")

    existing = glob.glob(str(output_dir / f"*_{activity_id}.tcx"))
    if existing:
        log.info("Attività %s (%s) già presente: %s — skip.",
                 activity_id, type_key, Path(existing[0]).name)
        return False

    filename = f"{safe_name(date_tag)}_{safe_name(type_key)}_{activity_id}.tcx"
    dest = output_dir / filename

    log.info("Scarico TCX attività %s (%s)...", activity_id, type_key)
    tcx_bytes = garmin.download_activity(
        activity_id, dl_fmt=Garmin.ActivityDownloadFormat.TCX
    )
    with open(dest, "wb") as f:
        f.write(tcx_bytes)
    log.info("Salvato: %s (%d KB)", dest, len(tcx_bytes) // 1024)
    return True


def export_recent_activities(garmin: Garmin, output_dir: Path, lookback_days: int) -> None:
    today = datetime.now().date()
    start_date = today - timedelta(days=max(0, lookback_days - 1))
    log.info("Cerco attività dal %s al %s ...", start_date.isoformat(), today.isoformat())

    try:
        activities = garmin.get_activities_by_date(start_date.isoformat(), today.isoformat())
    except Exception as e:  # noqa: BLE001
        log.warning("get_activities_by_date non disponibile (%s): fallback get_activities(0, 10).", e)
        activities = garmin.get_activities(0, 10)

    if not activities:
        log.warning("Nessuna attività trovata nell'intervallo.")
        return

    log.info("Trovate %d attività nell'intervallo.", len(activities))
    downloaded = 0
    for act in activities:
        try:
            if export_one(garmin, output_dir, act):
                downloaded += 1
        except Exception as e:  # noqa: BLE001
            log.exception("Errore sull'attività %s: %s", act.get("activityId"), e)
    log.info("Scaricate %d nuove attività (le altre erano già presenti).", downloaded)


def main() -> int:
    log.info("=== Avvio export TCX Garmin ===")
    cfg = load_config()
    try:
        garmin = connect(cfg)
    except GarminConnectAuthenticationError:
        log.error("Autenticazione fallita: controlla email/password in garmin_config.json "
                  "o elimina la cartella token %s per forzare un nuovo login.", TOKENSTORE)
        return 3
    except (GarminConnectConnectionError, GarminConnectTooManyRequestsError) as e:
        log.error("Problema di connessione/limite richieste Garmin: %s", e)
        return 4

    try:
        export_recent_activities(garmin, cfg["output_dir"], cfg["lookback_days"])
    except Exception as e:  # noqa: BLE001
        log.exception("Errore durante l'export delle attività: %s", e)
        return 5

    log.info("=== Fine ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
