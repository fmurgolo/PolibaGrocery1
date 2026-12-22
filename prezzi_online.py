"""Prezzi delle tipologie, presi da Google Shopping. Nessun prezzo viene inventato."""
import re
import servizi as sv

MISURE = {"g":("g",1),"gr":("g",1),"kg":("g",1000),"ml":("ml",1),"cl":("ml",10),"l":("ml",1000),"lt":("ml",1000)}

def formato(titolo, unita):
    """Contenuto della confezione letto dal titolo, oppure None."""
    t = titolo.lower().replace(",", ".")
    if unita == "pz":
        m = re.search(r"\b(\d+)\s*(?:uova|pz|pezzi)\b|\bx\s?(\d+)\b", t)
        return int(m[1] or m[2]) if m else None
    m = re.search(r"(?:(\d+)\s*x\s*)?(\d+(?:\.\d+)?)\s*(kg|gr|g|ml|cl|lt|l)\b", t)
    if not m or MISURE[m[3]][0] != unita: return None
    return int(m[1] or 1) * float(m[2]) * MISURE[m[3]][1] or None

def pertinente(titolo, ing, var):
    t = titolo.lower().replace("extra vergine", "extravergine")
    if ing != "tonno" and "tonno" in t: return False
    generici = ("comune","classico","bianco","pasta gialla","dorata")
    parole = [] if var in generici else [p for p in re.findall(r"\w+", var.lower()) if p not in ("di","da","a","all","d","in")]
    if ing not in ("pasta","pomodoro","parmigiano"): parole.append(ing)
    return all(re.search(rf"\b{p}\b" if len(p) <= 4 else rf"\b{p[:-1]}", t) for p in parole)

def offerte(ing, var, chiave, unita):
    """{supermercato: offerta più conveniente per unità di misura}."""
    migliori = {}
    for o in sv.query_google_shopping(f"{ing} {var}", chiave):
        q = formato(o["titolo"], unita)
        if not q or not pertinente(o["titolo"], ing, var): continue
        o = {**o, "formato": q}
        neg = next((n for n in ("Famila","Conad","MD") if re.search(rf"\b{n}\b", o["venditore"], re.I)), o["venditore"])
        if neg not in migliori or o["prezzo"]/q < migliori[neg]["prezzo"]/migliori[neg]["formato"]:
            migliori[neg] = o
    return migliori
