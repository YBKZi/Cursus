#!/usr/bin/env python3
"""Genera studio/index.html (motore di studio) a partire dall'app di Filippo.
Uso: python3 tools/build_studio.py <index.html di Filippo> <cartella fonts di Filippo>
Nessun contenuto di studio finisce nel file: i corsi arrivano a runtime dalla pagina principale (postMessage)."""
import colorsys, os, re, shutil, sys

SRC, FONTS = sys.argv[1], sys.argv[2]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio")
s = open(SRC, encoding="utf-8").read()


def rep(t, old, new, count=1):
    n = t.count(old)
    if n != count:
        raise SystemExit("patch fallita (%dx invece di %d): %r" % (n, count, old[:90]))
    return t.replace(old, new)


def cut(t, a, b, new="", incl_b=False):
    i = t.index(a)
    j = t.index(b, i)
    if incl_b:
        j += len(b)
    return t[:i] + new + t[j:]


# ---------- parti ----------
css = s[s.index("<style>") + 7:s.index("</style>")]
body = s[s.index("<body>") + 6:s.index("<script>")]
js = s[s.index('(function(){\n"use strict";'):s.index("</script>")]

# ---------- colori: rosa -> blu (solo tonalità rosa, il resto resta com'è) ----------
HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")


def shift(r, g, b):
    h, l, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    h *= 360
    if sat < .12 or not (300 <= h < 344):
        return r, g, b
    h2 = 218 + (h - 336) * .5
    r2, g2, b2 = colorsys.hls_to_rgb(h2 / 360, l, sat)
    return round(r2 * 255), round(g2 * 255), round(b2 * 255)


def recolor(t):
    t = HEX.sub(lambda m: "#%02X%02X%02X" % shift(int(m.group(1)[0:2], 16), int(m.group(1)[2:4], 16), int(m.group(1)[4:6], 16)), t)
    t = RGB.sub(lambda m: m.group(0)[:m.group(0).index("(") + 1] + "%d,%d,%d" % shift(int(m.group(1)), int(m.group(2)), int(m.group(3))), t)
    return t


css = recolor(css)

# ---------- JS: tagli ----------
# tracking, notifiche, service worker: via
i = js.index('try{if("serviceWorker" in navigator&&location.protocol!=="file:")addEventListener("load"')
j = js.rindex("})();")
js = js[:i] + "};\n"

# avvio ritardato: la pagina principale manda i corsi
js = rep(js, '(function(){\n"use strict";', 'window.__boot=function(INIT){\n"use strict";')

# dati: BQM
js = re.sub(r"^const BQM=.*$", "", js, flags=re.M)
js = rep(js, "mp=BQM[CID]||{}", "mp=C.bqm||{}")

# corsi
i = js.index("const COURSES={")
j = js.index("function defCourse()")
js = js[:i] + r'''const COURSES={};
function mkCourse(d){
  const dd={secs:d.secs,topics:d.topics,sheets:d.sheets,cards:d.cards,plan:d.plan,srcs:d.srcs,qs:d.qs,col:d.col};
  return {id:d.id,title:d.title,sub:d.sub||"",fl:"Schede",corsoL:d.corsoL||"Dal corso",proveL:d.srcL,srcL:d.srcL,ptOk:d.ptOk,ptKo:d.ptKo,n:d.n,vmax:d.vmax,pass:d.pass,
    voto:p=>Math.max(0,Math.round(p*100)/100),flat:true,ev:Math.max(0,d.ptOk/(d.opz||4)+(1-1/(d.opz||4))*d.ptKo),exam:d.exam||null,bqm:d.bqm||{},
    nudge:"",votoNote:"",data:()=>dd,
    flow:'<p class="small" style="color:rgba(255,255,255,.85);margin:0 0 12px">'+esc(d.flowTxt||"")+'</p>',
    wt:t=>"~"+SECMAP[t.sec].n+" su "+d.n+" in prova",
    msg:v=>v>=d.vmax*.8?"Ottimo. Ripassa solo gli errori.":v>=d.pass?"Sufficiente. Guarda gli argomenti dove hai perso punti.":"Ancora sotto. Riprendi la scheda dell'argomento più debole e riprova."};
}
INIT.courses.forEach(d=>{COURSES[d.id]=mkCourse(d)});
''' + js[j:]

js = rep(js, 'return COURSES[c]?c:"f1"}', 'return COURSES[c]?c:Object.keys(COURSES)[0]}')
js = rep(js, 'if(!COURSES[id])id="stat";C=COURSES[id]', 'if(!COURSES[id])id=Object.keys(COURSES)[0];C=COURSES[id]')
js = rep(js, 'PFXC=id==="stat"?"":id+":"', 'PFXC=id+":"')

# esame / data
js = rep(js, 'const examDate=()=>{const x=EXMS.find(y=>!y.x&&courseOf(y)===CID),d=x&&exDate(x);return d||(CID==="f1"?new Date(2027,0,7):CID==="f3"?new Date(2026,11,16):new Date(2026,10,27))};',
         'const examDate=()=>{const e=C.exam;if(!e)return null;const p=e.split("-").map(Number);return new Date(p[0],p[1]-1,p[2])};')
js = rep(js, 'function daysLeft(){const n=new Date();const d0=new Date(n.getFullYear(),n.getMonth(),n.getDate());return Math.round((examDate()-d0)/864e5)}',
         'function daysLeft(){const d=examDate();if(!d)return 30;const n=new Date();const d0=new Date(n.getFullYear(),n.getMonth(),n.getDate());return Math.round((d-d0)/864e5)}')

# panoramica
js = rep(js, '  const info=impPanel();\n  const HN=CID==="stat"?["Statistica",""]:CID==="f3"?["Fondamenti","Modulo 3"]:["Fondamenti","Modulo 1"];',
         '  const info="";\n  const HN=[C.title,C.sub||""];')
js = rep(js, '<span class="pl2">${cd}</span>', '${C.exam?`<span class="pl2">${cd}</span>`:""}')
js = re.sub(r'  <details class="glass card more"><summary>Strategia d\'esame</summary>.*?</details>\n  \$\{trackCard\(\)\}\n  \$\{exDelBox\([^\n]*\)\}\n', "", js, flags=re.S)
if "Strategia d'esame" in js:
    raise SystemExit("strategia non rimossa")

# testi di contorno
js = rep(js, "<small>Impari il contenuto, non la lettera.</small>", "")
js = re.sub(r"<small>Solo in allenamento\. Spenta: vedi tutto alla fine\.</small>", "", js)
js = re.sub(r'<p class="small muted hint">Tocca di nuovo la risposta scelta per toglierla[^<]*</p>', "", js)

js = rep(js, 'const isDark=()=>THEME==="dark"||(THEME==="auto"&&window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches);',
         'const isDark=()=>{let p=null;try{p=parent.document.documentElement.getAttribute("data-theme")}catch(_){}if(p==="dark")return true;if(p==="light")return false;return !!(window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches)};')

# pannello materie
i = js.index("function vEsami(){")
j = js.index("function vMateria(){")
js = js[:i] + r'''function vEsami(){
  const cs=Object.keys(COURSES).map(id=>{const c=COURSES[id];return `<button class="glass card exc ${id===CID?"sel":""}" data-act="emb-course" data-c="${esc(id)}"><b>${esc(c.title)}</b>${c.sub?`<span>${esc(c.sub)}</span>`:""}</button>`}).join("");
  return `<div class="exs-top"><h1>Materie</h1></div><div class="stack exgrid">${cs}<div class="row"><button class="btn glassbtn" data-act="emb-mat">Aggiungi materiale</button><button class="btn" data-act="emb-exit">Esci</button></div></div>`;
}
''' + js[j:]
js = rep(js, 'const TABN={esami:"Esami",', 'const TABN={esami:"Materie",')
js = rep(js, '    case "exmenu":exOpen();break;',
         '    case "exmenu":exOpen();break;\n    case "emb-course":setCourse(D.c);go("piano");break;\n    case "emb-mat":exClose(false);parent.postMessage({t:"mat",c:CID},location.origin);break;\n    case "emb-exit":exClose(false);parent.postMessage({t:"exit"},location.origin);break;')
js = rep(js, 'aria-label="Esami">${MENUICO}', 'aria-label="Materie">${MENUICO}', count=js.count('aria-label="Esami">${MENUICO}'))

# esami seed: nessuno
js = cut(js, "const EX_SEED=[", "];\n", "const EX_SEED=[];\n", incl_b=True)

# chiavi di archivio
js = rep(js, 'const PFX="st1_"', 'const PFX="cs1_"')
js = rep(js, 'const KEYN="cmp.k",IMPN="cmp.imp";', 'const KEYN="cs.k",IMPN="cs.imp";')
js = re.sub(r'(["\'])sf\.', r"\1cs.", js)

# BG (sync in background del service worker): spento
i = js.index("const BG={q:true,")
j = js.index("window.SFBG=BG;")
j = js.index("\n", j)
js = js[:i] + 'const BG={q:false,on:false,clear(){},queue(){}};window.SFBG=BG;window.SFTODAY=()=>0;' + js[j:]

# rete: tramite la pagina principale
i = js.index("async function rpc(fn,body){")
j = js.index("const isAuthErr=")
js = js[:i] + r'''const RPCQ={};let RPCN=0;
window.addEventListener("message",e=>{if(e.origin!==location.origin)return;const m=e.data;if(m&&m.t==="rpcr"&&RPCQ[m.id]){const q=RPCQ[m.id];delete RPCQ[m.id];if(m.ok)q.res(m.res);else q.rej(Object.assign(new Error("rpc"),{code:m.code||0}))}});
function rpc(fn,body){return new Promise((res,rej)=>{const id=++RPCN;RPCQ[id]={res,rej};parent.postMessage({t:"rpc",id:id,fn:fn,body:body},location.origin);setTimeout(()=>{if(RPCQ[id]){delete RPCQ[id];rej(Object.assign(new Error("timeout"),{code:0}))}},20000)})}
''' + js[j:]
js = rep(js, "function show404(forget=true){\n  DEAD=true;SKEY=null;", "function show404(forget=true){return;\n  DEAD=true;SKEY=null;")
js = rep(js, "  SKEY=HKEY||stored;\n  if(!SKEY){show404();return}", '  SKEY="emb";')

# aggiornamento dati / cambio materia dalla pagina principale
js = rep(js, "initSync();\n", r'''window.__upd=function(cs){
  const cur=CID;Object.keys(COURSES).forEach(k=>delete COURSES[k]);cs.forEach(d=>{COURSES[d.id]=mkCourse(d)});
  Object.keys(BQC).forEach(k=>delete BQC[k]);
  setCourse(COURSES[cur]?cur:Object.keys(COURSES)[0],true);softRender();
};
window.__course=function(id){if(COURSES[id]&&id!==CID){setCourse(id);go("piano")}};
initSync();
''')

js = recolor(js)

# ---------- HTML ----------
body = body.replace('<div class="exs-panel" role="dialog" aria-label="Esami">', '<div class="exs-panel" role="dialog" aria-label="Materie">')

# ---------- CSS extra ----------
css += r'''
.exc{display:block;width:100%;text-align:left;padding:16px 18px}
.exc b{display:block;font-size:17px}
.exc span{display:block;font-size:14px;color:var(--muted);margin-top:2px}
.exc.sel{outline:2px solid var(--acc)}
:root{--ink:#0A0A0B;--ink2:#3C3C41;--muted:#6C6C72;--acc:#0B5FFF;--acc2:#0847C7;--accs:rgba(11,95,255,.1);
 --glass:rgba(244,244,247,.94);--glass2:rgba(236,236,240,.98);--line:rgba(0,0,0,.06);--hair:rgba(0,0,0,.08);
 --sh:0 10px 28px -16px rgba(10,30,90,.25);--grad:linear-gradient(135deg,#4B8BFF 0%,#0B5FFF 55%,#0847C7 100%)}
body{background:#fff}
body::before{background:radial-gradient(40% 30% at 8% 2%,rgba(91,150,255,.16) 0%,transparent 70%),radial-gradient(40% 30% at 96% 96%,rgba(91,150,255,.12) 0%,transparent 70%),#fff}
.sim::after{background:radial-gradient(circle,rgba(91,150,255,.45),transparent 65%)}
[data-theme=dark]{--ink:#F5F5F7;--ink2:#C9C9CE;--muted:#8E8E95;--acc:#5B96FF;--acc2:#8DB3FF;--accs:rgba(91,150,255,.18);
 --glass:rgba(255,255,255,.075);--glass2:rgba(255,255,255,.13);--line:rgba(255,255,255,.14);--hair:rgba(255,255,255,.1);
 --sh:0 1px 0 rgba(255,255,255,.1) inset,0 16px 36px -12px rgba(0,0,0,.55);--grad:linear-gradient(135deg,#6EA1FF 0%,#2F6BE0 55%,#1856C2 100%)}
[data-theme=dark] body{background:#000}
[data-theme=dark] body::before{background:
 radial-gradient(42% 36% at 6% 4%,rgba(60,110,230,.34) 0%,transparent 70%),
 radial-gradient(46% 40% at 88% 94%,rgba(60,110,230,.26) 0%,transparent 72%),
 radial-gradient(40% 36% at 0% 80%,rgba(110,70,210,.18) 0%,transparent 70%),#000;filter:none}
'''

head = '''<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Studio</title>
<script>document.documentElement.dataset.theme=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"</script>
<style>''' + css + '''</style>
</head>
<body>''' + body

prelude = r'''<script>
(function(){
var started=false;
window.addEventListener("message",function(e){
  if(e.origin!==location.origin)return;var m=e.data;if(!m||typeof m!=="object")return;
  if(m.t==="init"&&!started){started=true;window.__boot(m);}
  else if(m.t==="data"&&window.__upd)window.__upd(m.courses);
  else if(m.t==="course"&&window.__course)window.__course(m.id);
});
window.__ready=function(){try{parent.postMessage({t:"ready"},location.origin)}catch(_){}};
})();
'''

html = head + prelude + js + "\n__ready();\n</script>\n</body>\n</html>\n"
# i font si caricano relativi a studio/fonts
os.makedirs(os.path.join(OUT, "fonts"), exist_ok=True)
used = set(re.findall(r"url\(fonts/([^)]+)\)", html))
for f in used:
    shutil.copy(os.path.join(FONTS, f), os.path.join(OUT, "fonts", f))
open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(html)
print("ok", len(html), "byte;", len(used), "font")
