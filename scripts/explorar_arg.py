"""30/12/2026: qué historia de acciones argentinas hay de verdad en fuentes públicas. Solo mira datos, no prueba nada."""
import collections, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from mesa.datos import gratis
gratis._rango_q = lambda r, v=gratis._rango_q: f"period1=-252460800&period2={int(time.time())}" if r == "max" else v(r)
tk = PP.universo("acciones"); print("universo", len(tk), tk)
with ThreadPoolExecutor(6) as ex: L = dict(zip(tk, ex.map(lambda t: gratis.yahoo_ohlcv(t + ".BA", "max"), tk)))
for t, v in sorted(L.items(), key=lambda x: x[1][0]["fecha"] if x[1] else "9"):
    if not v: print(t, "NADA"); continue
    c = pd.Series([x["c"] for x in v], [x["fecha"] for x in v]); s = np.log(c / c.shift()).abs(); print(t, v[0]["fecha"], len(v), "saltos>50%", [(f, round(float(c[f] / c.shift()[f]), 3)) for f in s[s > .5].index][:6], "vol0%", round(100 * np.mean([x["v"] == 0 for x in v])))
PAR = {"GGAL": "GGAL", "YPFD": "YPF", "BMA": "BMA", "TGSU2": "TGS", "TECO2": "TEO", "BBAR": "BBAR", "PAMP": "PAM", "EDN": "EDN", "CRES": "CRESY", "IRSA": "IRS", "SUPV": "SUPV", "CEPU": "CEPU", "LOMA": "LOMA"}
A = {a: gratis.yahoo_ohlcv(a, "max") for a in [*PAR.values(), "TS", "TX", "MELI", "GLOB", "ARGT"]}
for a, v in A.items(): print("ADR", a, v[0]["fecha"] if v else None, len(v))
m = gratis.series_macro(40); [print("MACRO", k, min(v) if v else None, len(v)) for k, v in m.items() if isinstance(v, dict)]
ccl = pd.Series(m["ccl"]).sort_index(); K = {}
for l, a in PAR.items():
    if L.get(l) and A.get(a):
        x = (pd.Series({q["fecha"]: q["c"] for q in L[l]}) / pd.Series({q["fecha"]: q["c"] for q in A[a]})).dropna(); r = (x / ccl.reindex(x.index)).dropna(); K[l] = x
        y = x / r[r.index >= "2023"].median(); print("PAR", l, x.index[0], "implícito por año", {k: round(float(z), 2) for k, z in y.groupby(y.index.str[:4]).median().items()})
print("CCL por año", {k: round(float(z), 2) for k, z in ccl.groupby(ccl.index.str[:4]).median().items()}); of = pd.Series(m.get("oficial") or {}); print("OFICIAL", {k: round(float(z), 2) for k, z in of.groupby(of.index.str[:4]).median().items()} if len(of) else None)
