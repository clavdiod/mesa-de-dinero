"""24/12/2026: ¿el crecimiento exigido por el precio (mesa/agentes/exigido.py) separa lo que después rinde de lo que no?
Balances de la SEC con lo publicado en cada fecha, precio de Yahoo. Solo lee fuentes públicas (ni IOL ni la base) e imprime agregados."""
import bisect, collections, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import numpy as np
from mesa.agentes import exigido as X, ganancia12m as G, trampa as T
from mesa.agentes.fundamentos import _ciks, hechos
from mesa.datos import gratis

UNI = """AAPL MSFT GOOGL AMZN META TSLA NVDA AMD INTC KO PEP MCD WMT DIS NFLX BA JPM BAC C GS XOM CVX PFE JNJ MRNA NKE SBUX UBER PYPL V MA ORCL CRM ADBE AVGO QCOM
COIN LMT RTX NOC SLB OXY NEM ABBV ABT ADI ADP AIG AMAT AMGN AXP BIIB BK BKNG BMY CAH CAT CL COP COST CSCO CVS DD DE DOW EA EBAY EFX F FCX FDX FSLR GE GILD GIS GLW GM GRMN
HAL HD HOG HON HPQ HSY IBM IFF IP ISRG KMB LLY LRCX LOW MDLZ MDT MMM MO MOS MRK MRVL MS MSI MU NUE PG PM PSX REGN ROST SHW SNA SO SPGI SYY T TGT TJX TMO TMUS TRV TXN
UNH UNP UPS USB URBN VLO VRSN VZ WFC WMB X XRX YELP ZM ETSY ROKU SNOW PLTR CRWD PANW TWLO DAL AAL UAL LUV CCL RCL MAR HLT KMI PCAR EMR ETN ITW GD
M KSS GPS GAP BBY BBWI VFC HBI NWL WHR PARA CLF AA STLD DVN APA MRO HES EOG CF NTR LYB TSN KHC CPB CAG WBA VTRS TEVA PRGO OGN UAA FL AAP DG DLTR SWKS ON TER HPE NTAP STX WDC""".split()
UNI = list(dict.fromkeys(UNI))
CIK = _ciks()
f_ = lambda ts: datetime.fromtimestamp(ts, timezone.utc).date().isoformat()


def precios(t):
    x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=1230768000&period2={int(time.time())}&interval=1d&events=split%2Cdiv",
                      headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
    q, ad = x["indicators"]["quote"][0]["close"], x["indicators"]["adjclose"][0]["adjclose"]
    v = [(f_(ts), c, a) for ts, c, a in zip(x["timestamp"], q, ad) if c and a]
    sp = [(f_(s["date"]), s["numerator"] / s["denominator"]) for s in ((x.get("events") or {}).get("splits") or {}).values() if s.get("denominator")]
    return [a[0] for a in v], [a[1] for a in v], [a[2] for a in v], sp


SF, _, SA, _ = precios("SPY")
falla = collections.Counter()


def uno(t):
    try:
        c = CIK.get(t)
        if not c: falla["sin SEC"] += 1; return []
        time.sleep(0.4)
        g = hechos(c)["facts"].get("us-gaap", {})
        g = {k: g[k] for k in set(G.CLAVES + T.VENTAS + X.CAJA + X.EQUIPOS + X.EN_ACCIONES + X.FINANCIERA) if k in g}
        pubs = sorted({x["filed"] for k in T.GANANCIA for x in ((g.get(k) or {}).get("units") or {}).get("USD") or []
                       if str(x.get("form", "")).startswith(("10-Q", "10-K"))})
        fs, cs, ad, sp = precios(t)
        futuro = T._serie(g, T.GANANCIA, "9999")
        out, ya = [], set()
        for pub in pubs:
            i = bisect.bisect_right(fs, pub)  # se compra el día siguiente a la publicación
            if i >= len(fs) or not fs or fs[0] > pub: continue
            g12 = G.calcular(g, pub)
            if not g12 or g12["al"] in ya or T._dias(g12["al"], pub) > 150: continue
            ya.add(g12["al"])
            b = X.base(g, g12["al"], pub)
            k = 1.0
            for f, r in sp:
                if f > pub: k *= r
            e = X.evaluar({"eps_12m": g12["eps"], "caja_12m": b.pop("caja_accion", None), "crec_base": b}, cs[i] * k)
            if not e: continue
            if e.get("motivo"): motivos[e["motivo"]] += 1; continue
            fila = {"t": t, "a": pub[:4], "pub": pub, "e": e, "x": {}, "r": {}}
            h, m = futuro.get(g12["al"]), T._hace(futuro, (datetime.fromisoformat(g12["al"]).replace(year=int(g12["al"][:4]) + 3) if g12["al"][5:] != "02-29" else datetime(int(g12["al"][:4]) + 3, 2, 28)).date().isoformat(), 0)
            fila["despues"] = None if not h or h <= 0 or m is None else ((m / h) ** (1 / 3) - 1 if m > 0 else -1.0)
            s = bisect.bisect_left(SF, fs[i])
            for nom, d in PL:
                if i + d < len(ad) and s + d < len(SA):
                    fila["r"][nom] = ad[i + d] / ad[i] - 1; fila["x"][nom] = fila["r"][nom] - (SA[s + d] / SA[s] - 1)
            out.append(fila)
        return out
    except Exception as ex:
        falla[type(ex).__name__] += 1
        return []


PL = (("1m", 21), ("3m", 63), ("1a", 252), ("3a", 756))
motivos = collections.Counter()
with ThreadPoolExecutor(3) as ex:
    F = [x for xs in ex.map(uno, UNI) for x in xs]
P = lambda s: print("::notice::" + s)
P(f"{len(F)} balances medidos, {len({x['t'] for x in F})} empresas, {min(x['a'] for x in F)}-{max(x['a'] for x in F)}; no se miden {dict(motivos)}; fallas {dict(falla)}")
R = np.random.default_rng(7)


def linea(nom, xs):
    p = [f"{nom}: {len(xs)} casos/{len({x['t'] for x in xs})} emp"]
    c = [x for x in xs if x["despues"] is not None]
    if c: p.append(f"exigía med {np.median([x['e']['exige'] for x in c])*100:.0f}%, a 3 años la ganancia creció med {np.median([x['despues'] for x in c])*100:.0f}%, cumplió {np.mean([x['despues'] >= x['e']['exige'] for x in c])*100:.0f}% (n={len(c)})")
    for pl, _ in PL:
        y = [x for x in xs if pl in x["x"]]
        if len(y) < 30: p.append(f"{pl} pocos"); continue
        e, r = np.array([x["x"][pl] for x in y]), np.array([x["r"][pl] for x in y])
        p.append(f"{pl}: med {np.median(r)*100:+.1f}%, vs SP med {np.median(e)*100:+.1f}% prom {e.mean()*100:+.1f}%, le gana {np.mean(e>0)*100:.0f}%, pierde 20%+ {np.mean(r<-.2)*100:.0f}%")
    P(" · ".join(p))


def dif(nom, A, B):
    """Diferencia A menos B con intervalo 90%, sorteando empresas enteras."""
    o, ts = [f"DIF {nom}"], sorted({x["t"] for x in A + B})
    vals = [(f"{pl} vs SP prom", lambda x, pl=pl: x["x"].get(pl)) for pl, _ in PL] + [(f"{pl} pierde 20%+", lambda x, pl=pl: float(x["r"][pl] < -.2) if pl in x["r"] else None) for pl in ("3m", "1a")]
    for et, val in vals:
        def agr(xs):
            d = collections.defaultdict(lambda: [0.0, 0])
            for x in xs:
                v = val(x)
                if v is not None: d[x["t"]][0] += v; d[x["t"]][1] += 1
            return np.array([d[t] if t in d else [0.0, 0] for t in ts])
        a, b = agr(A), agr(B)
        m = lambda q: q[:, 0].sum() / max(q[:, 1].sum(), 1)
        z = [m(a[k]) - m(b[k]) for k in (R.integers(0, len(ts), len(ts)) for _ in range(2000))]
        o.append(f"{et}: {(m(a)-m(b))*100:+.1f} [{np.percentile(z,5)*100:+.1f};{np.percentile(z,95)*100:+.1f}]")
    P(" · ".join(o))


con = [x for x in F if x["e"]["exigente"] is not None]
si, no = [x for x in con if x["e"]["exigente"]], [x for x in con if not x["e"]["exigente"]]
linea("TODAS", con); linea("EXIGENTE", si); linea("no exigente", no); dif("exigente - no", si, no)
for a, b in (("2009", "2017"), ("2018", "2026")):
    dif(f"{a}-{b} exigente - no", [x for x in si if a <= x["a"] <= b], [x for x in no if a <= x["a"] <= b])
for lo, hi in ((-1, 0), (0, .10), (.10, .20), (.20, .30), (.30, 9)):
    linea(f"exige {lo*100:.0f} a {hi*100:.0f}%", [x for x in con if lo <= x["e"]["exige"] < hi])
A, B = [x for x in con if x["e"]["exige"] >= .20], [x for x in con if x["e"]["exige"] < .10]
dif("exige 20%+ - menos de 10%", A, B)
