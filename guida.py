"""Guida passo-passo con timer (UC7 / PassoCottura), tutta lato browser."""
import json, re

def durata(testo):
    """Secondi indicati nel testo del passo (0 se non ce ne sono)."""
    t = testo.lower()
    if re.search(r"mezz.?ora", t): return 1800
    m = re.search(r"(\d+)(?:\s*(?:-|–|/|a|o)\s*\d+)?\s*(second|sec\b|minut|min\b|or[ae]\b)", t)
    if not m: return 0
    return int(m[1]) * (1 if m[2].startswith("sec") else 60 if m[2].startswith("min") else 3600)
HTML = """<style>body{margin:0;font-family:Nunito,system-ui,sans-serif;text-align:center;color:#1f2a1c}
#c{border:2px solid #e8eee2;border-radius:24px;padding:18px;background:#fff}#c.fine{background:#ffe9a8;animation:l .6s 6 alternate}
@keyframes l{to{background:#ffb4a2}}#t{font-size:52px;font-weight:800}p{font-size:18px;min-height:52px}
button{border:0;border-radius:99px;padding:11px 18px;margin:3px;font-weight:800;background:#eef3e8;cursor:pointer}
.v{background:#8cc63f;color:#fff}</style><div id=c><b id=n></b><p id=x></p><div style="display:flex;justify-content:center;align-items:center;gap:10px"><button id=me>−1</button><div id=t></div><button id=pi>+1</button></div>
<button class=v id=go>Avvia</button><button id=pa>Pausa</button><button id=re>Reset</button><br>
<button id=pr>← Indietro</button><button id=nx>Avanti →</button></div><script>
const P=__P__,$=id=>document.getElementById(id);let i=0,r=0,h=null,end=0,au;
const stop=()=>{clearInterval(h);h=null};
const draw=()=>{$('t').textContent=String(r/60|0).padStart(2,'0')+':'+String(r%60).padStart(2,'0')};
function load(){stop();r=P[i].sec;$('n').textContent='Passo '+(i+1)+' di '+P.length;$('x').textContent=P[i].testo;$('c').className='';draw()}
function beep(){[0,.4,.8].forEach(d=>{const o=au.createOscillator();o.connect(au.destination);o.frequency.value=880;o.start(au.currentTime+d);o.stop(au.currentTime+d+.25)})}
$('go').onclick=()=>{if(h||!r)return;au=au||new AudioContext();au.resume();$('c').className='';end=Date.now()+r*1000;
h=setInterval(()=>{r=Math.max(0,Math.round((end-Date.now())/1000));draw();if(!r){stop();$('c').className='fine';$('x').textContent='⏰ Tempo scaduto!';beep()}},250)};
const add=d=>{r=Math.max(0,r+d);if(h)end+=d*1000;$('c').className='';draw()};$('me').onclick=()=>add(-60);$('pi').onclick=()=>add(60);$('pa').onclick=stop;$('re').onclick=load;$('pr').onclick=()=>{if(i){i--;load()}};$('nx').onclick=()=>{if(i<P.length-1){i++;load()}};load();</script>"""

def html_guida(passi):
    passi = [{**p, "sec": p["sec"] or durata(p["testo"])} for p in passi]
    return HTML.replace("__P__", json.dumps(passi).replace("<", "\\u003c"))
