#!/usr/bin/env python3
"""make_trainer_artifact.py - Pagina Artifact "Trainer Stefano" (vista telefono, app Claude).
Uso: python3 make_trainer_artifact.py <giorni.json> <output.html>
Mostra allenamento + alimentazione del giorno di generazione e dei 3 giorni successivi (4 giorni).
Il file di output NON ha doctype/html/head/body (li aggiunge l'Artifact al publish).
JSON: {"aggiornato": "...", "gara": {"nome","data"},
       "peso": {"kg": ultima pesata, "data": "AAAA-MM-GG", "obiettivo_kg": prossima milestone, "obiettivo_data": "AAAA-MM-GG"}
               (testata: kg mancanti al prossimo obiettivo; facoltativo),
       "stime": ["Stima maratona 3:25 (3:20-3:30)", "Stima mezza 1:36-1:37"] (testata, accanto ai giorni alla gara; facoltativo), "sintesi": "...", "in_sospeso": [..],
       "giorni": [{"data":"AAAA-MM-GG","etichetta":"Sab 31/10","tipo":"...","stato":"fatto|oggi|piano",
                   "allenamento":{"titolo":"...","righe":[["voce","testo"],...]},
                   "alimentazione":{"livello":"...","righe":[["ora","pasto","cosa"],...],"note":"..."},
                   "note":["...",...]}]}
       Giorno con Core/esercizi in casa: "core": {"protocollo":"standard+polpacci"|"standard"|"polpacci","quando":"..."}
       (lista esercizi illustrata + sessione guidata con timer, libreria in trainer_esercizi.py).
       "brief_md": percorso del markdown completo del brief serale -> scheda "Brief" (dal 24/11/2026 il brief
       NON va piu' in Brief/: e' solo in questa scheda; percorso relativo = rispetto al file JSON).
Nel testo: **grassetto** ammesso.
"""
import sys, os, json, re, html, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trainer_esercizi as TE

def t(s):
    s = html.escape(str(s), quote=False)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)

CSS = r"""
:root{
  /* Layout: intestazione con conto alla rovescia, 4 schede-giorno scorrevoli, pannello del giorno a blocchi */
  --bg:#F3F5F2; --surface:#FFFFFF; --fg:#17201B; --muted:#5A6A61; --line:#D5DDD7;
  --accent:#0E6B5A; --accent-ink:#FFFFFF; --signal:#B57C00; --done:#3B7A37; --soft:#E7EEE9;
  --f-display:"Barlow Condensed","Arial Narrow",Arial,sans-serif;
  --f-body:"Source Sans 3","Segoe UI",Roboto,Helvetica,Arial,sans-serif;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --bg:#0F1412; --surface:#161E1A; --fg:#E2E9E4; --muted:#93A399; --line:#2A3631;
  --accent:#55C4A8; --accent-ink:#0F1412; --signal:#E2B04A; --done:#7DC47A; --soft:#1C2621; color-scheme:dark}}
:root[data-theme="dark"]{
  --bg:#0F1412; --surface:#161E1A; --fg:#E2E9E4; --muted:#93A399; --line:#2A3631;
  --accent:#55C4A8; --accent-ink:#0F1412; --signal:#E2B04A; --done:#7DC47A; --soft:#1C2621; color-scheme:dark}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--fg);font-family:var(--f-body);font-size:15px;line-height:1.5;
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:14px 32px}
.wrap{max-width:760px;margin:0 auto;display:flex;flex-direction:column;gap:14px}
header{display:flex;flex-direction:column;gap:6px}
.eyebrow{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.toprow{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap}
h1{font-family:var(--f-display);font-weight:700;font-size:34px;line-height:1;margin:0;text-wrap:balance}
.bib{font-family:var(--f-display);font-weight:700;font-size:15px;letter-spacing:.04em;border:2px solid var(--signal);color:var(--signal);
  border-radius:4px;padding:3px 9px;white-space:nowrap;font-variant-numeric:tabular-nums}
.bibs{display:flex;gap:6px;flex-wrap:wrap}
.sintesi{margin:0;color:var(--fg);max-width:65ch}
.days{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.day{appearance:none;border:1px solid var(--line);background:var(--surface);color:var(--fg);border-radius:8px;padding:8px 6px;
  text-align:left;cursor:pointer;display:flex;flex-direction:column;gap:1px;min-width:0;font:inherit}
.day .dw{font-family:var(--f-display);font-weight:700;font-size:20px;line-height:1.05}
.day .dt{font-size:12px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.day .st{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.day[aria-selected="true"]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.day[aria-selected="true"] .dt,.day[aria-selected="true"] .st{color:var(--accent-ink);opacity:.85}
.day:focus-visible{outline:3px solid var(--signal);outline-offset:2px}
.panel{display:flex;flex-direction:column;gap:14px}
section.block{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px;display:flex;flex-direction:column;gap:8px;min-width:0}
h2{font-family:var(--f-display);font-weight:600;font-size:22px;line-height:1.1;margin:0;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
h2 .tag{font-family:var(--f-body);font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.pill{font-family:var(--f-body);font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;border-radius:999px;padding:2px 8px;background:var(--soft);color:var(--muted)}
.pill.fatto{color:var(--done)} .pill.oggi{color:var(--signal)}
.scroll{overflow-x:auto;min-width:0}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th,td{text-align:left;vertical-align:top;padding:7px 8px;border-top:1px solid var(--line)}
tr:first-child th,tr:first-child td{border-top:none}
th{font-weight:600;color:var(--muted);white-space:nowrap;width:1%}
td.ora{white-space:nowrap;color:var(--muted);width:1%}
td.pasto{font-weight:600;width:1%;min-width:88px}
.lvl{font-size:13px;color:var(--muted);margin:0}
ul.note{margin:0;padding-left:18px;display:flex;flex-direction:column;gap:4px}
.sospeso{font-size:13px;color:var(--muted)}
.sospeso ul{margin:4px 0 0;padding-left:18px}
footer{font-size:12px;color:var(--muted)}
@media (max-width:420px){h1{font-size:30px}.day .dw{font-size:18px}td.pasto{min-width:76px}}
@media (prefers-reduced-motion:no-preference){.panel{animation:none}}
.days.five{grid-template-columns:repeat(5,minmax(0,1fr))}
.day.brief .dw{font-size:18px}
.bwrap{display:flex;flex-direction:column;gap:10px}
.bwrap h1{font-size:26px}
.bwrap .bhead{margin:0;color:var(--muted);font-size:13px}
details.bsec{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
details.bsec>summary{font-family:var(--f-display);font-weight:600;font-size:21px;cursor:pointer;list-style-position:outside}
details.bsec[open]>summary{margin-bottom:8px}
.bwrap h3{font-family:var(--f-display);font-weight:600;font-size:18px;margin:10px 0 4px}
.bwrap p{margin:6px 0}.bwrap ul{margin:4px 0 8px;padding-left:20px}
.bwrap blockquote{margin:6px 0;color:var(--muted);font-size:13px}
.bwrap table{font-size:13px;margin:6px 0}.bwrap thead th{border-bottom:2px solid var(--line);white-space:normal;width:auto;color:var(--fg)}
@media (max-width:420px){.day.brief .dw{font-size:16px}.days.five .day .dw{font-size:16px}}
"""+TE.CSS

JS = r"""
(function(){
  var btns=[].slice.call(document.querySelectorAll('.day'));
  var panels=[].slice.call(document.querySelectorAll('.panel'));
  function show(id){
    var found=false;
    btns.forEach(function(b){var on=b.dataset.id===id;b.setAttribute('aria-selected',on?'true':'false');b.tabIndex=on?0:-1;if(on)found=true;});
    panels.forEach(function(p){p.hidden=p.id!==id;});
    return found;
  }
  btns.forEach(function(b,i){
    b.addEventListener('click',function(){show(b.dataset.id);});
    b.addEventListener('keydown',function(e){
      var k=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0; if(!k)return;
      var n=btns[(i+k+btns.length)%btns.length]; n.focus(); show(n.dataset.id);
    });
  });
  var h=(location.hash||'').replace('#','');
  if(h && show(h)) return;
  var d=new Date(), today=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  var pick=null;
  btns.forEach(function(b){ if(!pick && /^\d/.test(b.dataset.date||'') && b.dataset.date>=today) pick=b.dataset.id; });
  if(!pick){btns.forEach(function(b){if(/^\d/.test(b.dataset.date||''))pick=b.dataset.id;});}
  show(pick||btns[0].dataset.id);
})();
"""

def _inl(x):
    x = html.escape(x, quote=False)
    x = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", x)
    x = re.sub(r"(?<![\w*])_(.+?)_(?![\w])", r"<em>\1</em>", x)
    x = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", x)
    x = re.sub(r"`(.+?)`", r"<code>\1</code>", x)
    return x

def brief_html(md):
    out = []; sec_open = False; lst = False; tab = []
    def flush_tab():
        nonlocal tab
        if not tab: return
        rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tab]
        body = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
        h = '<div class="scroll"><table><thead><tr>' + "".join(f"<th>{_inl(c)}</th>" for c in body[0]) + "</tr></thead><tbody>"
        h += "".join("<tr>" + "".join(f"<td>{_inl(c)}</td>" for c in r) + "</tr>" for r in body[1:]) + "</tbody></table></div>"
        out.append(h); tab = []
    def close_list():
        nonlocal lst
        if lst: out.append("</ul>"); lst = False
    first = True
    for line in md.splitlines():
        L = line.rstrip()
        if L.startswith("|"):
            close_list(); tab.append(L); continue
        flush_tab()
        if L.startswith("PUSH:") or L.strip() == "---": close_list(); continue
        if L.startswith("# "):
            close_list(); out.append(f"<h1>{_inl(L[2:])}</h1>"); continue
        if L.startswith("## "):
            close_list()
            if sec_open: out.append("</details>")
            out.append(f'<details class="bsec"{" open" if first else ""}><summary>{_inl(L[3:])}</summary>'); sec_open = True; first = False; continue
        if L.startswith("### "):
            close_list(); out.append(f"<h3>{_inl(L[4:])}</h3>"); continue
        m = re.match(r"\s*[-*] (.*)", L)
        if m:
            if not lst: out.append("<ul>"); lst = True
            out.append(f"<li>{_inl(m.group(1))}</li>"); continue
        close_list()
        if not L.strip(): continue
        if L.startswith(">"): out.append(f"<blockquote>{_inl(L.lstrip('> '))}</blockquote>"); continue
        out.append(f"<p>{_inl(L)}</p>")
    flush_tab(); close_list()
    if sec_open: out.append("</details>")
    return '<div class="bwrap">' + "\n".join(out) + "</div>"

def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    g = data["giorni"][:4]
    gara = data.get("gara", {})
    gd = gara.get("data")
    countdown = ""
    if gd:
        base = datetime.date.fromisoformat(g[0]["data"])
        n = (datetime.date.fromisoformat(gd) - base).days
        countdown = f'{t(gara.get("nome","Gara"))} · {n} gg'
    out = []
    out.append('<title>Trainer Stefano</title>\n<meta name="claude:viewport-fit-sides" content="cover">')
    out.append('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
    out.append('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">')
    out.append(f"<style>{CSS}</style>")
    out.append('<div class="wrap">')
    out.append('<header>')
    out.append(f'<div class="eyebrow">Aggiornato {t(data.get("aggiornato",""))}</div>')
    peso_bib = ""
    pz = data.get("peso") or {}
    try:
        kg = float(pz["kg"]); ob = float(pz["obiettivo_kg"])
        diff = round(kg - ob, 1)
        f1 = lambda x: f"{x:.1f}".replace(".", ",")
        od = pz.get("obiettivo_data")
        quando = (" · " + datetime.date.fromisoformat(od).strftime("%d/%m")) if od else ""
        peso_bib = (f"−{f1(diff)} kg a {f1(ob)}{quando}" if diff > 0 else f"{f1(ob)} kg raggiunto{quando}")
    except (KeyError, TypeError, ValueError):
        peso_bib = ""
    stime = [t(x) for x in (data.get("stime") or []) if x]
    bibs = "".join(f'<span class="bib">{b}</span>' for b in [countdown] + stime + [t(peso_bib)] if b)
    out.append('<div class="toprow"><h1>Trainer Stefano</h1>' + (f'<div class="bibs">{bibs}</div>' if bibs else '') + '</div>')
    if data.get("sintesi"): out.append(f'<p class="sintesi">{t(data["sintesi"])}</p>')
    out.append('</header>')
    bmd = None
    if data.get("brief_md"):
        bp = data["brief_md"]
        if not os.path.isabs(bp): bp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), bp)
        try: bmd = open(bp, encoding="utf-8").read()
        except OSError: bmd = None
    out.append(TE.SVG_DEFS)
    out.append('<nav class="days' + (' five' if bmd else '') + '" role="tablist" aria-label="Giorni">')
    for d in g:
        did = "g-" + d["data"]
        dw, _, dt = d["etichetta"].partition(" ")
        st = {"fatto":"fatto","oggi":"oggi"}.get(d.get("stato",""), "")
        out.append(f'<button class="day" role="tab" id="tab-{did}" aria-controls="{did}" aria-selected="false" data-id="{did}" data-date="{d["data"]}">'
                   f'<span class="dw">{t(dw)} {t(dt)}</span><span class="dt">{t(d.get("tipo",""))}</span>'
                   + (f'<span class="st">{st}</span>' if st else '') + '</button>')
    if bmd:
        out.append('<button class="day brief" role="tab" id="tab-brief" aria-controls="brief" aria-selected="false" data-id="brief" data-date="brief"><span class="dw">Brief</span><span class="dt">resoconto</span></button>')
    out.append('</nav>')
    for d in g:
        did = "g-" + d["data"]
        out.append(f'<div class="panel" id="{did}" role="tabpanel" aria-labelledby="tab-{did}">')
        a = d.get("allenamento")
        if a:
            stato = d.get("stato","")
            pill = f' <span class="pill {stato}">{t(stato)}</span>' if stato in ("fatto","oggi") else ''
            out.append(f'<section class="block"><h2>{t(a.get("titolo","Allenamento"))}{pill}<span class="tag">Allenamento</span></h2>')
            out.append('<div class="scroll"><table>')
            for r in a.get("righe", []):
                out.append(f'<tr><th scope="row">{t(r[0])}</th><td>{t(r[1])}</td></tr>')
            out.append('</table></div></section>')
        if d.get("core"):
            out.append(TE.section(d["core"], d["data"]))
        f = d.get("alimentazione")
        if f:
            out.append(f'<section class="block"><h2>Alimentazione<span class="tag">{t(f.get("livello",""))}</span></h2>')
            out.append('<div class="scroll"><table>')
            for r in f.get("righe", []):
                out.append(f'<tr><td class="ora">{t(r[0])}</td><td class="pasto">{t(r[1])}</td><td>{t(r[2])}</td></tr>')
            out.append('</table></div>')
            if f.get("note"): out.append(f'<p class="lvl">{t(f["note"])}</p>')
            out.append('</section>')
        if d.get("note"):
            out.append('<section class="block"><h2>Da ricordare</h2><ul class="note">' + "".join(f'<li>{t(x)}</li>' for x in d["note"]) + '</ul></section>')
        out.append('</div>')
    if bmd:
        out.append('<div class="panel" id="brief" role="tabpanel" aria-labelledby="tab-brief" hidden>' + brief_html(bmd) + '</div>')
    if data.get("in_sospeso"):
        out.append('<div class="sospeso"><strong>Decisioni in attesa</strong><ul>' + "".join(f'<li>{t(x)}</li>' for x in data["in_sospeso"]) + '</ul></div>')
    out.append(f'<footer>Opinione e proposte del trainer: le decisioni restano tue. Resoconto completo nella scheda Brief.</footer>')
    out.append('</div>')
    out.append(f"<script>{JS}\n{TE.JS}</script>")
    open(sys.argv[2], "w", encoding="utf-8").write("\n".join(out))
    print("OK", sys.argv[2])

if __name__ == "__main__":
    main()
