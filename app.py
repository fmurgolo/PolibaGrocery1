"""Interfaccia Streamlit a schermate."""
import re
from concurrent.futures import ThreadPoolExecutor
from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
import streamlit as st
import database as db, optimizer as op, servizi as sv
from ai_matcher import abbina
from guida import html_guida
from prezzi_online import offerte

st.set_page_config(page_title="PolibaGroceryASSISTANT", page_icon="🥗", layout="centered")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@500;700;900&display=swap');
.stApp{background:linear-gradient(180deg,#eef8df 0,#fbfcf8 320px);font-family:Nunito,sans-serif}
.block-container{max-width:640px;padding-top:3.5rem}
h1,h2,h3,p,label,button{font-family:Nunito,sans-serif!important}
h2{font-weight:900!important;letter-spacing:-.03em}
.stButton button{border-radius:99px;min-height:50px;font-weight:900}
.stButton button[kind="primary"]{box-shadow:0 5px 0 #6b9f2b}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:24px;background:#fff;box-shadow:0 6px 18px #31540f12}
[data-testid="stToolbar"],#GithubIcon,#MainMenu,footer{display:none!important}
.st-key-nav [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:4px}
.st-key-nav [data-testid="stColumn"]{min-width:0}
.st-key-nav button{padding:4px 2px}.st-key-nav button p{font-size:clamp(11px,3vw,15px)}
.logo{text-align:center;font-weight:900;font-size:clamp(20px,6vw,32px);color:#315414}.logo span{color:#7db92f}
.hero{text-align:center;font-size:46px;line-height:2;animation:f 2.5s ease-in-out infinite alternate}
@keyframes f{to{transform:translateY(-10px)}}
</style><div class="logo">🥗 PolibaGrocery<span>ASSISTANT</span></div>""", unsafe_allow_html=True)

S = st.session_state
for k in list(S):                      # mantiene le scelte cambiando schermata
    if k.startswith(("p_", "s_")): S[k] = S[k]
base = dict(page=0, cap="70125", p_cap="70125", p_porz=2, p_veg=False, p_vegana=False, p_evita=[], p_tempo=40,
            p_cat=[], p_disp=[], p_prio="Bilanciata", p_raggio=1200, p_nmax=2, p_eur=0.1, p_w1=.5, p_w2=.2, p_w3=.3)
for k, v in base.items(): S.setdefault(k, v)

def segreto(n, d=""):
    try: return st.secrets.get(n, d)
    except Exception: return d

RICETTE, INFO = db.carica(), db.INFO
scelte_var = {i: S.setdefault(f"p_var_{i}", v[0]) for i, v in db.VARIANTI.items()}
chiave = segreto("SERPAPI_KEY")

def cerca(i, var=None, unita=None):
    if not chiave: return {}
    try: return offerte(i, var if var is not None else scelte_var.get(i, ""), chiave, unita or INFO.get(i, ("", "g"))[1])
    except Exception:
        st.error(f"Ricerca online non riuscita per {i}."); return {}

def vai(p): S.page = p
def emoji(i): return INFO.get(i, ("🛒",))[0]
def nome(i): return f"{i} {scelte_var[i]}" if i in scelte_var else i
def unitario(i, o):
    u = INFO.get(i, ("", "g"))[1]
    return f"{o['prezzo']/o['formato']:.2f} €/pz" if u == "pz" else f"{o['prezzo']/o['formato']*1000:.2f} €/{'l' if u=='ml' else 'kg'}"

PAGINE = ["Home","Preferenze","Ingredienti","Ricette","Spesa","Cucina","Chef AI","Prodotti"]
page = S.page
if page:
    with st.container(key="nav"):
        for col, (testo, p) in zip(st.columns(5), [("🏠 Home",0),("✨ Chef",6),("🔍 Prezzi",7),("🛒 Spesa",4),("🍳 Cucina",5)]):
            col.button(testo, key=f"nav{p}", on_click=vai, args=(p,), use_container_width=True)
if 1 <= page <= 5: st.progress(page / 5, text=f"Passo {page} di 5 · {PAGINE[page]}")

w = [S.p_w1, S.p_w2, S.p_w3]; pesi = [x / (sum(w) or 1) for x in w]
dispensa = set(S.p_disp)

def dosi_di(nomi):
    dosi = {}
    for n in nomi:
        for i, q in RICETTE[n]["dosi"].items():
            if i not in dispensa: dosi[i] = dosi.get(i, 0) + q * S.p_porz
    return dosi

def costi_di(dosi):
    trovate = {i: cerca(i) for i in dosi}
    return trovate, {i: {n: op.costo(o, dosi[i]) for n, o in f.items()} for i, f in trovate.items()}

def precarica(ingredienti):
    """Scalda la cache con più ricerche insieme."""
    if not chiave: return
    ctx = get_script_run_ctx()
    def una(i):
        add_script_run_ctx(ctx=ctx)
        try: sv.query_google_shopping(f"{i} {scelte_var.get(i, '')}", chiave)
        except Exception: pass
    with st.spinner("Cerco i prezzi…"), ThreadPoolExecutor(6) as ex:
        list(ex.map(una, ingredienti))

_memo = []
def classifica():
    if _memo: return _memo[0]
    precarica({i for r in RICETTE.values() for i in r["dosi"] if i not in dispensa})
    out = []
    for n, r in RICETTE.items():
        if (S.p_veg and not r["vegetariana"]) or (S.p_vegana and not r["vegana"]) or r["tempo"] > S.p_tempo \
           or db.allergeni(r["dosi"], scelte_var) & set(S.p_evita): continue
        d = dosi_di([n]); res = op.combina(costi_di(d)[1], S.p_nmax) if d else ({}, 0.0, True)
        if res:
            pref = .5 * (not S.p_cat or r["categoria"] in S.p_cat) + .5 * (1 - r["tempo"] / S.p_tempo)
            out.append(dict(nome=n, r=r, spesa=res[1], pref=pref, disp=1 - len(d) / len(r["dosi"])))
    if out:
        lo, hi = min(g["spesa"] for g in out), max(g["spesa"] for g in out)
        for g in out:
            g["score"] = pesi[0] * (1 - (g["spesa"] - lo) / ((hi - lo) or 1)) + pesi[1] * g["pref"] + pesi[2] * g["disp"]
    _memo.append(sorted(out, key=lambda g: g["score"], reverse=True)[:5])
    return _memo[0]

def scelte(): return [g["nome"] for g in classifica() if S.get(f"p_sel_{g['nome']}")]

def spesa(dosi, key):
    trovate, costi = costi_di(dosi)
    for i in [i for i in dosi if not costi[i]]:
        st.warning(f"Nessuna offerta online per {nome(i)}: escluso dal totale.")
    res = op.combina({i: c for i, c in costi.items() if c}, S.p_nmax)
    if not res: return
    ass, totale, entro = res
    st.metric("Totale", f"{totale:.2f} €")
    if not entro: st.info(f"Impossibile restare entro {S.p_nmax} supermercati: mostro il più economico per ogni prodotto.")
    for n in sorted(set(ass.values())):
        with st.container(border=True):
            st.markdown(f"### 🏪 {n}")
            d = db.NEGOZI.get(n)
            st.caption(f"{d['indirizzo']} · {d['distanza_m']} m dal Campus" if d else "Distanza dal Campus non disponibile")
            for i, dove in ass.items():
                if dove == n:
                    o = trovate[i][n]
                    st.checkbox(f"{emoji(i)} **{nome(i)}** · {costi[i][n]:.2f} € · {unitario(i,o)}", key=f"s_{key}{n}{i}")

def avanti(testo, p, **kw):
    st.button(testo, type="primary", on_click=vai, args=(p,), use_container_width=True, **kw)

if page == 0:
    st.markdown('<div class="hero">🍅 🥑 🧀<br>🍝 🥗 🍳<br>🌾 🧅 🥚</div>', unsafe_allow_html=True)
    st.markdown("<h2 style='text-align:center'>Cosa si mangia questa settimana?</h2><p style='text-align:center'>Ricette, spesa e cottura in cinque passi, vicino al Campus.</p>", unsafe_allow_html=True)
    avanti("Iniziamo →", 1)
    st.button("✨ Chiedi allo Chef AI", on_click=vai, args=(6,), use_container_width=True)
elif page == 1:
    st.header("Raccontaci di te")
    def valida():
        v = S.p_cap.strip()
        S.err = not re.fullmatch(r"[0-9]{5}", v)
        if S.err: S.p_cap = S.cap
        else: S.cap = v
    with st.container(border=True):
        st.text_input("📍 CAP", key="p_cap", on_change=valida, max_chars=10)
        if S.get("err"): st.error(f"CAP non valido: servono 5 cifre. Resta {S.cap}.")
        st.caption("I prezzi vengono cercati online per la zona di Bari.")
        st.number_input("👥 Porzioni", 1, 12, key="p_porz")
        a, b = st.columns(2); a.toggle("🥕 Solo vegetariane", key="p_veg"); b.toggle("🌱 Solo vegane", key="p_vegana")
        st.multiselect("⚠️ Allergeni da evitare", ["glutine","lattosio","uova","pesce"], key="p_evita")
        st.slider("⏱ Tempo massimo (min)", 15, 60, step=5, key="p_tempo")
        st.multiselect("Categorie preferite", ["Primo","Secondo","Dolce"], key="p_cat")
    with st.expander("🚶 Spostamenti e punteggio"):
        st.slider("Supermercati massimi", 1, 3, key="p_nmax")
        for k, n in (("p_w1","Costo"),("p_w2","Preferenze"),("p_w3","Dispensa")): st.slider(f"Peso {n}", 0.0, 1.0, step=0.05, key=k)
    avanti("Continua →", 2)
elif page == 2:
    st.header("Scegli i tuoi ingredienti")
    st.caption("Quale tipo preferisci? Segna anche quello che hai già a casa.")
    col = st.columns(2)
    for k, (i, v) in enumerate(db.VARIANTI.items()):
        with col[k % 2].container(border=True):
            st.selectbox(f"{emoji(i)} {i.capitalize()}", v, key=f"p_var_{i}")
    st.multiselect("🏠 Già in dispensa", sorted(INFO), key="p_disp")
    st.caption("Controlla sempre le etichette per gli allergeni.")
    avanti("Trova le ricette →", 3)
elif page == 3:
    if not chiave: st.warning("Ricerca prezzi al momento non disponibile.")
    top = classifica()
    st.header("Le migliori per te")
    if not top: st.warning("Nessuna ricetta rispetta i filtri.")
    for g in top:
        with st.container(border=True):
            st.markdown(f"<div style='font-size:34px'>{' '.join(emoji(i) for i in g['r']['dosi'])}</div>", unsafe_allow_html=True)
            st.markdown(f"### {g['nome']}")
            st.caption(f"{g['r']['categoria']} · ⏱ {g['r']['tempo']} min · 👥 {S.p_porz} · 💶 {g['spesa']:.2f} €")
            st.toggle("Aggiungi al menu", key=f"p_sel_{g['nome']}")
    n = len(scelte())
    avanti(f"Crea la lista ({n}) →", 4, disabled=not n)
    st.button("← Modifica ingredienti", on_click=vai, args=(2,), use_container_width=True)
elif page == 4:
    st.header("La tua lista della spesa")
    if not scelte():
        st.info("Non hai ancora scelto ricette."); avanti("Vai alle ricette", 3)
    else:
        d = dosi_di(scelte())
        if d: spesa(d, "cat")
        else: st.success("Hai già tutto in dispensa 🎉")
        avanti("Cuciniamo →", 5)
elif page == 5:
    st.header("Guida alla preparazione")
    if not scelte():
        st.info("Scegli prima una ricetta."); avanti("Vai alle ricette", 3)
    else:
        r = st.selectbox("Cosa cucini ora?", scelte())
        st.write(" · ".join(f"{emoji(i)} {nome(i)}" for i in RICETTE[r]["dosi"]))
        st.caption("Tempi indicativi: segui quelli sulla confezione. Cambiando passo il timer si azzera.")
        st.iframe(html_guida(RICETTE[r]["passi"]), height=330)
elif page == 6:
    st.header("Chef AI ✨")
    gem = segreto("GEMINI_API_KEY")
    q = st.text_input("Cosa ti va oggi?", placeholder="es. pasta veloce con zucchine")
    if st.button("Genera ricetta", type="primary", use_container_width=True):
        if not (sv.GENAI_DISPONIBILE and gem and q.strip()): st.warning("Scrivi cosa ti va. Se l'hai già fatto, lo Chef AI al momento non è disponibile.")
        else:
            try:
                with st.spinner("Lo chef sta pensando…"):
                    S.ricetta_ai = r = sv.genera_ricetta_ai(gem, q, dispensa, S.p_veg, S.p_evita, S.p_tempo, S.p_vegana)
            except Exception as e: st.error(f"Errore servizio esterno: {type(e).__name__}")
    if r := S.get("ricetta_ai"):
        st.subheader(r["nome"]); st.write(r.get("descrizione", ""))
        st.caption("Ricetta generata da AI: controlla allergeni. Quantità stimate (1 confezione ogni 4 porzioni).")
        d = {i: S.p_porz * {"g":80,"ml":100,"pz":1}[INFO.get(i, ("","g"))[1]] for i in r["ingredienti"] if i not in dispensa}
        st.caption("Per queste ricette le quantità sono stimate (80 g, 100 ml o 1 pezzo a porzione).")
        spesa(d, "ai")
        if r.get("passaggi"): st.iframe(html_guida([{"testo":p,"sec":0} for p in r["passaggi"]]), height=330)
else:
    st.header("Confronta un prodotto")
    i = st.selectbox("Prodotto", list(INFO), format_func=lambda i: f"{emoji(i)} {nome(i)}")
    ff = cerca(i)
    if not ff: st.info("Nessuna offerta online trovata.")
    for n, o in sorted(ff.items(), key=lambda x: x[1]["prezzo"] / x[1]["formato"]):
        with st.container(border=True):
            st.markdown(f"**🏪 {n}** · {o['prezzo']:.2f} € · {unitario(i,o)}")
    if st.button("Schede Open Food Facts", use_container_width=True):
        res = sv.schede_open_food_facts(i, segreto("CONTACT_EMAIL", "contatto-non-configurato"))
        if not res: st.info("Nessun risultato o servizio non disponibile.")
        for nm, marca in res or []:
            t, sim = abbina(nm); st.write(f"{nm} ({marca}) → {t or 'nessun abbinamento'} · {sim:.2f}")
