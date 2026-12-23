"""22/12/2026 (Clau): ¿un negocio que se frena es mala noticia para el precio? Titulares de Google News 2021-2026 de empresas que la
mesa sigue; se compara cómo los leía la mesa y cómo los lee ahora, y qué hizo el precio contra su índice. Solo agregados."""
import bisect, time, collections
from datetime import datetime, timezone
from urllib.parse import quote_plus
import feedparser, numpy as np
from concurrent.futures import ThreadPoolExecutor
from mesa.agentes import mundo as M
from mesa.datos import gratis

ARG = {"METR": "Metrogas", "YPFD": "YPF", "PAMP": "Pampa Energía", "GGAL": "Banco Galicia", "BMA": "Banco Macro", "BBAR": "BBVA Argentina", "TECO2": "Telecom Argentina", "EDN": "Edenor",
       "CEPU": "Central Puerto", "TGSU2": "Transportadora de Gas del Sur", "TGNO4": "Transportadora de Gas del Norte", "TRAN": "Transener", "ALUA": "Aluar", "TXAR": "Ternium Argentina", "LOMA": "Loma Negra",
       "CRES": "Cresud", "IRSA": "IRSA", "MIRG": "Mirgor", "SUPV": "Supervielle", "CVH": "Cablevisión Holding", "MOLI": "Molinos Río de la Plata", "LEDE": "Ledesma", "COME": "Comercial del Plata", "VALO": "Banco de Valores"}
EN = {k: v[0] for k, v in M.EMPRESAS_CEDEAR.items() if k not in ("DESP", "HMY", "V")}
VE = "(frena OR frenó OR suspende OR suspendió OR cancela OR canceló OR posterga OR rechaza)"
VI = "(halts OR suspends OR blocks OR scraps OR cancels OR delays OR abandons OR terminates)"


def leer(tk, n, ing):
    out = []
    for a in range(2021, 2027):
        for q in ((f'"{n}" {VI} (deal OR acquisition OR merger OR buyback OR investment OR expansion)', f'"{n}" (acquires OR partnership OR buyback OR approval)') if ing else
                  (f'"{n}" {VE} (compra OR venta OR acuerdo OR inversión OR operación)', f'"{n}" ("compra de" OR adquiere OR acuerdo OR inversión)')):
            loc = "&hl=en-US&gl=US&ceid=US:en" if ing else "&hl=es-419&gl=AR&ceid=AR:es-419"
            try:
                time.sleep(0.6)
                r = gratis._S.get("https://news.google.com/rss/search?q=" + quote_plus(f"{q} after:{a}-01-01 before:{a}-12-31") + loc, headers=gratis._UA, timeout=25)
                for e in feedparser.parse(r.content).entries:
                    t = gratis._limpiar(e.get("title", "")).rsplit(" - ", 1)[0]
                    if e.get("published_parsed") and n.lower() in t.lower(): out.append((tk, datetime(*e.published_parsed[:3]).date().isoformat(), t))
            except Exception: pass
    return out


def precio(s):
    try:
        x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1604188800&period2={int(time.time())}&interval=1d", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
        v = [(datetime.fromtimestamp(t, timezone.utc).date().isoformat(), c) for t, c in zip(x["timestamp"], x["indicators"]["quote"][0]["close"]) if c]
        return [a for a, _ in v], [b for _, b in v]
    except Exception: return [], []


def viejo(t):
    n, p = M.NEGATIVO.search(t), M.POSITIVO.search(t)
    return 0 if (n and p) or not (n or p) else (-1 if n else 1)


with ThreadPoolExecutor(4) as ex:
    T = [x for xs in ex.map(lambda z: leer(*z), [(k, v, False) for k, v in ARG.items()] + [(k, v, True) for k, v in EN.items()]) for x in xs]
T = list({(a, c.lower()[:80]): (a, b, c) for a, b, c in sorted(T, key=lambda x: x[1], reverse=True)}.values())
P = {k: precio(k + ".BA") for k in ARG} | {k: precio(k) for k in EN}; IX = {True: precio("SPY"), False: precio("%5EMERV")}


def rel(tk, f, d):
    (fs, cs), (gs, ks) = P[tk], IX[tk in EN]
    i, j = bisect.bisect_left(fs, f), bisect.bisect_left(gs, f)
    if i < 1 or j < 1 or i + d >= len(cs) or j + d >= len(ks): return None
    return (cs[i + d] / cs[i - 1]) / (ks[j + d] / ks[j - 1]) - 1


gr = collections.defaultdict(dict)
cambio = collections.Counter(); ej = []
for tk, f, t in T:
    v, (n, _) = viejo(t), M.signo(t)
    cambio[(v, n)] += 1
    g = "FRENO" if M.FRENO.search(t) else {1: "buena", -1: "mala", 0: "neutra"}[n]
    gr[g][(tk, f)] = 1  # un evento por empresa y día
    if g == "FRENO":
        gr["FRENO que antes era " + {1: "buena", -1: "mala", 0: "neutra"}[v]][(tk, f)] = 1
        ej.append((v, f, t))
print(f"::notice::{len(T)} titulares, {len({x[0] for x in T})} empresas. Cambios (antes, ahora): " + ", ".join(f"{k}: {n}" for k, n in sorted(cambio.items())))
R = np.random.default_rng(7)
for g, ks in sorted(gr.items()):
    o = []
    for d, nom in ((0, "día"), (4, "1 sem"), (20, "1 mes")):
        x = np.array([y for y in (rel(a, b, d) for a, b in ks) if y is not None])
        if len(x) < 10: o.append(f"{nom}: pocos ({len(x)})"); continue
        b = np.percentile([np.mean(R.choice(x, len(x))) for _ in range(800)], [5, 95]) * 100
        o.append(f"{nom} (n={len(x)}): prom {x.mean()*100:+.2f}% [{b[0]:+.2f};{b[1]:+.2f}] med {np.median(x)*100:+.2f}% baja {np.mean(x<0)*100:.0f}%")
    print(f"::notice::{g}: " + " | ".join(o))
for v in (1, 0, -1):
    for x in [e for e in sorted(ej, key=lambda e: hash(e[2])) if e[0] == v][:22]: print("EJ", x)
