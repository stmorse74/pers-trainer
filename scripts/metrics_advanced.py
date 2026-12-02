#!/usr/bin/env python3
# metrics_advanced.py - Metriche avanzate di corsa per il brief TrainerStefano.
# Sorgente FIT (preferita, dinamiche complete) o TCX (fallback: cadenza+passo+potenza).
#   FIT  -> cadenza, lunghezza passo, oscillazione verticale, RAPPORTO VERTICALE, GCT, GCT balance, potenza.
#   TCX  -> cadenza (RunCadence x2), lunghezza passo (derivata da vel/cadenza), potenza (Watts). Dinamiche verticali: n/d.
# Uso:  python3 metrics_advanced.py --tcx <file.tcx> [--fit <file.fit>] [--fitdir <dir>]
#   Se --fit assente ma --fitdir presente: cerca in <dir> un .fit il cui nome contiene l'activity-id del TCX.
import argparse, os, re, glob, sys

def pace(spd):
    if not spd or spd <= 0: return "-"
    p = (1000.0/spd)/60.0; m=int(p); s=int(round((p-m)*60))
    if s==60: m+=1; s=0
    return f"{m}:{s:02d}"

def f1(v, nd="n/d", mul=1.0, dec=0, suf=""):
    if v is None: return nd
    v=v*mul
    return (f"{v:.{dec}f}"+suf) if dec else (f"{v:.0f}"+suf)

# ---------------- TCX ----------------
def parse_tcx(path):
    import xml.etree.ElementTree as ET
    ns={'t':'http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2',
        'x':'http://www.garmin.com/xmlschemas/ActivityExtension/v2'}
    root=ET.parse(path).getroot(); laps=[]
    for lap in root.iter('{%s}Lap'%ns['t']):
        dist=float(lap.findtext('t:DistanceMeters','0',ns) or 0)
        sec=float(lap.findtext('t:TotalTimeSeconds','0',ns) or 0)
        lx=lap.find('.//x:LX',ns)
        def gx(tag):
            v=lx.findtext('x:'+tag,None,ns) if lx is not None else None
            return float(v) if v not in (None,'') else None
        avgcad=gx('AvgRunCadence'); maxcad=gx('MaxRunCadence'); avgspd=gx('AvgSpeed')
        avgw=gx('AvgWatts'); maxw=gx('MaxWatts')
        hrv=lap.findtext('t:AverageHeartRateBpm/t:Value',None,ns)
        hr=float(hrv) if hrv else None
        spd=avgspd if avgspd else (dist/sec if sec else None)
        cad=avgcad*2 if avgcad else None
        stride=(spd*60.0/cad) if (spd and cad) else None
        laps.append(dict(dist=dist,sec=sec,spd=spd,cad=cad,maxcad=maxcad*2 if maxcad else None,
                         stride=stride,vo=None,vr=None,gct=None,gctb=None,power=avgw,maxpower=maxw,hr=hr))
    return laps,"TCX"

# ---------------- FIT ----------------
def _ensure_fitparse():
    """fitparse serve per leggere i FIT. Nel sandbox Cowork l'ambiente e' effimero:
    se manca, prova a installarlo al volo (silenzioso). Se fallisce, si ricade sul TCX."""
    try:
        import fitparse  # noqa: F401
        return
    except ImportError:
        pass
    import subprocess, sys as _s
    for extra in (["--break-system-packages"], []):
        try:
            subprocess.run([_s.executable, "-m", "pip", "install", "-q", "fitparse"] + extra,
                           check=True, capture_output=True, timeout=180)
            import fitparse  # noqa: F401
            return
        except Exception:
            continue


def parse_fit(path):
    _ensure_fitparse()
    from fitparse import FitFile
    ff=FitFile(path); laps=[]
    def gv(m,f):
        try:
            v=m.get_value(f); return v
        except Exception: return None
    def stride_from(sl, spd, cad):
        # sl atteso in mm -> m ; guardia se arriva gia' in m
        if sl is not None:
            return sl/1000.0 if sl>10 else sl
        return (spd*60.0/cad) if (spd and cad) else None
    for lap in ff.get_messages('lap'):
        dist=gv(lap,'total_distance'); sec=gv(lap,'total_timer_time') or gv(lap,'total_elapsed_time')
        spd=gv(lap,'enhanced_avg_speed') or gv(lap,'avg_speed')
        cad=gv(lap,'avg_cadence'); fcad=gv(lap,'avg_fractional_cadence') or 0
        maxcad=gv(lap,'max_cadence'); fmax=gv(lap,'max_fractional_cadence') or 0
        tot_cad=(cad+fcad)*2 if cad is not None else None
        tot_max=(maxcad+fmax)*2 if maxcad is not None else None
        vo=gv(lap,'avg_vertical_oscillation')   # mm
        vr=gv(lap,'avg_vertical_ratio')         # %
        gct=gv(lap,'avg_stance_time')           # ms
        gctb=gv(lap,'avg_stance_time_balance')  # % (sinistra)
        sl=gv(lap,'avg_step_length')            # mm
        pw=gv(lap,'avg_power'); mpw=gv(lap,'max_power'); hr=gv(lap,'avg_heart_rate')
        laps.append(dict(dist=dist,sec=sec,spd=spd,cad=tot_cad,maxcad=tot_max,
                         stride=stride_from(sl,spd,tot_cad),
                         vo=(vo/10.0 if vo is not None else None),  # mm->cm
                         vr=vr, gct=gct, gctb=gctb, power=pw, maxpower=mpw, hr=hr))
    return laps,"FIT"

def wavg(laps,key,wkey='dist'):
    num=den=0.0
    for l in laps:
        v=l.get(key); w=l.get(wkey) or 0
        if v is not None and w>0: num+=v*w; den+=w
    return (num/den) if den else None

def render(laps,src,label):
    print(f"### METRICHE AVANZATE [{src}] {label}")
    if src=="TCX":
        print("(TCX: dinamiche verticali/GCT non presenti nel formato -> n/d; disponibili solo via FIT/Garmin Connect)")
    hdr=f"{'Lap':>3} {'dist':>6} {'passo':>6} {'cad':>4} {'passo_m':>7} {'VO_cm':>5} {'VR%':>4} {'GCT':>4} {'bal%':>5} {'pot':>4} {'FC':>3}"
    print(hdr); print('-'*len(hdr))
    for i,l in enumerate(laps,1):
        print(f"{i:>3} {(l['dist']/1000 if l['dist'] else 0):>6.2f} {pace(l['spd']):>6} "
              f"{f1(l['cad']):>4} {f1(l['stride'],dec=2):>7} {f1(l['vo'],dec=1):>5} {f1(l['vr'],dec=1):>4} "
              f"{f1(l['gct']):>4} {f1(l['gctb'],dec=1):>5} {f1(l['power']):>4} {f1(l['hr']):>3}")
    # sintesi seduta (media pesata su distanza)
    tot_d=sum((l['dist'] or 0) for l in laps)/1000.0
    print('-'*len(hdr))
    print(f"SINTESI SEDUTA: dist {tot_d:.2f} km | cad media {f1(wavg(laps,'cad'))} spm | "
          f"passo medio {f1(wavg(laps,'stride'),dec=2)} m | VO {f1(wavg(laps,'vo'),dec=1)} cm | "
          f"RAPP.VERT {f1(wavg(laps,'vr'),dec=1)} % | GCT {f1(wavg(laps,'gct'))} ms | "
          f"bal {f1(wavg(laps,'gctb'),dec=1)} % | potenza {f1(wavg(laps,'power'))} W | FC {f1(wavg(laps,'hr'))}")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--tcx',required=True); ap.add_argument('--fit'); ap.add_argument('--fitdir')
    a=ap.parse_args()
    label=os.path.basename(a.tcx)
    fit=a.fit
    if not fit and a.fitdir:
        m=re.search(r'(\d{6,})', os.path.basename(a.tcx))
        if m and os.path.isdir(a.fitdir):
            cands=[p for p in glob.glob(os.path.join(a.fitdir,'*')) if m.group(1) in os.path.basename(p) and p.lower().endswith('.fit')]
            if cands: fit=cands[0]
    if fit and os.path.isfile(fit):
        try:
            laps,src=parse_fit(fit); label+=f"  (FIT: {os.path.basename(fit)})"
        except Exception as e:
            print(f"[warn] FIT illeggibile ({e}); fallback TCX", file=sys.stderr)
            laps,src=parse_tcx(a.tcx)
    else:
        laps,src=parse_tcx(a.tcx)
    if not laps:
        print("Nessun lap leggibile."); return 1
    render(laps,src,label); return 0

if __name__=='__main__': sys.exit(main())
