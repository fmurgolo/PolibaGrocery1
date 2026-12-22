"""Database SQLite locale: listino, formati e ricette."""
import json, sqlite3
from pathlib import Path

DB = Path(__file__).with_name("spesa.db")
NEGOZI = {"Famila": {"indirizzo": "Via Re David", "distanza_m": 350},
          "Conad": {"indirizzo": "Via Amendola", "distanza_m": 600},
          "MD": {"indirizzo": "Via Oberdan", "distanza_m": 1200}}
INFO = {  # ingrediente: (emoji, unità). Nessun prezzo salvato: si cercano online.
 "pasta":("🍝","g"),"olio":("🫒","ml"),"pomodoro":("🍅","g"),"latte":("🥛","ml"),"uova":("🥚","pz"),
 "pane":("🍞","g"),"farina":("🌾","g"),"zucchero":("🍬","g"),"burro":("🧈","g"),"patate":("🥔","g"),
 "cipolla":("🧅","g"),"tonno":("🐟","g"),"riso":("🍚","g"),"parmigiano":("🧀","g")}

def _r(cat, tempo, veg, vegana, allergeni, dosi, passi):
    return dict(categoria=cat, tempo=tempo, vegetariana=veg, vegana=vegana, allergeni=allergeni,
                dosi=dosi, passi=[{"testo": t, "sec": s} for t, s in passi])

# dosi per 1 porzione
RICETTE = {
 "Pasta al pomodoro": _r("Primo",20,True,True,["glutine"],{"pasta":90,"pomodoro":120,"olio":10},[
   ("Porta a ebollizione l'acqua salata.",480),("Scalda olio e pomodoro in padella.",480),("Cuoci la pasta.",600),("Scola e manteca nel sugo.",60)]),
 "Pasta al tonno": _r("Primo",20,False,False,["glutine","pesce"],{"pasta":90,"tonno":60,"pomodoro":100,"olio":8},[
   ("Porta a ebollizione l'acqua salata.",480),("Cuoci pomodoro e olio, poi unisci il tonno.",420),("Cuoci la pasta.",600),("Scola e condisci.",0)]),
 "Risotto al parmigiano": _r("Primo",30,True,False,["lattosio"],{"riso":80,"burro":15,"parmigiano":25,"cipolla":40},[
   ("Trita la cipolla e falla appassire in metà burro.",300),("Tosta il riso.",120),("Cuoci aggiungendo acqua calda salata poco alla volta.",1020),("Manteca con burro e parmigiano e lascia riposare.",120)]),
 "Frittata di patate": _r("Secondo",30,True,False,["uova"],{"uova":2,"patate":150,"cipolla":40,"olio":10},[
   ("Taglia sottili patate e cipolla.",0),("Cuocile in padella coperta.",900),("Unisci le uova sbattute e cuoci il primo lato.",360),("Gira e completa la cottura.",240)]),
 "Pane e frittata": _r("Secondo",15,True,False,["glutine","uova"],{"uova":2,"pane":100,"olio":8},[
   ("Sbatti le uova con un pizzico di sale.",0),("Cuoci il primo lato.",240),("Gira e cuoci ancora.",120),("Farcisci il pane.",0)]),
 "Riso e tonno": _r("Secondo",20,False,False,["pesce"],{"riso":80,"tonno":80,"olio":8},[
   ("Porta a ebollizione l'acqua salata.",480),("Cuoci il riso.",720),("Scola e condisci con tonno e olio.",0)]),
 "Riso, patate e cipolla": _r("Primo",30,True,True,[],{"riso":80,"patate":120,"cipolla":40,"olio":10},[
   ("Fai appassire la cipolla nell'olio.",300),("Aggiungi le patate a cubetti e acqua salata.",420),("Unisci il riso e cuoci.",900)]),
 "Pancake": _r("Dolce",25,True,False,["glutine","uova","lattosio"],{"farina":50,"uova":.5,"latte":80,"zucchero":10,"burro":8},[
   ("Mescola tutti gli ingredienti con il burro fuso.",0),("Fai riposare la pastella.",600),("Cuoci il primo lato di ogni pancake.",90),("Gira e cuoci.",60)])}

def carica():
    """Ricette dal database SQLite locale."""
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS ricette(nome TEXT PRIMARY KEY, dati TEXT)")
        c.executemany("INSERT OR REPLACE INTO ricette VALUES(?,?)",[(n,json.dumps(r)) for n,r in RICETTE.items()])
        return {n:json.loads(d) for n,d in c.execute("SELECT * FROM ricette")}

# tipologie disponibili; la prima è quella del listino locale
VARIANTI = {
 "pasta":["spaghetti","penne rigate","fusilli","rigatoni","integrale","fresca all'uovo","senza glutine"],
 "farina":["00","0","integrale","semola","manitoba","di riso"],
 "riso":["arborio","carnaroli","parboiled","basmati","integrale"],
 "latte":["intero","parzialmente scremato","senza lattosio","di riso"],
 "pane":["comune","integrale","in cassetta","senza glutine"],
 "olio":["extravergine","di oliva","di semi di girasole"],
 "pomodoro":["passata","pelati","polpa","pomodorini"],
 "uova":["da allevamento a terra","biologiche"],
 "zucchero":["bianco","di canna"],
 "burro":["classico","senza lattosio","vegetale"],
 "patate":["pasta gialla","novelle","rosse"],
 "cipolla":["dorata","rossa di Tropea","bianca"],
 "tonno":["all'olio di oliva","al naturale"],
 "parmigiano":["Parmigiano Reggiano","Grana Padano"]}
ALLERGENE = {"pasta":"glutine","pane":"glutine","farina":"glutine","latte":"lattosio","burro":"lattosio",
             "parmigiano":"lattosio","uova":"uova","tonno":"pesce"}
SICURE = {("pasta","senza glutine"),("pane","senza glutine"),("farina","di riso"),
          ("latte","senza lattosio"),("latte","di riso"),("burro","senza lattosio"),("burro","vegetale")}

def allergeni(dosi, scelte):
    return {ALLERGENE[i] for i in dosi if i in ALLERGENE and (i, scelte.get(i)) not in SICURE}
