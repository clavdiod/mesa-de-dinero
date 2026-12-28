"""28/12: qué historia pública hay de bonos y acciones (data912), para saber si alcanza para entrenar. Solo lectura."""
import sys; sys.path.insert(0, ".")
from concurrent.futures import ThreadPoolExecutor
from mesa.datos import gratis as g
P = {x["simbolo"]: x for x in g.data912("bonos") + g.data912("letras")}
print("panel", len(P), sorted(P))
raiz = sorted(t for t in P)
with ThreadPoolExecutor(6) as ex: H = dict(zip(raiz, ex.map(lambda t: g.data912_historial("bonds", t), raiz)))
for t, v in sorted(H.items(), key=lambda x: -len(x[1])):
    if len(v) < 60: continue
    s = sorted(((b["cierre"] / a["cierre"] - 1) * 100, b["fecha"]) for a, b in zip(v, v[1:]))
    print(t, len(v), v[0]["fecha"], v[-1]["fecha"], "vol>0", round(sum(1 for x in v[-250:] if x["volumen"]) / len(v[-250:]), 2), "bajas", [(round(a, 1), f) for a, f in s[:6]], "subas", [(round(a, 1), f) for a, f in s[-2:]])
print("sin historia", [t for t, v in H.items() if len(v) < 60])
A = ["GGAL", "YPFD", "PAMP", "TXAR", "ALUA", "METR", "CADO", "BOLT", "LEDE"]
for t in A: v = g.data912_historial("stocks", t); y = g.yahoo_ohlcv(t + ".BA", "max"); print(t, len(v), v[0]["fecha"] if v else "", "yahoo", len(y), y[0]["fecha"] if y else "")
# 1798452387
