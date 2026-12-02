#!/usr/bin/env python3
"""
peso_analyze.py - Analisi SOBRIA di peso + composizione corporea per il brief di TrainerStefano.
Legge peso.csv (header-aware: data,kg[,grasso_pct,muscolo_kg,acqua_pct][,note]; righe '#'=commenti).
Stampa solo numeri: ultima pesata, delta vs precedente, delta ~4 sett, atteso vs curva,
residuo verso la prossima milestone, roadmap completa, proiezione a 2 sett/fine mese/4 sett
(peso+grasso), composizione con delta vs precedente.
Uso:  python3 peso_analyze.py --file /path/peso.csv [--asof AAAA-MM-GG]

ROADMAP PESO aggiornata il 25/08/2026 (sostituisce il goal unico "69 kg al 06/09/2026",
non piu' raggiungibile dopo il rimbalzo post-vacanza: 77,6 kg al 25/08).
Strategia curva: FRONT-LOAD (25/08 -> 21/09 a ~-1,0 kg/sett, sfruttando il rimbalzo
idrico/glicogeno) poi rientro in banda sostenibile -0,5/-0,65 kg/sett fino al 31/10.
"""
import sys, argparse
from datetime import date, timedelta

# ROADMAP v2 (decisione atleta 30/09/2026): 70 kg entro 31/10 · 69 kg entro 31/12 · 67 kg per la Maratona di Roma (14/03/2027).
# Curva attesa (interpolazione lineare tra ancore).
ANCHORS = [
    ("2026-08-25", 77.6),  # partenza reale (rimbalzo post-vacanza) - storico
    ("2026-09-30", 73.6),  # media 7gg al 29/09 (ripartenza roadmap v2)
    ("2026-10-31", 70.0),  # milestone 1: 70 kg entro fine ottobre (~-0,8 kg/sett)
    ("2026-11-22", 70.0),  # taper Verona + gara 15/11 + settimana di recupero: mantenimento
    ("2026-12-31", 69.0),  # milestone 2: 69 kg entro fine anno (~-0,18 kg/sett)
    ("2027-02-21", 67.0),  # 67 kg a 3 settimane dalla maratona (~-0,27 kg/sett)
    ("2027-03-14", 67.0),  # peso gara Maratona di Roma, poi mantenimento
]

# Milestone ufficiali: il "goal" mostrato e' la prossima non ancora scaduta.
MILESTONES = [
    ("2026-10-31", 70.0, "70 kg entro fine ottobre"),
    ("2026-12-31", 69.0, "69 kg entro fine anno"),
    ("2027-02-21", 67.0, "67 kg a 3 sett dalla maratona"),
    ("2027-03-14", 67.0, "67 kg - peso gara Maratona di Roma"),
]
MANT_KG = 67.0  # peso di mantenimento dopo l'ultima milestone

# PIANO NUTRIZIONE ADATTIVO (Piano_Nutrizione_Adattivo_v1.md): livello scelto ogni lunedi dal rate richiesto.
LIVELLI = {
    "L0": "MANTENIMENTO - tabella base v6.1 + addenda permanenti, nessun taglio",
    "L1": "LIEVE - v6.7 solo nei giorni di riposo, giorni corsa da tabella base (~-0,25/-0,35 kg/sett)",
    "L2": "MODERATO - Addendum v6.7 completo (~-0,6/-0,75 kg/sett)",
    "L3": "AGGRESSIVO - v6.7 + Addendum v6.8 (~-0,9 kg/sett, tetto massimo)",
}
FORCED_L0 = [  # finestre a mantenimento obbligato (prevalgono sulla regola)
    ("2026-11-02", "2026-11-22", "taper Verona + gara 15/11 + recupero"),
    ("2027-02-22", "2027-03-21", "taper Maratona di Roma + gara + recupero"),
]
DOWN = ["L0", "L1", "L2", "L3"]

def level_for(need):
    if need <= 0.10: return "L0"
    if need <= 0.40: return "L1"
    if need <= 0.75: return "L2"
    return "L3"

def num(x):
    try: return float(str(x).replace(",", "."))
    except (ValueError, AttributeError): return None
def kg(x): return f"{x:.1f}".replace(".", ",")
def dlt(x): return (f"+{x:.1f}" if x >= 0 else f"{x:.1f}").replace(".", ",")

def next_milestone(d):
    """Prima milestone con scadenza successiva alla data d. None se sono tutte passate."""
    for ds, w, lbl in MILESTONES:
        if date.fromisoformat(ds) > d: return ds, w, lbl
    return None

def linfit(pts):
    n=len(pts)
    if n<2: return None
    sx=sum(x for x,_ in pts); sy=sum(y for _,y in pts)
    sxx=sum(x*x for x,_ in pts); sxy=sum(x*y for x,y in pts)
    den=n*sxx-sx*sx
    if den==0: return None
    b=(n*sxy-sx*sy)/den; a=(sy-b*sx)/n
    return a,b

def project(rows, ld, key, win=28):
    """Proiezione = ultimo valore osservato + trend (pendenza da regressione lineare sugli ultimi `win` giorni).
    Ritorna (rate/sett, ultimo valore, slope/giorno, n punti). None se dati insufficienti."""
    pts=[((r["data"]-ld).days, num(r.get(key))) for r in rows
         if 0<=(ld-r["data"]).days<=win and num(r.get(key)) is not None]
    fit=linfit(pts)
    if not fit: return None
    a,b=fit
    lastv=next((num(r.get(key)) for r in reversed(rows) if num(r.get(key)) is not None), None)
    if lastv is None: return None
    return b*7, lastv, b, len(pts)

def load(path):
    rows=[]; cols=["data","kg","note"]
    try:
        f=open(path, encoding="utf-8")
    except FileNotFoundError:
        return None, cols
    with f:
        for line in f:
            t=line.strip()
            if not t or t.startswith("#"): continue
            p=[c.strip() for c in t.split(",")]
            if p[0].lower() in ("data","date"):
                cols=[c.lower() for c in p]; continue
            try: d=date.fromisoformat(p[0])
            except ValueError: continue
            rec={"data":d}
            for i,c in enumerate(cols[1:], start=1):
                rec[c]= p[i] if i < len(p) else ""
            rows.append(rec)
    rows.sort(key=lambda r:r["data"])
    return rows, cols

def expected(d):
    pts=[(date.fromisoformat(a),w) for a,w in ANCHORS]
    if d<=pts[0][0]: return pts[0][1]
    if d>=pts[-1][0]: return pts[-1][1]
    for (d0,w0),(d1,w1) in zip(pts,pts[1:]):
        if d0<=d<=d1: return w0+(w1-w0)*((d-d0).days/(d1-d0).days)
    return pts[-1][1]

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--file",required=True); ap.add_argument("--asof",default=date.today().isoformat())
    a=ap.parse_args()
    print("=== ANALISI PESO ===")
    rows,_=load(a.file)
    if rows is None:
        print(f"File non trovato: {a.file}"); print("Nessuna pesata disponibile: in attesa export Withings (peso.csv)."); return 0
    if not rows:
        print("Nessuna pesata disponibile: in attesa export Withings (peso.csv)."); return 0
    last=rows[-1]; ld=last["data"]; lk=num(last.get("kg")); prev=rows[-2] if len(rows)>=2 else None
    print(f"Ultima pesata: {ld.isoformat()} -> {kg(lk) if lk is not None else 'n/d'} kg")
    if prev and lk is not None and num(prev.get('kg')) is not None:
        print(f"Delta vs pesata prec. ({prev['data'].isoformat()}): {dlt(lk-num(prev['kg']))} kg")
    ref=None
    for r in rows[:-1]:
        if (ld-r['data']).days>=21 and num(r.get('kg')) is not None: ref=r
    if ref: print(f"Delta ~4 sett (da {ref['data'].isoformat()}): {dlt(lk-num(ref['kg']))} kg")
    if lk is not None:
        exp=expected(ld)
        print(f"Atteso (curva) al {ld.isoformat()}: {kg(exp)} kg | scostamento: {dlt(lk-exp)} kg")
        nm=next_milestone(ld)
        if nm:
            ds,w,lbl=nm
            gg=(date.fromisoformat(ds)-ld).days
            need=(w-lk)/(gg/7) if gg>0 else 0.0
            print(f"Prossima milestone: {kg(w)} kg ({lbl}) al {ds} | residuo: {dlt(w-lk)} kg in {gg} gg | rate richiesto: {dlt(need)} kg/sett")
        else:
            print(f"Milestone completate | mantenimento permanente: {kg(MANT_KG)} kg | scostamento: {dlt(lk-MANT_KG)} kg")
        print("Roadmap peso:")
        for ds,w,lbl in MILESTONES:
            md=date.fromisoformat(ds)
            stato="[fatto]" if md<=ld else f"[{(md-ld).days} gg]"
            print(f"  {ds} | {kg(w)} kg | {lbl} {stato}")
        # --- Media mobile 7 gg + livello nutrizione (regola adattiva) ---
        w7=[num(r.get('kg')) for r in rows if 0<=(ld-r['data']).days<=6 and num(r.get('kg')) is not None]
        wp=[num(r.get('kg')) for r in rows if 7<=(ld-r['data']).days<=13 and num(r.get('kg')) is not None]
        if w7:
            m7=sum(w7)/len(w7)
            txt=f"Media 7 gg: {kg(m7)} kg ({len(w7)} pesate) | curva {kg(expected(ld))} | scostamento media: {dlt(m7-expected(ld))} kg"
            if wp:
                mp=sum(wp)/len(wp); txt+=f" | Delta vs media 7 gg precedente: {dlt(m7-mp)} kg"
            print(txt)
            forced=next((lbl for a0,a1,lbl in FORCED_L0 if date.fromisoformat(a0)<=ld+timedelta(days=1)<=date.fromisoformat(a1)), None)
            nm7=next_milestone(ld)
            if forced:
                lv="L0"; why=f"finestra obbligata: {forced}"
            elif nm7:
                gg7=(date.fromisoformat(nm7[0])-ld).days
                need7=(m7-nm7[1])/(gg7/7) if gg7>0 else 0.0
                lv=level_for(need7); why=f"rate richiesto {kg(need7)} kg/sett verso {kg(nm7[1])} kg al {nm7[0]} (su media 7 gg)"
                if need7>1.0: why+=" | MILESTONE A RISCHIO: L3 e' il tetto, non si va oltre"
                if wp and (mp-m7)>1.2 and lv!="L0":
                    lv=DOWN[DOWN.index(lv)-1]; why+=" | calo >1,2 kg/sett: scalato di un livello"
            else:
                lv="L0"; why="roadmap completata: mantenimento a 67 kg"
            print(f"Livello nutrizione suggerito: {lv} = {LIVELLI[lv]} | motivo: {why}")
        import calendar
        eom_last=calendar.monthrange(ld.year, ld.month)[1]
        eom=date(ld.year, ld.month, eom_last)
        if (eom-ld).days<=0:  # gia' a fine mese -> proietta a fine mese successivo
            ny,nm2=(ld.year+(1 if ld.month==12 else 0)),(1 if ld.month==12 else ld.month+1)
            eom=date(ny,nm2,calendar.monthrange(ny,nm2)[1])
        de=(eom-ld).days
        d2=(ld+timedelta(days=14)).isoformat(); d4=(ld+timedelta(days=28)).isoformat(); dE=eom.isoformat()
        pk=project(rows, ld, "kg")
        if pk:
            r7,lastv,b,n=pk
            print(f"Proiezione peso (trend ~4 sett, {n} pesate): +2 sett ({d2}) {kg(lastv+b*14)} kg | fine mese ({dE}) {kg(lastv+b*de)} kg | +4 sett ({d4}) {kg(lastv+b*28)} kg | rate {dlt(r7)} kg/sett")
        pg=project(rows, ld, "grasso_pct")
        if pg:
            r7,lastv,b,n=pg
            print(f"Proiezione grasso (trend ~4 sett, {n} pesate): +2 sett ({d2}) {kg(lastv+b*14)} % | fine mese ({dE}) {kg(lastv+b*de)} % | +4 sett ({d4}) {kg(lastv+b*28)} % | rate {dlt(r7)} pt/sett")
    comp=[("grasso_pct","Grasso","%"),("muscolo_kg","Muscolo","kg"),("acqua_pct","Acqua","%")]
    have=[(k,lbl,u) for k,lbl,u in comp if num(last.get(k)) is not None]
    if have:
        print("Composizione (ultima pesata):")
        for k,lbl,u in have:
            cur=num(last.get(k)); dtx=""
            if prev and num(prev.get(k)) is not None: dtx=f" (Delta {dlt(cur-num(prev[k]))})"
            print(f"  {lbl}: {kg(cur)} {u}{dtx}")
    print("Ultime pesate (max 8):")
    show_comp=bool(have)
    print("Data | kg" + (" | grasso% | muscolo kg | acqua%" if show_comp else ""))
    for r in rows[-8:]:
        w=num(r.get('kg')); line=f"{r['data'].isoformat()} | {kg(w) if w is not None else ''}"
        if show_comp:
            g=num(r.get('grasso_pct')); m=num(r.get('muscolo_kg')); ac=num(r.get('acqua_pct'))
            line+=f" | {kg(g) if g is not None else ''} | {kg(m) if m is not None else ''} | {kg(ac) if ac is not None else ''}"
        print(line)
    return 0

if __name__=="__main__": sys.exit(main())
