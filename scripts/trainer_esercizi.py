#!/usr/bin/env python3
"""trainer_esercizi.py - Libreria esercizi Core/casa per la pagina "Trainer Stefano".
Usata da make_trainer_artifact.py: ogni giorno con chiave "core" nel JSON
  "core": {"protocollo": "standard+polpacci" | "standard" | "polpacci", "quando": "dopo la corsa..."}
oppure "core": {"esercizi": ["plank", "glute_bridge", ...], "titolo": "..."} mostra
lista esercizi con illustrazione + sessione guidata con timer (JS, beep, vibrazione, wake lock).
Protocollo standard = skill trainer-stefano §8 (Core Stability 20'); polpacci = prevenzione crampi
(APPROVATA 24/11/2026). Illustrazioni = figure schematiche SVG originali (currentColor, tema chiaro/scuro).
"""
import json, html

# --- figure SVG (viewBox 0 0 120 70, pavimento y=62) --------------------------------------
# primitive: ("L",x1,y1,x2,y2) linea · ("C",cx,cy,r) testa · ("P",d) path · ("R",x,y,w,h) gradino
#            ("A",x1,y1,x2,y2) freccia di movimento · ("W",x) parete
FIG = {
 "cat_camel":[("C",22,44,5),("P","M30 40 Q55 22 80 40"),("L",30,40,30,62),("L",80,40,80,62),("L",80,62,100,62),("A",55,20,55,8)],
 "bird_dog":[("C",27,33,5),("L",32,42,78,42),("L",32,42,6,40),("L",34,42,34,62),("L",78,42,80,62),("L",80,62,98,62),("L",78,42,114,38)],
 "plank":[("C",20,44,5),("L",28,48,108,58),("L",28,48,30,62),("L",30,62,44,62),("L",108,58,110,62)],
 "side_plank":[("C",22,38,5),("L",30,44,108,60),("L",30,44,30,62),("L",30,62,42,62),("L",34,44,34,18)],
 "dead_bug":[("C",22,54,5),("L",30,56,72,56),("L",36,56,36,30),("L",40,56,20,36),("L",72,56,76,34),("L",76,34,96,34),("L",72,56,112,46)],
 "glute_bridge":[("C",14,56,5),("L",22,58,62,42),("L",62,42,84,34),("L",84,34,92,62),("L",24,60,46,60),("A",62,30,62,16)],
 "clamshell":[("C",14,52,5),("L",22,56,62,56),("L",22,56,14,62),("L",62,58,84,52),("L",84,52,100,60),("L",62,54,78,30),("L",78,30,100,58),("A",92,38,84,26)],
 "sl_deadlift":[("C",20,34,5),("L",28,36,60,38),("L",60,38,60,62),("L",60,62,67,62),("L",60,38,104,30),("L",34,36,34,56)],
 "russian_twist":[("C",38,24,5),("L",42,32,60,58),("L",60,58,80,42),("L",80,42,98,50),("L",48,40,66,46),("A",30,46,14,46)],
 "calf_ecc":[("W",100),("R",44,50,40,12),("C",64,8,5),("L",64,14,64,34),("L",64,34,66,48),("L",66,48,74,50),("L",64,20,100,18),("A",84,46,84,28),("A",92,28,92,46)],
 "calf_soleo":[("W",100),("R",44,50,40,12),("C",62,8,5),("L",62,14,60,32),("L",60,32,72,40),("L",72,40,66,48),("L",66,48,74,50),("L",62,20,100,18),("A",84,46,84,28),("A",92,28,92,46)],
 "calf_iso":[("W",100),("C",60,8,5),("L",60,14,60,34),("L",60,34,62,54),("L",62,54,68,62),("L",60,34,48,44),("L",48,44,42,34),("L",60,20,100,18)],
 "child":[("L",66,62,98,62),("L",66,60,92,44),("L",92,44,54,54),("C",47,56,5),("L",54,57,12,61)],
 "pigeon":[("L",40,62,70,58),("L",62,54,58,26),("C",58,18,5),("L",62,56,112,62),("L",58,32,50,62)],
 "cobra":[("L",50,60,112,62),("L",50,60,26,40),("C",20,32,5),("L",30,44,32,62)],
}

def svg(fid, cls="fig"):
    out = [f'<svg class="{cls}" viewBox="0 0 120 70" role="img" aria-hidden="true">',
           '<line x1="2" y1="63" x2="118" y2="63" class="floor"/>']
    for p in FIG.get(fid, []):
        k = p[0]
        if k == "L": out.append(f'<line x1="{p[1]}" y1="{p[2]}" x2="{p[3]}" y2="{p[4]}"/>')
        elif k == "C": out.append(f'<circle cx="{p[1]}" cy="{p[2]}" r="{p[3]}" class="head"/>')
        elif k == "P": out.append(f'<path d="{p[1]}" fill="none"/>')
        elif k == "R": out.append(f'<rect x="{p[1]}" y="{p[2]}" width="{p[3]}" height="{p[4]}" class="prop"/>')
        elif k == "W": out.append(f'<line x1="{p[1]}" y1="2" x2="{p[1]}" y2="63" class="floor"/>')
        elif k == "A": out.append(f'<line x1="{p[1]}" y1="{p[2]}" x2="{p[3]}" y2="{p[4]}" class="mv" marker-end="url(#mvh)"/>')
    out.append('</svg>')
    return "".join(out)

# --- esercizi -----------------------------------------------------------------------------
# sec = durata stimata di una serie (per lato se lati=True) · rec = recupero dopo la serie
EX = {
 "cat_camel":   dict(nome="Cat-Camel", dose="10 ripetizioni lente", serie=1, sec=50, rec=0, lati=False, cue="A quattro zampe: inarca la schiena verso l'alto, poi scendi a schiena incavata. Movimento lento, respira."),
 "bird_dog_att":dict(nome="Bird-Dog attivazione", fig="bird_dog", dose="8 per lato, alternati", serie=1, sec=50, rec=0, lati=False, cue="Braccio e gamba opposti in fuori, schiena piatta, bacino fermo."),
 "plank":       dict(nome="Plank frontale", dose="3 × 45-60\"", serie=3, sec=45, rec=20, lati=False, cue="Gomiti sotto le spalle, glutei e addome contratti, linea dritta testa-talloni. Stop se fa male la schiena."),
 "side_plank":  dict(nome="Plank laterale", dose="2 × 30-45\" per lato", serie=2, sec=30, rec=20, lati=True, cue="Gomito sotto la spalla, bacino alto, corpo in linea."),
 "dead_bug":    dict(nome="Dead-Bug", dose="3 × 12 totali", serie=3, sec=35, rec=20, lati=False, cue="Schiena a terra senza arco, estendi braccio e gamba opposti lentamente, espira mentre scendi."),
 "glute_bridge":dict(nome="Ponte glutei", dose="3 × 15", serie=3, sec=35, rec=20, lati=False, cue="Spingi dai talloni, sali fino alla linea spalle-anche-ginocchia, 1\" in alto."),
 "clamshell":   dict(nome="Clamshell", dose="3 × 15 per lato", serie=3, sec=30, rec=15, lati=True, cue="Sul fianco, ginocchia piegate, piedi uniti: apri il ginocchio sopra senza ruotare il bacino."),
 "bird_dog":    dict(nome="Bird-Dog lento", dose="3 × 10 per lato", serie=3, sec=45, rec=15, lati=False, cue="Come l'attivazione ma 2\" di tenuta in estensione, alternando i lati."),
 "sl_deadlift": dict(nome="Stacco su una gamba", dose="3 × 8 per lato", serie=3, sec=30, rec=20, lati=True, cue="Ginocchio d'appoggio morbido, busto e gamba libera in linea, bacino parallelo al pavimento."),
 "russian_twist":dict(nome="Russian Twist", dose="3 × 20 totali", serie=3, sec=30, rec=15, lati=False, cue="Busto inclinato indietro, schiena dritta, ruota spalle e mani da un lato all'altro."),
 "calf_ecc":    dict(nome="Polpacci: eccentrico gamba tesa", dose="3 × 12-15 per lato", serie=3, sec=35, rec=0, lati=True, cue="Avampiede sul bordo di un gradino, mano al muro. Sali sulle punte con due piedi, scendi in 3\" su un piede fino sotto il gradino."),
 "calf_soleo":  dict(nome="Polpacci: ginocchio flesso (soleo)", dose="3 × 12-15 per lato", serie=3, sec=35, rec=0, lati=True, cue="Come l'eccentrico ma con il ginocchio piegato di circa 30°: lavora il soleo."),
 "calf_iso":    dict(nome="Polpacci: isometrico in punta", dose="2 × 30\" per lato", serie=2, sec=30, rec=0, lati=True, cue="In punta su un piede, tallone alto e fermo, mano al muro per l'equilibrio."),
 "child":       dict(nome="Posizione del bambino", dose="45\"", serie=1, sec=45, rec=0, lati=False, cue="Glutei sui talloni, braccia avanti, respira lento."),
 "pigeon":      dict(nome="Piccione", dose="45-60\" per lato", serie=1, sec=45, rec=0, lati=True, cue="Gamba avanti piegata, gamba dietro distesa, busto alto: allunga gluteo e flessore dell'anca."),
 "cobra":       dict(nome="Cobra leggero", dose="2 × 20\"", serie=2, sec=20, rec=10, lati=False, cue="Prono, spingi leggermente con le mani, bacino a terra, nessun dolore lombare."),
}

BLOCCHI = {
 "A": ("Riscaldamento", ["cat_camel","bird_dog_att"]),
 "B": ("Isometrici", ["plank","side_plank","dead_bug","glute_bridge"]),
 "C": ("Dinamici", ["clamshell","bird_dog","sl_deadlift","russian_twist"]),
 "P": ("Polpacci (prevenzione crampi)", ["calf_ecc","calf_soleo","calf_iso"]),
 "D": ("Defaticamento", ["child","pigeon","cobra"]),
}
PROTOCOLLI = {"standard":"ABCD", "standard+polpacci":"ABCPD", "polpacci":"P"}

def steps_for(ids):
    st = []
    for i, eid in enumerate(ids):
        e = EX[eid]
        for s in range(1, e["serie"]+1):
            lati = ["destro","sinistro"] if e["lati"] else [None]
            for j, lato in enumerate(lati):
                lab = (f"Serie {s}/{e['serie']}" if e["serie"] > 1 else "") + (f" · lato {lato}" if lato else "")
                st.append({"k":"work","ex":eid,"n":e["nome"],"l":lab.strip(" ·") or e["dose"],"d":e["dose"],"s":e["sec"]})
                if lato == "destro":
                    st.append({"k":"switch","ex":eid,"n":"Cambia lato","l":e["nome"],"s":8})
            last = (s == e["serie"])
            if e["rec"] and not last:
                st.append({"k":"rest","ex":eid,"n":"Recupero","l":e["nome"],"s":e["rec"]})
        if i < len(ids)-1:
            st.append({"k":"rest","ex":ids[i+1],"n":"Preparati","l":EX[ids[i+1]]["nome"],"s":10})
    return st

def section(core, uid):
    """HTML della sezione Core per un giorno."""
    if core.get("esercizi"):
        blocchi = [(core.get("titolo","Esercizi"), core["esercizi"])]
    else:
        prot = core.get("protocollo","standard")
        blocchi = [BLOCCHI[b] for b in PROTOCOLLI.get(prot,"ABCD")]
    ids = [e for _, lst in blocchi for e in lst]
    steps = steps_for(ids)
    tot = sum(s["s"] for s in steps)
    titolo = core.get("titolo_sezione") or ("Core Stability + polpacci" if "P" in PROTOCOLLI.get(core.get("protocollo",""),"") and core.get("protocollo")!="polpacci" else "Core Stability")
    e = lambda x: html.escape(str(x), quote=False)
    out = [f'<section class="block core"><h2>{e(titolo)}<span class="tag">~{round(tot/60)} min · tappetino</span></h2>']
    if core.get("quando"): out.append(f'<p class="lvl">{e(core["quando"])}</p>')
    # sessione guidata
    out.append(f'<div class="coach" id="coach-{uid}" data-steps="{html.escape(json.dumps(steps, ensure_ascii=False))}">'
               '<div class="c-fig"></div>'
               '<div class="c-main"><div class="c-name">Sessione guidata</div><div class="c-lab">Premi Avvia: il timer scandisce serie, recuperi e cambi lato.</div>'
               f'<div class="c-time" aria-live="polite">{tot//60}:{tot%60:02d}</div>'
               '<div class="c-bar"><span></span></div><div class="c-next"></div></div>'
               '<div class="c-btns"><button type="button" class="c-prev" aria-label="Indietro">◀︎</button>'
               '<button type="button" class="c-go">Avvia</button>'
               '<button type="button" class="c-skip" aria-label="Avanti">▶︎</button></div></div>')
    # elenco esercizi
    for nome_b, lst in blocchi:
        out.append(f'<h3 class="c-blk">{e(nome_b)}</h3><div class="exlist">')
        for eid in lst:
            x = EX[eid]
            out.append(f'<div class="ex" data-ex="{eid}">{svg(x.get("fig",eid))}<div><div class="ex-n">{e(x["nome"])}</div>'
                       f'<div class="ex-d">{e(x["dose"])}' + (f' · rec {x["rec"]}"' if x["rec"] else '') + f'</div><div class="ex-c">{e(x["cue"])}</div></div></div>')
        out.append('</div>')
    out.append('<p class="lvl">Stop immediato se dolore lombare (plank, dead-bug) o dolore localizzato al polpaccio. Le durate delle serie a ripetizioni sono stimate: se finisci prima, premi ▶︎.</p>')
    out.append('</section>')
    return "\n".join(out)

CSS = r"""
.fig{width:100%;max-width:150px;height:auto;color:var(--accent);stroke:currentColor;stroke-width:4;stroke-linecap:round;stroke-linejoin:round;fill:none}
.fig .head{fill:currentColor;stroke:none}
.fig .floor{stroke:var(--line);stroke-width:2}
.fig .prop{fill:var(--soft);stroke:var(--muted);stroke-width:2}
.fig .mv{stroke:var(--signal);stroke-width:2.5;stroke-dasharray:4 3}
.c-blk{font-family:var(--f-display);font-weight:600;font-size:18px;margin:6px 0 0}
.exlist{display:flex;flex-direction:column;gap:8px}
.ex{display:grid;grid-template-columns:110px 1fr;gap:10px;align-items:center;border-top:1px solid var(--line);padding-top:8px}
.ex .fig{max-width:110px}
.ex-n{font-weight:700}.ex-d{font-size:13px;color:var(--signal);font-weight:600}.ex-c{font-size:13px;color:var(--muted)}
.coach{display:grid;grid-template-columns:120px 1fr;gap:10px;align-items:center;background:var(--soft);border-radius:10px;padding:12px}
.coach .c-fig .fig{max-width:120px}
.c-name{font-family:var(--f-display);font-weight:700;font-size:20px;line-height:1.1}
.c-lab{font-size:13px;color:var(--muted)}
.c-time{font-family:var(--f-display);font-weight:700;font-size:54px;line-height:1;font-variant-numeric:tabular-nums}
.coach.rest .c-time{color:var(--signal)} .coach.done .c-time{color:var(--done)}
.c-bar{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin-top:6px}.c-bar span{display:block;height:100%;width:0;background:var(--accent)}
.c-next{font-size:12px;color:var(--muted);margin-top:4px}
.c-btns{grid-column:1/-1;display:grid;grid-template-columns:56px 1fr 56px;gap:8px}
.c-btns button{appearance:none;font:inherit;font-weight:700;border-radius:8px;border:1px solid var(--accent);background:var(--surface);color:var(--accent);padding:12px 0;cursor:pointer;min-height:48px}
.c-btns .c-go{background:var(--accent);color:var(--accent-ink)}
.c-btns button:focus-visible{outline:3px solid var(--signal);outline-offset:2px}
@media (max-width:420px){.coach{grid-template-columns:90px 1fr}.coach .c-fig .fig{max-width:90px}.c-time{font-size:46px}.ex{grid-template-columns:84px 1fr}}
"""

JS = r"""
(function(){
  var figs={};document.querySelectorAll('.ex').forEach(function(x){var s=x.querySelector('svg');if(s&&!figs[x.dataset.ex])figs[x.dataset.ex]=s.outerHTML;});
  var actx=null;function beep(f,d){try{actx=actx||new (window.AudioContext||window.webkitAudioContext)();var o=actx.createOscillator(),g=actx.createGain();o.frequency.value=f;o.connect(g);g.connect(actx.destination);g.gain.setValueAtTime(.25,actx.currentTime);g.gain.exponentialRampToValueAtTime(.001,actx.currentTime+d);o.start();o.stop(actx.currentTime+d);}catch(e){}}
  function buzz(p){try{navigator.vibrate&&navigator.vibrate(p);}catch(e){}}
  document.querySelectorAll('.coach').forEach(function(c){
    var st=[];try{st=JSON.parse(c.dataset.steps);}catch(e){}
    if(!st.length)return;
    var i=0,left=st[0].s,run=false,last=0,timer=null,lock=null,shown=-1;
    var $=function(s){return c.querySelector(s);};
    var fmt=function(n){n=Math.max(0,Math.ceil(n));return Math.floor(n/60)+':'+String(n%60).padStart(2,'0');};
    function rem(){var t=left;for(var j=i+1;j<st.length;j++)t+=st[j].s;return t;}
    function paint(){
      var s=st[i];c.classList.toggle('rest',s.k!=='work');
      if(shown!==i){shown=i;$('.c-fig').innerHTML=figs[s.ex]||'';$('.c-name').textContent=s.n;
        $('.c-lab').textContent=s.k==='work'?(s.l+(s.l!==s.d?' · '+s.d:'')):('Poi: '+s.l);
        var nx=null;for(var j=i+1;j<st.length;j++){if(st[j].k==='work'){nx=st[j];break;}}
        $('.c-next').textContent=(nx?'Prossimo: '+nx.n+(nx.l?' ('+nx.l+')':''):'Ultimo passo')+' · totale restante '+fmt(rem());}
      $('.c-time').textContent=fmt(left);$('.c-bar span').style.width=(100*(1-left/s.s))+'%';
      $('.c-go').textContent=run?'Pausa':(i===0&&left===st[0].s?'Avvia':'Riprendi');
    }
    function go(n){i=Math.max(0,Math.min(st.length-1,n));left=st[i].s;shown=-1;paint();}
    function tick(){
      if(!run)return;var now=Date.now(),dt=(now-last)/1000;last=now;var before=Math.ceil(left);left-=dt;var after=Math.ceil(left);
      if(after!==before&&after<=3&&after>0)beep(660,.12);
      if(left<=0){
        if(i>=st.length-1){run=false;clearInterval(timer);c.classList.add('done');$('.c-name').textContent='Sessione completata';$('.c-lab').textContent='Ottimo lavoro. Annota eventuali fastidi.';$('.c-time').textContent='0:00';$('.c-go').textContent='Ricomincia';beep(880,.6);buzz([200,100,200]);rel();return;}
        i++;left=st[i].s;beep(st[i].k==='work'?990:520,.35);buzz(st[i].k==='work'?300:120);
      }
      paint();
    }
    function req(){try{navigator.wakeLock&&navigator.wakeLock.request('screen').then(function(l){lock=l;}).catch(function(){});}catch(e){}}
    function rel(){try{lock&&lock.release();lock=null;}catch(e){}}
    $('.c-go').addEventListener('click',function(){
      if(c.classList.contains('done')){c.classList.remove('done');go(0);}
      run=!run;if(run){last=Date.now();timer=setInterval(tick,200);req();beep(990,.2);}else{clearInterval(timer);rel();}
      paint();});
    $('.c-skip').addEventListener('click',function(){go(i+1);});
    $('.c-prev').addEventListener('click',function(){go(left<st[i].s-2?i:i-1);});
    document.addEventListener('visibilitychange',function(){if(run&&document.visibilityState==='visible'){req();}});
    paint();
  });
})();
"""
SVG_DEFS = '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><marker id="mvh" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--signal)"/></marker></defs></svg>'
