#!/usr/bin/env python3
"""
tcx_analyze.py - Analisi lap-by-lap dei file TCX Garmin per TrainerStefano.
Uso:
    python3 tcx_analyze.py <file.tcx>      # analizza un singolo file
    python3 tcx_analyze.py --dir <cartella># analizza tutti i .tcx nella cartella
    python3 tcx_analyze.py                 # analizza i .tcx in ./Allenamenti

Output: per ogni lap distanza, tempo, passo (min/km), FC media, FC max.
Regola: FC max isolata e incoerente con la media (>= +18 bpm) -> segnalata come
probabile ARTEFATTO sensore (cfr. metodologia corsa, root-cause fascia cardio).
"""
import sys, os, glob, datetime
import xml.etree.ElementTree as ET

NS = {"tcx": "http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2"}

def _f(el, path):
    n = el.find(path, NS)
    return n.text if n is not None else None

def fmt_pace(sec_per_km):
    if sec_per_km is None or sec_per_km <= 0:
        return "-"
    m = int(sec_per_km // 60); s = int(round(sec_per_km % 60))
    if s == 60: m += 1; s = 0
    return f"{m}:{s:02d}/km"

def analyze(path):
    try:
        tree = ET.parse(path); root = tree.getroot()
    except Exception as e:
        print(f"  ! Errore lettura {os.path.basename(path)}: {e}"); return
    acts = root.findall(".//tcx:Activity", NS)
    print("=" * 64)
    print(f"FILE: {os.path.basename(path)}")
    for act in acts:
        sport = act.get("Sport", "?")
        aid = _f(act, "tcx:Id") or "?"
        print(f"Sport: {sport} | Inizio: {aid}")
        laps = act.findall("tcx:Lap", NS)
        tot_d = tot_t = 0.0; hr_all = []
        print(f"{'Lap':>3} {'Dist(km)':>9} {'Tempo':>8} {'Passo':>9} {'FCmed':>6} {'FCmax':>6}  Note")
        for i, lap in enumerate(laps, 1):
            t = float(_f(lap, "tcx:TotalTimeSeconds") or 0)
            d = float(_f(lap, "tcx:DistanceMeters") or 0)
            hr_avg = _f(lap, "tcx:AverageHeartRateBpm/tcx:Value")
            hr_max = _f(lap, "tcx:MaximumHeartRateBpm/tcx:Value")
            hr_avg = int(hr_avg) if hr_avg else None
            hr_max = int(hr_max) if hr_max else None
            tot_d += d; tot_t += t
            if hr_avg: hr_all.append(hr_avg)
            pace = (t / (d / 1000.0)) if d > 0 else None
            note = ""
            if hr_avg and hr_max and (hr_max - hr_avg) >= 18:
                note = "FCmax sospetta (possibile artefatto sensore)"
            print(f"{i:>3} {d/1000.0:>9.2f} {int(t//60):>5}:{int(t%60):02d} {fmt_pace(pace):>9} "
                  f"{(hr_avg or '-'):>6} {(hr_max or '-'):>6}  {note}")
        avg_pace = (tot_t / (tot_d / 1000.0)) if tot_d > 0 else None
        fc_med = round(sum(hr_all) / len(hr_all)) if hr_all else "-"
        print("-" * 64)
        print(f"TOTALE: {tot_d/1000.0:.2f} km | {int(tot_t//60)}:{int(tot_t%60):02d} | "
              f"passo medio {fmt_pace(avg_pace)} | FC media ~{fc_med} bpm")
        print("PROMEMORIA vincoli: Easy/Long FC<132 | Modulato sab tetto 140 | "
              "Ripetute stop serie se FC>162 | recuperi a tempo+FC<130 (mai 'meta distanza').")

def main():
    args = sys.argv[1:]
    if args and args[0] == "--dir":
        files = sorted(glob.glob(os.path.join(args[1], "*.tcx")))
    elif args:
        files = [args[0]]
    else:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Allenamenti")
        files = sorted(glob.glob(os.path.join(base, "*.tcx")))
    if not files:
        print("Nessun file .tcx trovato."); return
    print(f"Trovati {len(files)} file TCX. Analisi del {datetime.date.today().isoformat()}.\n")
    for f in files:
        analyze(f)

if __name__ == "__main__":
    main()
