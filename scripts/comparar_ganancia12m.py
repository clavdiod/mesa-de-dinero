"""23/12/2026: qué cambia al sumar bien la ganancia de 12 meses (solo lectura: no guarda nada, no usa IOL).
1) hoy, empresa por empresa; 2) la regla del pánico en empresas que pierden plata, con la cuenta vieja y la nueva."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import numpy as np
from mesa.agentes import fundamentos as FU, ganancia12m as G, panico_historia as PH
from mesa.agentes.trampa import GANANCIA, _serie
from mesa.datos import gratis
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.cierre import _universo_cedears
a = almacen_por_defecto()
P = lambda s: print("::notice::" + s)
pan = (a.get("ui/panel") or {}).get("titulos") or {}
pan_ = [t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C"))]
cik = FU._ciks()
UNI = [t for t in sorted(set(pan_) | set(_universo_cedears(a)) | {"AMD", "COST", "NVDA", "MU", "TGT", "AVGO", "PLTR"}) if t not in FU.NO_EMPRESA and t in cik]


def baja(t):
    for _ in range(2):
        try:
            time.sleep(.35)
            return t, gratis._S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[t]}.json", headers=FU.H, timeout=60).json()
        except Exception: pass
    return t, None


def fila(tj):
    t, j = tj
    if not j: return None
    g = j.get("facts", {}).get("us-gaap", {})
    q = FU._periodos(G._u(g, G.EPS[0], "USD/shares") or G._u(g, G.EPS[1], "USD/shares"), 80, 100)
    s = PH.hechos_sec(j)
    r = {"t": t, "s": s, "n": G.calcular(g), "v": None}
    if len(q) >= 8:
        v = [x for _, x in q]; x, y = sum(v[-4:]), sum(v[-8:-4])
        r["v"] = {"eps": x, "crec": x / y - 1 if y > 0 and x > 0 else None}
    if r["n"]:
        n, gan = G._acciones(g, r["n"]["al"], "9999"), _serie(g, GANANCIA, "9999").get(r["n"]["al"])
        r["ctrl"] = gan / n if n and gan is not None else None
    return r


with ThreadPoolExecutor(3) as ex: R = [r for r in ex.map(lambda t: fila(baja(t)), UNI) if r]
con = [r for r in R if r["v"]]
am = [r for r in con if r["n"]]
P(f"{len(UNI)} empresas, {len(con)} con cuenta vieja, {len(am)} con las dos; pierden el dato: {[r['t'] for r in con if not r['n']]}")
ok = [r for r in am if r.get("ctrl")]
dd = lambda k: sorted(abs(k(r) / r["ctrl"] - 1) for r in ok)
for nom, k in (("vieja", lambda r: r["v"]["eps"]), ("nueva", lambda r: r["n"]["eps"])):
    d = dd(k); P(f"CONTROL cuenta {nom} contra ganancia total / acciones ({len(d)}): dentro de 5%: {np.mean(np.array(d)<.05)*100:.0f}%, más de 10% de error: {sum(x>.1 for x in d)}, más de 25%: {sum(x>.25 for x in d)}")
P("nueva aún lejos del control: " + "; ".join(f"{r['t']} {r['n']['eps']} vs {r['ctrl']:.2f}" for r in ok if abs(r["n"]["eps"] / r["ctrl"] - 1) > .1))
P("desdoblamientos detectados: " + "; ".join(f"{r['t']} {r['v']['eps']:.2f}->{r['n']['eps']}" for r in am if r["n"]["desdobla"]))
P("datos viejos (cierre de más de 200 días): " + "; ".join(f"{r['t']} {r['n']['al']}" for r in am if (date.today() - date.fromisoformat(r["n"]["al"])).days > 200))
P("cambia gana/pierde: " + ("; ".join(f"{r['t']} {r['v']['eps']:.2f}->{r['n']['eps']}" for r in am if (r["v"]["eps"] < 0) != (r["n"]["eps"] < 0)) or "ninguna"))
for t in ("SNDK", "HAL", "FCX", "VRSN", "NEE", "C", "BKR", "XOM", "BA"):
    r = next((x for x in R if x["t"] == t), None)
    try:
        y = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=2y&interval=1mo&events=split", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
        sp = [(date.fromtimestamp(v["date"]).isoformat(), v["splitRatio"]) for v in ((y.get("events") or {}).get("splits") or {}).values()]
        P(f"VER {t}: precio {y['meta'].get('regularMarketPrice')}, splits {sp}, nueva {r and r['n']}, vieja {r and r['v']}, control {r and r.get('ctrl')}")
    except Exception as ex: P(f"VER {t}: {type(ex).__name__}")
pr = gratis.yahoo_varios([r["t"] for r in am])


def peg(p, e): return p / e["eps"] / (e["crec"] * 100) if e["eps"] > 0 and (e["crec"] or 0) > 0 else None
et = lambda x: "sin" if x is None else "barata" if x < 1 else "cara" if x >= 2 else "normal"
C, L = 0, []
for r in am:
    p = (pr.get(r["t"]) or {}).get("precio")
    if not p: continue
    v, n = r["v"], r["n"]; e0, e1 = et(peg(p, v)), et(peg(p, n)); C += e0 != e1
    if e0 != e1 or abs(n["eps"] / v["eps"] - 1) > .1 or r["t"] in ("NVDA", "COST", "PLTR"):
        pe = lambda e: f"{p/e['eps']:.1f}" if e["eps"] > 0 else "pérdida"
        L.append(f"{r['t']} eps {v['eps']:.2f}->{n['eps']:.2f} P/E {pe(v)}->{pe(n)} PEG {e0}->{e1}")
P(f"cambia la etiqueta PEG en {C}; muestro {len(L)}")
for i in range(0, len(L), 12): P(" | ".join(L[i:i + 12]))

# 2) la regla del pánico
def viejo(s, f):
    q = {}
    for fi, en, v in s["eps"]:
        if fi <= f and en not in q: q[en] = v
    u = [q[e] for e in sorted(q)][-4:]
    return None if len(u) < 4 else sum(u) < 0


S = {r["t"]: r["s"] for r in R}
with ThreadPoolExecutor(8) as ex: V = dict(zip(S, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), S)))
casos = []
for t, f in V.items():
    if len(f) < 300: continue
    c, v = [x["c"] for x in f], [x.get("v") or 0 for x in f]; ult = -999
    for i in range(60, len(c) - 61):
        if i - ult < 20 or not PH.es_panico(c, v, i): continue
        ult = i; fe = f[i]["fecha"]
        st = next((k for k in range(i + 1, i + 61) if f[k]["l"] <= c[i] * .75), None); ob = next((k for k in range(i + 1, i + 61) if f[k]["h"] >= c[i] * 1.2), None)
        casos.append((t, c[i + 60] / c[i] - 1.012, st is not None and (ob is None or st <= ob), viejo(S[t], fe), PH.estado_empresa(S[t], fe)["pierde"]))
P(f"PANICO {len(casos)} casos; cambian de grupo {sum(x[3] is not None and x[4] is not None and x[3] != x[4] for x in casos)}; ganan dato {sum(x[3] is None and x[4] is not None for x in casos)}; lo pierden {sum(x[3] is not None and x[4] is None for x in casos)}")
for nom, k in (("vieja", 3), ("nueva", 4)):
    for g_, val in (("gana", False), ("pierde", True)):
        l = [x for x in casos if x[k] is val]
        if l:
            r = np.array([x[1] for x in l]) * 100
            P(f"PANICO cuenta {nom}, {g_}: {len(l)} casos/{len({x[0] for x in l})} emp · 3 meses med {np.median(r):+.1f}% prom {r.mean():+.1f}% · suben {np.mean(r>0)*100:.0f}% · tocó -25% {np.mean([x[2] for x in l])*100:.0f}%")
