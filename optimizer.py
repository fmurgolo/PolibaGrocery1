"""Scelta dei supermercati e classifica ricette."""
import itertools, math

def costo(offerta, quantita):
    return offerta["prezzo"] * max(1, math.ceil(quantita / offerta["formato"] - 1e-9))

def combina(costi, n_max):
    """costi = {ingrediente: {negozio: euro}}. Ritorna (assegnazione, totale, entro_limite)."""
    if not costi or not all(costi.values()): return None
    libero = {i: min(c, key=c.get) for i, c in costi.items()}
    tot = lambda a: sum(costi[i][s] for i, s in a.items())
    if len(set(libero.values())) <= n_max: return libero, tot(libero), True
    negozi = sorted({s for c in costi.values() for s in c})
    valide = []
    for gruppo in itertools.combinations(negozi, n_max):
        if all(any(s in c for s in gruppo) for c in costi.values()):
            a = {i: min((s for s in gruppo if s in c), key=c.get) for i, c in costi.items()}
            valide.append((tot(a), a))
    if valide:
        t, a = min(valide, key=lambda x: x[0]); return a, t, True
    return libero, tot(libero), False
