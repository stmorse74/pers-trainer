#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
garmin_fit_download.py - Scarica i file FIT "originali" delle attivita' di corsa
da Garmin Connect in Allenamenti/fit/, cosi' il brief puo' estrarre le DINAMICHE
DI CORSA complete (cadenza, lunghezza passo, oscillazione + RAPPORTO VERTICALE,
ground contact time + balance, potenza) che il TCX NON contiene.

Usa la stessa libreria e lo STESSO TOKEN di garmin_wellness.py (~/.garminconnect):
se hai gia' fatto il login per il wellness, qui NON serve rifarlo.

Uso (dal TUO PC, NON da Cowork):
  1) (una tantum, solo se non l'hai gia' fatto per il wellness)
       py garmin_fit_download.py --login
  2) Uso normale (ultimi 10 giorni -> Allenamenti/fit/<data>_<id>.fit):
       py garmin_fit_download.py
  Opzioni:
     --days N          giorni indietro da scandire (default 10)
     --activity ID     scarica solo quell'activity id
     --out-dir PERC    cartella FIT (default: Allenamenti/fit accanto allo script)
     --all-types       scarica ogni sport (default: solo corsa)
     --token-dir PERC  cartella token (default ~/.garminconnect)

NB 429 (Too Many Requests): blocco IP temporaneo. NON ritentare a raffica:
aspetta o cambia rete (hotspot). Il download del FIT e' "pesante": pochi giorni per volta.
"""
import argparse, io, os, sys, zipfile, datetime as dt

def log(*a): print(*a, file=sys.stderr)

def _prompt_mfa(): return input("Codice MFA (email/app): ").strip()

def do_login(email, pw, token_dir):
    from garminconnect import Garmin
    os.makedirs(token_dir, exist_ok=True)
    g = Garmin(email=email, password=pw, prompt_mfa=_prompt_mfa)
    g.login(token_dir); return g

def make_client(token_dir):
    from garminconnect import Garmin
    g = Garmin(); g.login(token_dir); return g

def is_running(act):
    t = ((act.get("activityType") or {}).get("typeKey") or "").lower()
    return "running" in t or "run" == t

def save_fit(g, act, out_dir):
    from garminconnect import Garmin
    aid = act.get("activityId")
    start = (act.get("startTimeLocal") or act.get("startTimeGMT") or "")[:10] or "0000-00-00"
    dest = os.path.join(out_dir, f"{start}_{aid}.fit")
    if os.path.exists(dest):
        log(f"  gia' presente: {os.path.basename(dest)}"); return dest
    data = g.download_activity(aid, dl_fmt=Garmin.ActivityDownloadFormat.ORIGINAL)
    # ORIGINAL = zip contenente il .fit -> estrai il primo .fit
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        name = next((n for n in zf.namelist() if n.lower().endswith(".fit")), None)
        if not name:
            log(f"  [warn] nessun .fit nello zip per {aid}"); return None
        with zf.open(name) as src, open(dest, "wb") as dst:
            dst.write(src.read())
    except zipfile.BadZipFile:
        # alcune attivita' tornano gia' come .fit grezzo
        with open(dest, "wb") as dst: dst.write(data)
    log(f"  salvato: {os.path.basename(dest)}"); return dest

def main():
    ap = argparse.ArgumentParser(description="Scarica FIT corsa Garmin -> Allenamenti/fit/")
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--activity", help="Solo questo activity id")
    ap.add_argument("--all-types", action="store_true", help="Tutti gli sport (default: solo corsa)")
    ap.add_argument("--out-dir", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "Allenamenti", "fit"))
    ap.add_argument("--token-dir", default=os.path.join(os.path.expanduser("~"), ".garminconnect"))
    args = ap.parse_args()

    try:
        import garminconnect  # noqa: F401
    except ImportError:
        log("garminconnect non installato. Esegui:  py -m pip install --upgrade garminconnect"); return 2

    if args.login:
        log("Login Garmin Connect (salva solo il token, condiviso con garmin_wellness.py).")
        email = input("Email Garmin: ").strip()
        import getpass; pw = getpass.getpass("Password Garmin: ")
        try: do_login(email, pw, args.token_dir)
        except Exception as e:
            log("Login fallito:", e); log("Se 429/IP rate limit: aspetta o cambia rete."); return 2
        log(f"OK. Token in {args.token_dir}"); return 0

    try:
        g = make_client(args.token_dir)
    except Exception:
        log("Sessione assente/scaduta. Esegui prima:  py garmin_fit_download.py --login"); return 2

    os.makedirs(args.out_dir, exist_ok=True)

    if args.activity:
        try:
            act = g.get_activity(args.activity) if hasattr(g, "get_activity") else {"activityId": args.activity}
        except Exception:
            act = {"activityId": args.activity}
        save_fit(g, act, args.out_dir); return 0

    try:
        acts = g.get_activities(0, 30) or []
    except Exception as e:
        log("Errore get_activities:", e); return 2

    cutoff = dt.date.today() - dt.timedelta(days=args.days)
    n = 0
    for act in acts:
        start = (act.get("startTimeLocal") or act.get("startTimeGMT") or "")[:10]
        try:
            d = dt.date.fromisoformat(start)
        except Exception:
            continue
        if d < cutoff: continue
        if not args.all_types and not is_running(act): continue
        log(f"{start}  {act.get('activityName','')}  id={act.get('activityId')}")
        try: save_fit(g, act, args.out_dir)
        except Exception as e: log(f"  [warn] download fallito: {e}")
        n += 1
    log(f"Fatto. {n} attivita' processate negli ultimi {args.days} giorni. FIT in {args.out_dir}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
