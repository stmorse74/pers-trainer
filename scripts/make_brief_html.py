#!/usr/bin/env python3
"""
make_brief_html.py - Converte il brief (markdown) in HTML email-ready per TrainerStefano.
Uso:  python3 make_brief_html.py <input.md> <output.html>

Dal 05/10/2026: genera una PAGINA HTML completa per la lettura da CELLULARE (meta viewport,
UTF-8, tabelle scorrevoli in orizzontale, una TAB per ogni sezione ## — CSS puro, senza JavaScript), aperta dal link della notifica push di Power Automate.
Riga opzionale nel markdown:  PUSH: <testo breve della notifica>  (non viene mostrata nella pagina;
finisce nel marcatore <!--PUSH:...--> letto da Power Automate). Se assente, si usa il titolo H1.
Supporta: # H1 / ## H2 / ### H3, paragrafi, **grassetto**, *corsivo*, elenchi (- *),
tabelle pipe ( | a | b | ), citazioni (>), righello (---). Le emoji sono mantenute.
Pure Python: nessuna dipendenza esterna.
"""
import sys, os, re, html as _html

NAVY="#1F3A5F"; ACC="#2E6CA4"; GRID="#B8C4D2"; ALT="#EEF2F7"; MUTED="#666666"
ST = {
 "wrap":"max-width:760px;margin:0 auto;padding:12px 14px;box-sizing:border-box;font-family:Arial,Helvetica,sans-serif;color:#333;font-size:14px;line-height:1.5;",
 "h1":f"color:{NAVY};font-size:21px;font-weight:bold;margin:0 0 2px;",
 "h2":f"color:{ACC};font-size:16px;font-weight:bold;margin:18px 0 6px;border-bottom:2px solid {ALT};padding-bottom:3px;",
 "h3":f"color:{NAVY};font-size:14px;font-weight:bold;margin:12px 0 4px;",
 "p":"margin:5px 0;",
 "ul":"margin:5px 0 9px;padding-left:22px;",
 "li":"margin:2px 0;",
 "quote":f"color:{MUTED};font-style:italic;font-size:13px;margin:6px 0;",
 "table":"border-collapse:collapse;width:100%;font-size:13px;margin:0;",
 "th":f"background:{NAVY};color:#ffffff;text-align:left;padding:6px 9px;border:1px solid {GRID};font-weight:bold;",
 "td":f"padding:6px 9px;border:1px solid {GRID};vertical-align:top;",
}

def esc(t): return _html.escape(t, quote=False)
def inline(t):
    t = esc(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*(?!\s)([^*]+?)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"`([^`]+)`", r"<code style='background:#f2f2f2;padding:0 3px;border-radius:3px;'>\1</code>", t)
    return t

def split_row(line):
    s=line.strip()
    if s.startswith("|"): s=s[1:]
    if s.endswith("|"): s=s[:-1]
    return [c.strip() for c in s.split("|")]
def is_sep(cells):
    return any(cells) and all(re.match(r"^:?-{2,}:?$",c.strip()) for c in cells if c.strip()!="")

def render_table(rows):
    head=rows[0]; body=rows[1:]
    out=[f'<div style="overflow-x:auto;-webkit-overflow-scrolling:touch;margin:8px 0;"><table role="presentation" style="{ST["table"]}"><thead><tr>']
    for c in head: out.append(f'<th style="{ST["th"]}">{inline(c)}</th>')
    out.append("</tr></thead><tbody>")
    for i,r in enumerate(body):
        bg = "#ffffff" if i%2==0 else ALT
        out.append("<tr>")
        for c in r: out.append(f'<td style="{ST["td"]}background:{bg};">{inline(c)}</td>')
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)

PUSH=None; TITLE=None
def plain(t):
    return re.sub(r"[*`]","",t).strip()
def convert(md):
    global PUSH, TITLE
    lines=md.splitlines(); i=0; out=[]; bullets=[]
    def flush():
        nonlocal bullets
        if bullets:
            out.append(f'<ul style="{ST["ul"]}">'+"".join(f'<li style="{ST["li"]}">{inline(b)}</li>' for b in bullets)+"</ul>")
            bullets=[]
    while i<len(lines):
        line=lines[i]; i+=1
        s=line.strip()
        if not s: flush(); continue
        if s.startswith("PUSH:"): PUSH=plain(s[5:]); continue
        if s.startswith("|"):
            flush(); block=[s]
            while i<len(lines) and lines[i].strip().startswith("|"): block.append(lines[i].strip()); i+=1
            rows=[split_row(b) for b in block]; rows=[r for r in rows if not is_sep(r)]
            if rows: out.append(render_table(rows))
            continue
        if re.match(r"^---+$",s): flush(); out.append(f'<hr style="border:none;border-top:1px solid {GRID};margin:12px 0;">'); continue
        if s.startswith("### "): flush(); out.append(f'<h3 style="{ST["h3"]}">{inline(s[4:])}</h3>'); continue
        if s.startswith("## "): flush(); out.append(f'<h2 style="{ST["h2"]}">{inline(s[3:])}</h2>'); continue
        if s.startswith("# "):
            if TITLE is None: TITLE=plain(s[2:])
            flush(); out.append(f'<h1 style="{ST["h1"]}">{inline(s[2:])}</h1>'); continue
        if s.startswith("> "): flush(); out.append(f'<p style="{ST["quote"]}">{inline(s[2:])}</p>'); continue
        m=re.match(r"^[-*]\s+(.*)",s)
        if m: bullets.append(m.group(1)); continue
        flush(); out.append(f'<p style="{ST["p"]}">{inline(s)}</p>')
    flush()
    # --- suddivisione in TAB (una per ogni ## sezione), CSS-only: funziona anche senza JavaScript
    head_parts=[]; secs=[]
    for blk in out:
        if blk.startswith("<h2"):
            secs.append([re.sub(r"<[^>]+>","",blk), []])
        elif secs: secs[-1][1].append(blk)
        else: head_parts.append(blk)
    LABELS=[("allenamento","Allenamento"),("alimentar","Nutrizione"),("peso","Peso"),("prontezza","Prontezza"),
            ("analisi","Analisi"),("metriche","Metriche"),("decisioni","Decisioni"),("pipeline","Pipeline")]
    def short(t):
        tl=t.lower()
        for k,v in LABELS:
            if k in tl: return v
        return t[:14]
    css=["body{margin:0;background:#fff;-webkit-text-size-adjust:100%}",
         ".tabs>input{position:absolute;opacity:0;pointer-events:none}",
         f".bar{{display:flex;overflow-x:auto;-webkit-overflow-scrolling:touch;gap:6px;position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:2px solid {ALT};z-index:5;scrollbar-width:none}}",
         ".bar::-webkit-scrollbar{display:none}",
         f".bar label{{flex:0 0 auto;padding:7px 12px;border-radius:16px;background:{ALT};color:{NAVY};font:bold 13px Arial,Helvetica,sans-serif;cursor:pointer;white-space:nowrap}}",
         ".panel{display:none;padding-top:4px}"]
    inputs=[]; labels=[]; panels=[]
    for n,(t,blocks) in enumerate(secs,1):
        inputs.append(f'<input type="radio" name="tab" id="t{n}"'+(' checked' if n==1 else '')+'>')
        labels.append(f'<label for="t{n}">{esc(short(t))}</label>')
        panels.append(f'<section class="panel" id="p{n}"><h2 style="{ST["h2"]}">{esc(t)}</h2>\n'+"\n".join(blocks)+'</section>')
        css.append(f"#t{n}:checked~.panels #p{n}{{display:block}}")
        css.append(f"#t{n}:checked~.bar label[for=t{n}]{{background:{NAVY};color:#fff}}")
    if secs:
        tabs='<div class="tabs">'+"".join(inputs)+'<nav class="bar">'+"".join(labels)+'</nav><div class="panels">'+"\n".join(panels)+'</div></div>'
    else:
        tabs=""
    body=f'<div style="{ST["wrap"]}">\n'+"\n".join(head_parts)+"\n"+tabs+"\n</div>\n"
    push=(PUSH or TITLE or "Brief TrainerStefano").replace("--","-")
    title=esc(TITLE or "Brief TrainerStefano")
    return ('<!DOCTYPE html>\n<html lang="it"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title}</title><style>'+"".join(css)+'</style></head>\n<!--PUSH:'+push+'-->\n'
            '<body>\n'+body+'</body></html>\n')

def main():
    if len(sys.argv)<3:
        print("Uso: make_brief_html.py <input.md> <output.html>"); sys.exit(1)
    src,out=sys.argv[1],sys.argv[2]
    md=open(src,encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True)
    html_out=convert(md)
    open(out,"w",encoding="utf-8").write(html_out)
    print("HTML creato:",out)

if __name__=="__main__":
    main()
