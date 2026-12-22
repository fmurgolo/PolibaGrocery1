"""Entity Resolution ingrediente <-> nome prodotto con TF-IDF (n-grammi di caratteri).
Uso: python ai_matcher.py test_matching.csv   (misura l'accuratezza, RNF-5)"""
import csv, sys
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SINONIMI = {"pasta":"spaghetti penne fusilli rigatoni semola","olio":"olio extravergine di oliva",
 "pomodoro":"passata pelati polpa pomodori","latte":"latte intero scremato","uova":"uova fresche",
 "pane":"pane pagnotta pancarré filone","farina":"farina di grano tenero 00","zucchero":"zucchero semolato canna",
 "burro":"burro","patate":"patate","cipolla":"cipolle dorate rosse","tonno":"tonno all'olio di oliva al naturale",
 "riso":"riso carnaroli arborio parboiled","parmigiano":"parmigiano reggiano dop grattugiato"}
NOMI = list(SINONIMI)
ESCLUSE = {"detersivo","detergente","shampoo","sapone","biscotti","crema"}  # non sono l'ingrediente
_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
_M = _vec.fit_transform(f"{n} {n} {SINONIMI[n]}" for n in NOMI)

def abbina(prodotto, soglia=0.08):
    """Ritorna (ingrediente | None, similarità)."""
    if ESCLUSE & set(prodotto.lower().split()):
        return None, 0.0
    s = cosine_similarity(_vec.transform([prodotto.lower()]), _M)[0]
    i = s.argmax()
    return (NOMI[i] if s[i] >= soglia else None), float(s[i])

def valuta(percorso):
    with open(percorso, encoding="utf-8") as f:
        righe = list(csv.DictReader(f))
    errori = [(r["prodotto"], r["atteso"], abbina(r["prodotto"])[0]) for r in righe
              if (abbina(r["prodotto"])[0] or "nessuno") != r["atteso"]]
    return 1 - len(errori) / len(righe), len(righe), errori

if __name__ == "__main__":
    acc, n, err = valuta(sys.argv[1] if len(sys.argv) > 1 else "test_matching.csv")
    print(f"Accuratezza: {acc:.1%} su {n} esempi"); print(*err, sep="\n")
