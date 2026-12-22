# PolibaGroceryASSISTANT
## Metterla online (gratis, Streamlit Community Cloud)
1. Crea un repository su github.com e carica il contenuto di questa cartella (compresa `.streamlit`).
2. Vai su share.streamlit.io, accedi con GitHub, crea una nuova app, scegli il repository e `app.py`.
3. In Advanced settings > Secrets incolla (con i tuoi valori):

       GEMINI_API_KEY = "..."
       SERPAPI_KEY = "..."
       CONTACT_EMAIL = "tua.email@studenti.poliba.it"

4. Deploy: ottieni un link da aprire anche dal telefono.

## In locale
    pip install -r requirements.txt
    streamlit run app.py

## Accuratezza matching (RNF-5)
    python ai_matcher.py test_matching.csv
