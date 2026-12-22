"""API esterne: Google Shopping, Gemini, Open Food Facts."""
import json
import requests
import streamlit as st
from database import NEGOZI
try:
    from google import genai
    from google.genai import types
    GENAI_DISPONIBILE = True
except ImportError:
    GENAI_DISPONIBILE = False

OFF_CATEGORIE = {
    "pasta": "pastas", "olio": "olive-oils", "pomodoro": "tomato-purees",
    "latte": "milks", "uova": "eggs", "pane": "breads", "farina": "flours",
    "zucchero": "sugars", "burro": "butters", "patate": "potatoes",
    "cipolla": "onions", "tonno": "tunas", "riso": "rices",
    "parmigiano": "parmigiano-reggiano",
}


@st.cache_data(ttl=86400, show_spinner=False)
def query_google_shopping(prodotto, serpapi_key):
    """Offerte di Google Shopping, ognuna con il proprio venditore."""
    res = requests.get("https://serpapi.com/search.json", timeout=15, params={
        "engine": "google_shopping", "q": f"{prodotto} supermercato", "gl": "it", "hl": "it",
        "location": "Bari, Apulia, Italy", "api_key": serpapi_key})
    res.raise_for_status()
    return [{"titolo": x.get("title", ""), "venditore": x["source"].strip(), "prezzo": float(x["extracted_price"]),
             "link": x.get("product_link") or x.get("link", "")}
            for x in res.json().get("shopping_results", []) if x.get("extracted_price") and x.get("source")]


def genera_ricetta_ai(gemini_key, richiesta_utente, dispensa, solo_veg,
                      allergeni_evitati, tempo_max, vegana=False):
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
    Solo vegana: {"Sì" if vegana else "No"}.
    4. Allergeni da evitare assolutamente: {allergeni_evitati if allergeni_evitati else "nessuno"}.
    5. Ingredienti già presenti in dispensa (cerca di sfruttarli): {list(dispensa)}.

    Rispondi ESCLUSIVAMENTE con un oggetto JSON valido con questa struttura:
    {{
        "nome": "Nome della ricetta",
        "ingredienti": ["ingrediente1", "ingrediente2"],
        "tempo": 20,
        "categoria": "Primo",
        "descrizione": "Breve descrizione del piatto",
        "passaggi": ["1. Primo passaggio...", "2. Secondo passaggio..."]
    }}
    """

    risposta = client.models.generate_content(
        modelli = ["gemini-3.5-flash-lite", "gemini-3.5-flash"],
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.6,
        ),
    )
    dati = json.loads(risposta.text)
    dati["ingredienti"] = [i.lower().strip() for i in dati.get("ingredienti", []) if i.strip()]
    return dati


@st.cache_data(ttl=3600, show_spinner=False)
def schede_open_food_facts(ingrediente, contatto, n=3):
    categoria = OFF_CATEGORIE.get(ingrediente, ingrediente)
    params = {
        "action": "process", "json": 1, "page_size": n,
        "search_terms": categoria, "search_simple": 1,
        "fields": "product_name,brands",
    }
    headers = {"User-Agent": f"AppRicettePoliba/1.0 ({contatto})"}
    try:
        res = requests.get("https://it.openfoodfacts.org/cgi/search.pl",
                           params=params, headers=headers, timeout=10)
        res.raise_for_status()
        prodotti = res.json().get("products", [])
    except (requests.RequestException, ValueError):
        return None
    return [(p.get("product_name", "").strip(), p.get("brands", "").strip())
            for p in prodotti if p.get("product_name", "").strip()][:n]
