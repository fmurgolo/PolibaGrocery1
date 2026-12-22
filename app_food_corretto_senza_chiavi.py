import itertools
import json

import requests
import streamlit as st

try:
    from google import genai
    from google.genai import types
    GENAI_DISPONIBILE = True
except ImportError:
    GENAI_DISPONIBILE = False

# =====================================================================
# 1. CONFIGURAZIONE E DATI LOCALI VERIFICATI (BARI - CAP 70125)
# =====================================================================
# Le chiavi API vanno configurate nei Secrets di Streamlit Cloud.
# Non inserirle mai direttamente nel codice o nel repository GitHub.
try:
    DEFAULT_GEMINI_KEY = st.secrets.get("GEMINI_API_KEY", "")
    DEFAULT_SERPAPI_KEY = st.secrets.get("SERPAPI_API_KEY", "")
except Exception:
    DEFAULT_GEMINI_KEY = ""
    DEFAULT_SERPAPI_KEY = ""

NEGOZI = {
    "Famila": {"indirizzo": "Via Re David", "distanza_m": 350},
    "Conad": {"indirizzo": "Via Amendola", "distanza_m": 600},
    "MD": {"indirizzo": "Via Oberdan", "distanza_m": 1200},
}
VELOCITA_M_MIN = 80  # velocità a piedi: circa 4,8 km/h

# Listino base locale verificato attorno al Campus Poliba
PREZZI = {
    "pasta": {"Famila": 0.85, "Conad": 0.95, "MD": 0.65},
    "olio": {"Famila": 5.40, "Conad": 5.90, "MD": 4.80},
    "pomodoro": {"Famila": 1.10, "Conad": 1.25, "MD": 0.90},
    "latte": {"Famila": 1.30, "Conad": 1.40, "MD": 1.10},
    "uova": {"Famila": 2.10, "Conad": 2.30, "MD": 1.80},
    "pane": {"Famila": 1.50, "Conad": 1.60, "MD": 1.20},
    "farina": {"Famila": 0.90, "Conad": 1.05, "MD": 0.70},
    "zucchero": {"Famila": 1.20, "Conad": 1.30, "MD": 0.95},
    "burro": {"Famila": 2.30, "Conad": 2.50, "MD": 1.90},
    "patate": {"Famila": 1.80, "Conad": 1.99, "MD": 1.49},
    "cipolla": {"Famila": 1.10, "Conad": 1.20, "MD": 0.89},
    "tonno": {"Famila": 2.60, "Conad": 2.90},  # non disponibile da MD
    "riso": {"Famila": 1.70, "Conad": 1.85, "MD": 1.40},
    "parmigiano": {"Famila": 3.90, "Conad": 4.20},  # non disponibile da MD
}

RICETTE = {
    "Pasta al pomodoro": {
        "ingredienti": ["pasta", "pomodoro", "olio"], "tempo": 20,
        "categoria": "Primo", "vegetariana": True, "allergeni": ["glutine"],
    },
    "Pasta al tonno": {
        "ingredienti": ["pasta", "tonno", "pomodoro", "olio"], "tempo": 20,
        "categoria": "Primo", "vegetariana": False, "allergeni": ["glutine", "pesce"],
    },
    "Risotto al parmigiano": {
        "ingredienti": ["riso", "burro", "parmigiano", "cipolla"], "tempo": 30,
        "categoria": "Primo", "vegetariana": True, "allergeni": ["lattosio"],
    },
    "Frittata di patate": {
        "ingredienti": ["uova", "patate", "cipolla", "olio"], "tempo": 30,
        "categoria": "Secondo", "vegetariana": True, "allergeni": ["uova"],
    },
    "Pane e frittata": {
        "ingredienti": ["uova", "pane", "olio"], "tempo": 15,
        "categoria": "Secondo", "vegetariana": True, "allergeni": ["glutine", "uova"],
    },
    "Riso e tonno": {
        "ingredienti": ["riso", "tonno", "olio"], "tempo": 20,
        "categoria": "Secondo", "vegetariana": False, "allergeni": ["pesce"],
    },
    "Pancake": {
        "ingredienti": ["farina", "uova", "latte", "zucchero", "burro"], "tempo": 25,
        "categoria": "Dolce", "vegetariana": True,
        "allergeni": ["glutine", "uova", "lattosio"],
    },
}
ALLERGENI = ["glutine", "lattosio", "uova", "pesce"]
CATEGORIE = ["Primo", "Secondo", "Dolce"]

OFF_CATEGORIE = {
    "pasta": "pastas", "olio": "olive-oils", "pomodoro": "tomato-purees",
    "latte": "milks", "uova": "eggs", "pane": "breads", "farina": "flours",
    "zucchero": "sugars", "burro": "butters", "patate": "potatoes",
    "cipolla": "onions", "tonno": "tunas", "riso": "rices",
    "parmigiano": "parmigiano-reggiano",
}


# =====================================================================
# 2. CHIAMATE API ESTERNE: GOOGLE SHOPPING (SERPAPI) & GEMINI AI
# =====================================================================
@st.cache_data(ttl=3600, show_spinner=False)
def query_google_shopping(prodotto, serpapi_key):
    """Interroga Google Shopping via SerpApi (geolocalizzato su Bari, Italia).
    Restituisce i risultati reali trovati e la mappatura dei prezzi sui 3 negozi."""
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google_shopping",
        "q": f"{prodotto} alimentari supermercato",
        "gl": "it",
        "hl": "it",
        "location": "Bari, Apulia, Italy",
        "num": 10,
        "api_key": serpapi_key,
    }
    res = requests.get(url, params=params, timeout=15)
    res.raise_for_status()
    dati = res.json()

    if "error" in dati:
        raise ValueError(dati["error"])

    risultati_grezzi = dati.get("shopping_results", [])
    offerte_reali = []
    prezzi_diretti = {}

    for item in risultati_grezzi:
        prezzo_val = item.get("extracted_price")
        if not isinstance(prezzo_val, (int, float)) or prezzo_val <= 0:
            continue
        titolo = item.get("title", "").strip()
        venditore = item.get("source", "Rivenditore online").strip()
        # Mostro solo informazioni leggibili: mai URL o parametri tecnici di Google Shopping.
        offerte_reali.append({
            "titolo": titolo,
            "venditore": venditore,
            "prezzo": round(float(prezzo_val), 2),
        })

        v_low = venditore.lower()
        for neg in NEGOZI:
            if neg.lower() in v_low and neg not in prezzi_diretti:
                prezzi_diretti[neg] = round(float(prezzo_val), 2)

    if not offerte_reali:
        return {}, []

    lista_prezzi = sorted(o["prezzo"] for o in offerte_reali)
    fascia_singola = lista_prezzi[:max(3, len(lista_prezzi) // 2 + 1)]
    p_min = fascia_singola[0]
    p_med = fascia_singola[len(fascia_singola) // 2]
    p_alto = fascia_singola[-1]

    mappa_negozi = {
        "Famila": prezzi_diretti.get("Famila", p_med),
        "Conad": prezzi_diretti.get("Conad", p_alto),
        "MD": prezzi_diretti.get("MD", p_min),
    }
    return mappa_negozi, offerte_reali[:5]


def ottieni_prezzi_prodotto(ingrediente, serpapi_key):
    """Recupera i prezzi dal DB locale o, se assenti, da Google Shopping."""
    ing = ingrediente.lower().strip()
    if ing in PREZZI:
        return PREZZI[ing]

    cache_sess = st.session_state.setdefault("prezzi_gshopping", {})
    if ing in cache_sess:
        return cache_sess[ing]

    if not serpapi_key:
        return None

    mappa_negozi, offerte_reali = query_google_shopping(ing, serpapi_key)
    if mappa_negozi:
        cache_sess[ing] = mappa_negozi
        st.session_state.setdefault("dettagli_gshopping", {})[ing] = offerte_reali
        return mappa_negozi
    return None


def genera_ricetta_ai(gemini_key, richiesta_utente, dispensa, solo_veg,
                      allergeni_evitati, tempo_max):
    """Chiama Google Gemini (gemini-3.8-flash) per generare una ricetta da prompt libero."""
    client = genai.Client(api_key=gemini_key)

    prompt = f"""
    Sei uno chef assistente per gli studenti del Politecnico di Bari.
    Richiesta dell'utente: "{richiesta_utente}"

    VINCOLI:
    1. Puoi usare qualsiasi ingrediente alimentare acquistabile al supermercato.
       Scrivi ogni ingrediente in italiano con un nome semplice e ricercabile (es. "pasta", "salmone", "zucchine", "petto di pollo").
       Non includere acqua, sale o pepe nella lista ingredienti.
    2. Tempo massimo di preparazione: {tempo_max} minuti.
    3. Solo vegetariana: {"Sì" if solo_veg else "No"}.
    4. Allergeni da evitare assolutamente: {allergeni_evitati if allergeni_evitati else "nessuno"}.
    5. Ingredienti già presenti in dispensa (cerca di sfruttarli): {list(dispensa)}.

    Rispondi ESCLUSIVAMENTE con un oggetto JSON valido con questa struttura:
    {{
        "nome": "Nome della ricetta",
        "ingredienti": ["ingrediente1", "ingrediente2"],
        "tempo": 20,
        "categoria": "Primo",
        "descrizione": "Breve descrizione del piatto",
        "passaggi": [
            {"testo": "Descrizione del passaggio", "secondi": 300},
            {"testo": "Descrizione del passaggio successivo", "secondi": 180}
        ]
    }}
    """

    risposta = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.6,
        ),
    )
    dati = json.loads(risposta.text)
    dati["ingredienti"] = [i.lower().strip() for i in dati.get("ingredienti", []) if i.strip()]
    return dati


# =====================================================================
# 3. LOGICA DI OTTIMIZZAZIONE (PANIERE, PARETO E SCORING RICETTE)
# =====================================================================
def prezzo(ingrediente, negozio):
    ing = ingrediente.lower().strip()
    if ing in PREZZI:
        return PREZZI[ing].get(negozio)
    return st.session_state.get("prezzi_gshopping", {}).get(ing, {}).get(negozio)


def fonte_prezzo(ingrediente):
    return "Listino locale Bari" if ingrediente.lower().strip() in PREZZI else "Google Shopping API"


def costo_spostamento(negozio, euro_al_minuto):
    minuti = 2 * NEGOZI[negozio]["distanza_m"] / VELOCITA_M_MIN
    return minuti * euro_al_minuto


def ottimizza(ingredienti, negozi_ammessi, n_max, lam, euro_al_minuto):
    if not ingredienti:
        return []
    soluzioni = {}
    for k in range(1, min(n_max, len(negozi_ammessi)) + 1):
        for sottoinsieme in itertools.combinations(negozi_ammessi, k):
            assegnazione = {}
            for ing in ingredienti:
                opzioni = [(prezzo(ing, s), s) for s in sottoinsieme
                           if prezzo(ing, s) is not None]
                if not opzioni:
                    assegnazione = None
                    break
                assegnazione[ing] = min(opzioni)[1]
            if assegnazione is None:
                continue
            usati = tuple(sorted(set(assegnazione.values())))
            if usati in soluzioni:
                continue
            spesa = sum(prezzo(i, s) for i, s in assegnazione.items())
            spostamenti = sum(costo_spostamento(s, euro_al_minuto) for s in usati)
            distanza = sum(2 * NEGOZI[s]["distanza_m"] for s in usati)
            soluzioni[usati] = {
                "negozi": list(usati),
                "assegnazione": assegnazione,
                "spesa": spesa,
                "distanza_m": distanza,
                "minuti": distanza / VELOCITA_M_MIN,
                "obiettivo": lam * spesa + (1 - lam) * spostamenti,
            }
    return list(soluzioni.values())


def pareto(soluzioni):
    fronte = []
    for a in soluzioni:
        dominata = any(
            b["spesa"] <= a["spesa"] and b["distanza_m"] <= a["distanza_m"]
            and (b["spesa"] < a["spesa"] or b["distanza_m"] < a["distanza_m"])
            for b in soluzioni
        )
        if not dominata:
            fronte.append(a)
    return sorted(fronte, key=lambda s: s["spesa"])


def tre_soluzioni(soluzioni):
    etichette = [
        ("💸 Economica", min(soluzioni, key=lambda s: (s["spesa"], s["distanza_m"]))),
        ("⚖️ Bilanciata", min(soluzioni, key=lambda s: s["obiettivo"])),
        ("🚶 Comoda", min(soluzioni, key=lambda s: (s["distanza_m"], s["spesa"]))),
    ]
    accorpate = []
    for nome, sol in etichette:
        for gia in accorpate:
            if gia[1]["negozi"] == sol["negozi"]:
                gia[0].append(nome)
                break
        else:
            accorpate.append(([nome], sol))
    return [(" / ".join(nomi), sol) for nomi, sol in accorpate]


def classifica_ricette(ricette_ammesse, negozi_ammessi, dispensa, n_max, lam,
                       euro_al_minuto, pesi, cat_preferite, tempo_max):
    grezze, non_realizzabili = [], []
    for nome, r in ricette_ammesse.items():
        da_comprare = [i for i in r["ingredienti"] if i not in dispensa]
        sol = ottimizza(da_comprare, negozi_ammessi, n_max, lam, euro_al_minuto)
        if da_comprare and not sol:
            non_realizzabili.append(nome)
            continue
        costo = min(s["obiettivo"] for s in sol) if sol else 0.0
        spesa_bilanciata = min(sol, key=lambda s: s["obiettivo"])["spesa"] if sol else 0.0
        match_cat = 1.0 if (not cat_preferite or r["categoria"] in cat_preferite) else 0.0
        pref = 0.5 * match_cat + 0.5 * (1 - r["tempo"] / tempo_max)
        disp = 1 - len(da_comprare) / len(r["ingredienti"])
        grezze.append({"nome": nome, "r": r, "costo": costo, "spesa": spesa_bilanciata,
                       "pref": pref, "disp": disp, "da_comprare": da_comprare})
    if not grezze:
        return [], non_realizzabili
    c_min = min(g["costo"] for g in grezze)
    c_max = max(g["costo"] for g in grezze)
    w1, w2, w3 = pesi
    for g in grezze:
        c_norm = 0.0 if c_max == c_min else (g["costo"] - c_min) / (c_max - c_min)
        g["score"] = w1 * (1 - c_norm) + w2 * g["pref"] + w3 * g["disp"]
    return sorted(grezze, key=lambda g: g["score"], reverse=True), non_realizzabili


def fmt_distanza(m):
    return f"{m} m" if m < 1000 else f"{m / 1000:.1f} km".replace(".", ",")


@st.cache_data(ttl=3600, show_spinner=False)
def schede_open_food_facts(ingrediente, n=3):
    categoria = OFF_CATEGORIE.get(ingrediente, ingrediente)
    params = {
        "action": "process", "json": 1, "page_size": n,
        "search_terms": categoria, "search_simple": 1,
        "fields": "product_name,brands",
    }
    headers = {"User-Agent": "AppRicettePoliba/1.0 (studenti.poliba@example.com)"}
    try:
        res = requests.get("https://it.openfoodfacts.org/cgi/search.pl",
                           params=params, headers=headers, timeout=10)
        res.raise_for_status()
        prodotti = res.json().get("products", [])
    except (requests.RequestException, ValueError):
        return None
    return [(p.get("product_name", "").strip(), p.get("brands", "").strip())
            for p in prodotti if p.get("product_name", "").strip()][:n]


# =====================================================================
# 4. INTERFACCIA STREAMLIT
# =====================================================================
st.set_page_config(page_title="Poliba Grocery Assistant", page_icon="🛒", layout="wide")

st.markdown("""
    <style>
    .stApp { background-color: #f4f7f6; }
    .hero-header {
        background: linear-gradient(135deg, #002B49 0%, #005691 50%, #C59B27 100%);
        padding: 30px; border-radius: 15px; color: white; text-align: center;
        box-shadow: 0px 4px 15px rgba(0,0,0,0.15); margin-bottom: 25px;
    }
    .hero-header h1 { color: #FFFFFF !important; font-size: 2.8rem !important;
        font-weight: 800; margin-bottom: 5px; }
    .slogan-tag { font-size: 1.2rem; color: #FFDF00; font-weight: 600; margin-bottom: 15px; }
    .badge-location { background-color: rgba(255,255,255,0.2); padding: 6px 16px;
        border-radius: 20px; border: 1px solid #FFDF00; color: #FFFFFF; font-weight: bold; }
    .card-gold { background-color: #FFF9E6; border-left: 8px solid #C59B27; padding: 15px;
        border-radius: 10px; margin-bottom: 15px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); }
    .card-silver { background-color: #F0F4F8; border-left: 8px solid #005691; padding: 15px;
        border-radius: 10px; margin-bottom: 15px; }
    .card-bronze { background-color: #FFF0ED; border-left: 8px solid #D9534F; padding: 15px;
        border-radius: 10px; margin-bottom: 15px; }
    .section-title { color: #002B49; font-weight: 700; border-bottom: 3px solid #C59B27;
        padding-bottom: 5px; margin-top: 20px; margin-bottom: 20px; }
    </style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="hero-header"><h1>🛒 Poliba Grocery Assistant</h1>'
    '<div class="slogan-tag">"La spesa intelligente a portata di Campus: '
    "risparmia tempo e denaro tra una lezione e l'altra!\"</div>"
    '<span class="badge-location">📍 Campus Ernesto Quagliariello • '
    "Via Orabona / Via Re David • CAP 70125</span></div>",
    unsafe_allow_html=True,
)

# ---------------------------- Sidebar ---------------------------------
st.sidebar.markdown("## 🔑 Chiavi API (AI & Prezzi Web)")
gemini_key = st.sidebar.text_input(
    "Google Gemini API Key (Ricette AI):",
    value=DEFAULT_GEMINI_KEY,
    type="password",
    help="Gratuita su aistudio.google.com",
)
serpapi_key = st.sidebar.text_input(
    "SerpApi Key (Google Shopping):",
    value=DEFAULT_SERPAPI_KEY,
    type="password",
    help="Gratuita su serpapi.com (100 ricerche/mese)",
)

st.sidebar.markdown("---")
st.sidebar.markdown("## 📍 Impostazioni Posizione")
cap = st.sidebar.text_input("CAP / Zona Campus:", value="70125 (Bari)")
raggio = st.sidebar.slider("Raggio massimo a piedi (metri):", 200, 2000, 800)
preferenza = st.sidebar.radio(
    "Priorità di confronto:",
    ["🏷️ Prezzo più basso", "⚖️ Bilanciata", "🚶 Più vicino a piedi"],
)
LAMBDA = {"🏷️ Prezzo più basso": 0.8, "⚖️ Bilanciata": 0.5, "🚶 Più vicino a piedi": 0.2}
lam = LAMBDA[preferenza]
n_max = st.sidebar.slider("Numero massimo di negozi da visitare:", 1, 3, 2)
euro_al_minuto = st.sidebar.slider("Valore del tuo tempo (€ al minuto):", 0.00, 0.30, 0.10, 0.01)

st.sidebar.markdown("---")
st.sidebar.markdown("## 🍽️ Preferenze ricette")
solo_vegetariane = st.sidebar.checkbox("Solo vegetariane")
da_evitare = st.sidebar.multiselect("Allergeni / intolleranze da evitare:", ALLERGENI)
tempo_max = st.sidebar.slider("Tempo massimo di preparazione (min):", 15, 60, 40, 5)
cat_preferite = st.sidebar.multiselect("Categorie preferite:", CATEGORIE)
tutti_ingredienti = sorted(set(PREZZI.keys()) | set(st.session_state.get("prezzi_gshopping", {}).keys()))
dispensa = st.sidebar.multiselect("Ingredienti già in dispensa:", tutti_ingredienti)

with st.sidebar.expander("⚙️ Pesi del punteggio ricette"):
    w1 = st.slider("Costo (w1)", 0.0, 1.0, 0.5, 0.05)
    w2 = st.slider("Preferenze (w2)", 0.0, 1.0, 0.2, 0.05)
    w3 = st.slider("Dispensa (w3)", 0.0, 1.0, 0.3, 0.05)
somma_pesi = (w1 + w2 + w3) or 1.0
pesi = (w1 / somma_pesi, w2 / somma_pesi, w3 / somma_pesi)

negozi_ammessi = [n for n, d in NEGOZI.items() if d["distanza_m"] <= raggio]
negozi_esclusi = [n for n in NEGOZI if n not in negozi_ammessi]

# ---------------------------- Info Campus -----------------------------
st.markdown("<h3 class='section-title'>🏫 Il tuo punto di partenza: Campus Poliba</h3>",
            unsafe_allow_html=True)
col_info1, col_info2, col_info3 = st.columns(3)
with col_info1:
    st.metric(label="📍 Sede Principale", value="Politecnico di Bari", delta="Campus Quagliariello")
with col_info2:
    st.metric(label="📮 Codice Postale", value=cap, delta="Bari (BA)")
with col_info3:
    st.metric(label="🏪 Punti Vendita Attivi", value=f"{len(negozi_ammessi)} Negozi",
              delta=f"Entro {fmt_distanza(raggio)}")

esclusi_txt = ", ".join(
    "{} ({})".format(n, fmt_distanza(NEGOZI[n]["distanza_m"])) for n in negozi_esclusi)
ammessi_txt = ", ".join(negozi_ammessi) if negozi_ammessi else "nessuno"
st.caption("📍 {} • Raggio {} m • Negozi considerati: {}".format(cap, raggio, ammessi_txt)
           + (" • Esclusi per distanza: " + esclusi_txt if negozi_esclusi else ""))

if not negozi_ammessi:
    st.error("Nessun punto vendita entro il raggio selezionato. Aumenta il raggio massimo.")
    st.stop()


def card_soluzione(titolo, sol, classe):
    righe = ""
    for neg in sol["negozi"]:
        voci = ", ".join(f"{i} ({prezzo(i, neg):.2f} €)"
                         for i, s in sol["assegnazione"].items() if s == neg)
        righe += (f"<p><b>🏪 {neg}</b> – {NEGOZI[neg]['indirizzo']}, "
                  f"{fmt_distanza(NEGOZI[neg]['distanza_m'])} dal Campus<br>{voci}</p>")
    return (f'<div class="{classe}"><h3>{titolo}</h3>{righe}'
            f'<p><b>💰 Spesa totale:</b> {sol["spesa"]:.2f} €<br>'
            f'<b>🚶 Percorso a piedi (andata e ritorno):</b> {fmt_distanza(sol["distanza_m"])} '
            f'≈ {sol["minuti"]:.0f} min<br>'
            f'<b>🏬 Negozi visitati:</b> {len(sol["negozi"])}</p></div>')


def mostra_ottimizzazione_spesa(da_comprare):
    if not da_comprare:
        st.success("Hai già tutto in dispensa: non serve fare la spesa! 🎉")
        return

    soluzioni = ottimizza(da_comprare, negozi_ammessi, n_max, lam, euro_al_minuto)
    if not soluzioni:
        st.warning("Alcuni ingredienti non risultano disponibili nei negozi entro il raggio scelto (o manca la SerpApi Key per cercarli su Google Shopping).")
        return

    st.markdown("<h3 class='section-title'>🏪 Dove comprare gli ingredienti</h3>",
                unsafe_allow_html=True)

    proposte = tre_soluzioni(soluzioni)
    classi = ["card-gold", "card-silver", "card-bronze"]
    colonne = st.columns(len(proposte))
    for col, (titolo, sol), classe in zip(colonne, proposte, classi):
        with col:
            st.markdown(card_soluzione(titolo, sol, classe), unsafe_allow_html=True)

    singoli = [s for s in soluzioni if len(s["negozi"]) == 1]
    economica = min(soluzioni, key=lambda s: s["spesa"])
    if singoli and len(economica["negozi"]) > 1:
        miglior_singolo = min(singoli, key=lambda s: s["spesa"])
        risparmio = miglior_singolo["spesa"] - economica["spesa"]
        extra = economica["distanza_m"] - miglior_singolo["distanza_m"]
        st.info(f"Con più negozi risparmi {risparmio:.2f} € rispetto alla migliore "
                f"soluzione a negozio singolo ({miglior_singolo['negozi'][0]}), "
                f"ma cammini {fmt_distanza(extra)} in più.")

    with st.expander("📈 Tutte le soluzioni Pareto-ottimali (spesa vs distanza)"):
        st.dataframe(
            [{"Negozi": " + ".join(s["negozi"]),
              "Spesa (€)": round(s["spesa"], 2),
              "Distanza A/R (m)": s["distanza_m"],
              "Minuti a piedi": round(s["minuti"])}
             for s in pareto(soluzioni)],
            use_container_width=True, hide_index=True)


tab_ai, tab_ricette, tab_singolo = st.tabs([
    "✨ Chef AI + Google Shopping",
    "🍝 Ricette dal Catalogo",
    "🔍 Confronto singolo prodotto",
])

# ======================= TAB 1: CHEF AI + GOOGLE SHOPPING ============
with tab_ai:
    st.markdown("<h3 class='section-title'>✨ Chiedi all'AI una ricetta (con prezzi reali da Google Shopping)</h3>",
                unsafe_allow_html=True)
    st.write("Scrivi qualsiasi piatto o richiesta: **Gemini** creerà la ricetta e **Google Shopping API** "
             "cercherà i prezzi reali di mercato per gli ingredienti non presenti nel listino locale.")

    richiesta_ai = st.text_input(
        "Cosa vorresti cucinare oggi?",
        placeholder="Es. Pasta con salmone e zucchine veloce, oppure petto di pollo con patate",
    )

    if st.button("🚀 Genera Ricetta AI e Cerca Prezzi Reali", type="primary"):
        if not GENAI_DISPONIBILE:
            st.error("Libreria mancante. Esegui nel terminale: `python3 -m pip install google-genai`")
        elif not gemini_key.strip():
            st.warning("Inserisci la tua **Google Gemini API Key** nella barra laterale a sinistra.")
        elif not richiesta_ai.strip():
            st.warning("Scrivi prima una richiesta nella casella di testo.")
        else:
            with st.spinner("1/2 • Gemini AI sta creando la ricetta..."):
                try:
                    ricetta_generata = genera_ricetta_ai(
                        gemini_key.strip(),
                        richiesta_ai.strip(),
                        set(dispensa),
                        solo_vegetariane,
                        da_evitare,
                        tempo_max,
                    )
                    st.session_state["ricetta_ai"] = ricetta_generata
                except Exception as e:
                    st.error(f"Errore chiamata Gemini AI: {e}")
                    st.stop()

            nuovi_ing = [i for i in ricetta_generata.get("ingredienti", []) if i not in PREZZI]
            if nuovi_ing:
                if not serpapi_key.strip():
                    st.warning(f"Ingredienti fuori listino ({', '.join(nuovi_ing)}): inserisci la **SerpApi Key** nella barra laterale per cercarne i prezzi reali su Google Shopping.")
                else:
                    with st.spinner(f"2/2 • Ricerca prezzi reali su Google Shopping per: {', '.join(nuovi_ing)}..."):
                        for ing in nuovi_ing:
                            try:
                                ottieni_prezzi_prodotto(ing, serpapi_key.strip())
                            except Exception as e:
                                st.error(f"Errore Google Shopping per '{ing}': {e}")

    if "ricetta_ai" in st.session_state:
        r_ai = st.session_state["ricetta_ai"]
        st.success(f"🍽️ **Ricetta proposta:** {r_ai['nome']} ({r_ai.get('categoria', 'Piatto')} • {r_ai.get('tempo', 20)} min)")
        if r_ai.get("descrizione"):
            st.write(r_ai["descrizione"])

        ing_ai = r_ai.get("ingredienti", [])
        if ing_ai:
            da_comprare_ai = [i for i in ing_ai if i not in dispensa]
            in_dispensa_ai = [i for i in ing_ai if i in dispensa]
            etichette = [f"{i} ({fonte_prezzo(i)})" for i in ing_ai]

            st.markdown(
                f"**Ingredienti necessari:** {', '.join(etichette)}  \n"
                f"**Da comprare:** {', '.join(da_comprare_ai) if da_comprare_ai else 'nessuno'}"
                + (f"  \n**Già in dispensa:** {', '.join(in_dispensa_ai)}" if in_dispensa_ai else "")
            )

            mostra_ottimizzazione_spesa(da_comprare_ai)

            dettagli_gs = st.session_state.get("dettagli_gshopping", {})
            nuovi_trovati = [i for i in ing_ai if i in dettagli_gs]
            if nuovi_trovati:
                with st.expander("🛒 Offerte reali estratte da Google Shopping (Bari, IT)"):
                    for ing in nuovi_trovati:
                        st.markdown(f"**{ing.capitalize()}:**")
                        for off in dettagli_gs[ing]:
                            st.write(f"• {off['titolo']} — **{off['prezzo']:.2f} €** (*{off['venditore']}*)")

            if r_ai.get("passaggi"):
                with st.expander("👨‍🍳 Procedimento passo-passo suggerito dall'AI", expanded=True):
                    for indice, passo in enumerate(r_ai["passaggi"], start=1):
                        if isinstance(passo, str):
                            testo_passo = re.sub(r"^\\s*\\d+[.)-]\\s*", "", passo)
                            secondi = 0
                        else:
                            testo_passo = passo.get("testo", passo.get("descrizione", f"Passaggio {indice}"))
                            secondi = passo.get("secondi", passo.get("sec", passo.get("durata_secondi", 0)))
                        with st.container(border=True):
                            st.markdown(f"**Passaggio {indice}**")
                            st.write(testo_passo)
                            timer_passaggio(secondi, f"{indice}_{r_ai.get('nome', 'ricetta')}")

# ======================= TAB 2: RICETTE PREDEFINITE ===================
with tab_ricette:
    st.markdown("<h3 class='section-title'>🍝 Ricette dal catalogo locale</h3>",
                unsafe_allow_html=True)

    ammesse = {
        nome: r for nome, r in RICETTE.items()
        if (not solo_vegetariane or r["vegetariana"])
        and not set(r["allergeni"]) & set(da_evitare)
        and r["tempo"] <= tempo_max
    }
    if not ammesse:
        st.warning("Nessuna ricetta rispetta i vincoli scelti. Allenta i filtri nella barra laterale.")
    else:
        classifica, non_realizzabili = classifica_ricette(
            ammesse, negozi_ammessi, set(dispensa), n_max, lam,
            euro_al_minuto, pesi, cat_preferite, tempo_max)

        if non_realizzabili:
            st.caption("Non realizzabili con i negozi nel raggio scelto: " + ", ".join(non_realizzabili))
        if not classifica:
            st.warning("Nessuna ricetta è realizzabile con i negozi entro il raggio scelto.")
        else:
            st.dataframe(
                [{"Pos.": i + 1, "Ricetta": g["nome"], "Categoria": g["r"]["categoria"],
                  "Tempo (min)": g["r"]["tempo"],
                  "Ingredienti da comprare": len(g["da_comprare"]),
                  "Spesa stimata (€)": round(g["spesa"], 2),
                  "Punteggio": round(g["score"] * 100, 1)}
                 for i, g in enumerate(classifica)],
                use_container_width=True, hide_index=True)

            scelta = st.selectbox("Scegli la ricetta per cui ottimizzare la spesa:",
                                  [g["nome"] for g in classifica])
            g = next(x for x in classifica if x["nome"] == scelta)
            da_comprare = g["da_comprare"]

            in_dispensa = [i for i in g["r"]["ingredienti"] if i in dispensa]
            st.markdown(f"**Ingredienti da comprare:** {', '.join(da_comprare) if da_comprare else 'nessuno'}"
                        + (f"  \n**Già in dispensa:** {', '.join(in_dispensa)}" if in_dispensa else ""))

            mostra_ottimizzazione_spesa(da_comprare)

# ================== TAB 3: CONFRONTO SINGOLO PRODOTTO =================
with tab_singolo:
    st.markdown("<h3 class='section-title'>🔍 Confronta qualsiasi prodotto su Google Shopping</h3>",
                unsafe_allow_html=True)

    modalita = st.radio(
        "Origine prodotto:",
        ["🌐 Cerca un prodotto qualsiasi via Google Shopping API", "📋 Scegli dal listino locale Bari"],
        horizontal=True,
    )

    if modalita == "📋 Scegli dal listino locale Bari":
        ingrediente = st.selectbox("Prodotto:", tutti_ingredienti,
                                   index=tutti_ingredienti.index("pasta") if "pasta" in tutti_ingredienti else 0)
    else:
        col_p1, col_p2 = st.columns([3, 1])
        with col_p1:
            nuovo_prod = st.text_input("Nome prodotto da cercare sul mercato:", placeholder="Es. petto di pollo, salmone, mozzarella...")
        with col_p2:
            st.write("")
            st.write("")
            if st.button("🔎 Cerca su Google Shopping", use_container_width=True):
                if not serpapi_key.strip():
                    st.warning("Inserisci la **SerpApi Key** nella barra laterale a sinistra.")
                elif nuovo_prod.strip():
                    with st.spinner(f"Interrogazione Google Shopping per '{nuovo_prod}'..."):
                        try:
                            res_gs = ottieni_prezzi_prodotto(nuovo_prod.strip(), serpapi_key.strip())
                            if res_gs:
                                st.session_state["ultimo_prod_gs"] = nuovo_prod.lower().strip()
                            else:
                                st.warning("Nessun prezzo trovato su Google Shopping per questo prodotto.")
                        except Exception as e:
                            st.error(f"Errore API Google Shopping: {e}")
        ingrediente = st.session_state.get("ultimo_prod_gs", "pasta")

    disponibili = [n for n in negozi_ammessi if prezzo(ingrediente, n) is not None]
    if not disponibili:
        st