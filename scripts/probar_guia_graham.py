"""22/12/2026 (Clau: "probá todo con la historia"): guía de Graham. Con lo publicado en la SEC hasta cada fecha.
Corrige dos cosas de probar_graham.py: (1) Yahoo corrige precios viejos por desdoblamientos y la SEC no, así que las que después
hicieron split parecían baratas (miraba el futuro): acá se deshace; (2) excluye las extranjeras (ADR con otra cantidad de acciones).
Solo imprime agregados."""
import math, time, bisect, collections
from datetime import datetime, timezone
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from mesa.agentes import biblioteca as B
from mesa.agentes.fundamentos import _ciks, H
from mesa.datos import gratis

UNI = """AAPL MSFT GOOGL AMZN META TSLA NVDA AMD INTC KO PEP MCD WMT DIS NFLX BA JPM BAC C GS XOM CVX PFE JNJ MRNA NKE SBUX UBER PYPL V MA ORCL CRM ADBE AVGO QCOM
COIN LMT RTX NOC SLB OXY NEM ABBV ABT ADI ADP AIG AMAT AMGN AXP BIIB BK BKNG BMY CAH CAT CL COP COST CSCO CVS DD DE DOW EA EBAY EFX F FCX FDX FSLR GE GILD GIS GLW GM GRMN
HAL HD HOG HON HPQ HSY IBM IFF IP ISRG KMB LLY LRCX LOW MDLZ MDT MMM MO MOS MRK MRVL MS MSI MU NUE PG PM PSX REGN ROST SHW SNA SO SPGI SYY T TGT TJX TMO TMUS TRV TXN
UNH UNP UPS USB URBN VLO VRSN VZ WBA WFC WMB X XRX YELP ZM ETSY SQ ROKU SNOW PLTR CRWD PANW TWLO DAL AAL UAL LUV CCL RCL MAR HLT KMI PCAR EMR ETN ITW GD""".split()
P1, P2 = 1230768000, int(time.time())


def precios(t):
    r = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1={P1}&period2={P2}&interval=1d&events=split%2Cdiv", headers=gratis._UA_JSON, timeout=40)
    x = r.json()["chart"]["result"][0]
    q = x["indicators"]["quote"][0]["close"]; ad = x["indicators"]["adjclose"][0]["adjclose"]
    f = lambda ts: datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
    v = [(f(ts), c, a) for ts, c, a in zip(x["timestamp"], q, ad) if c and a]
    sp = [(f(s["date"]), s["numerator"] / s["denominator"]) for s in ((x.get("events") or {}).get("splits") or {}).values() if s.get("denominator")]
    return [a[0] for a in v], [a[1] for a in v], [a[2] for a in v], sp


SF, _, SA, _ = precios("SPY")
CIK = _ciks()


def crudo(j, k):
    return (j.get("facts", {}).get("us-gaap", {}).get(k) or {}).get("units", {}).get("USD") or []


def uno(t):
    try:
        c = CIK.get(t)
        if not c: return []
        time.sleep(0.4)
        j = gratis._S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json", headers=H, timeout=60).json()
        if any(str(x.get("form", "")).startswith(("20-F", "40-F")) for x in crudo(j, "Assets")): return []
        s = B.datos_sec(c)
        if not s: return []
        s["pas_tot"] = B._instantes(crudo(j, "Liabilities"))
        fs, cs, ad, sp = precios(t)
        out = []
        for fin, pub, _ in s["ganancia"]:
            i = bisect.bisect_right(fs, pub)
            if i >= len(fs) or i + 252 >= len(fs): continue
            k = 1.0
            for f, r in sp:
                if f > fs[i]: k *= r
            p = cs[i] * k
            ev = B.evaluar(s, p, pub)
            viejo = B.evaluar(s, cs[i], pub) or {}
            if not ev or ev["anios_eps"] < 5: continue
            ult = lambda n: ([v for e, f, v in s.get(n) or [] if f <= pub] or [None])[-1]
            acc, ac, pt = ult("acciones"), ult("act_corr"), ult("pas_tot")
            if not acc: continue
            g10 = [v / acc for e, f, v in s["ganancia"] if f <= pub][-10:]
            e3, v3 = sum(g10[-3:]) / 3, sum(g10[:3]) / 3
            val = None
            if e3 > 0 and v3 > 0 and len(g10) >= 7:
                g = min(max(((e3 / v3) ** (1 / (len(g10) - 3)) - 1) * 100, 0), 15)
                val = e3 * (8.5 + 2 * g)
            j0 = bisect.bisect_left(SF, fs[i])
            fila = {"split": k != 1, "vn": viejo.get("cumple") or 0, "vm": viejo.get("margen_pct"), "t": t, "a": pub[:4], "n": ev["cumple"], "m": 1 - p / ev["numero_graham"] if ev.get("numero_graham") else None,
                    "gf": 1 - p / val if val else None, "nn": bool(ac and pt and p < (ac - pt) / acc * 2 / 3), "r": {}, "e": {}, "sal": {}}
            for nom, d in (("1a", 252), ("2a", 504), ("3a", 756)):
                if i + d < len(ad) and j0 + d < len(SA):
                    fila["r"][nom] = ad[i + d] / ad[i] - 1; fila["e"][nom] = fila["r"][nom] - (SA[j0 + d] / SA[j0] - 1)
            if "3a" in fila["r"]:
                fin3 = SA[j0 + 756]
                for nom, ob, tope in (("vender en +50%", .5, 756), ("vender en +100%", 1., 756), ("vender en +50% o a los 2 años", .5, 504)):
                    h = next((d for d in range(1, tope + 1) if ad[i + d] / ad[i] - 1 >= ob), tope)
                    fila["sal"][nom] = ad[i + h] / ad[i] * fin3 / SA[j0 + h] - 1  # lo vendido pasa al S&P hasta los 3 años
                mx, h = ad[i], 756
                for d in range(1, 757):
                    mx = max(mx, ad[i + d])
                    if mx / ad[i] >= 1.5 and ad[i + d] <= mx * .88: h = d; break
                fila["sal"]["desde +50%, stop móvil 12%"] = ad[i + h] / ad[i] * fin3 / SA[j0 + h] - 1
            out.append(fila)
        return out
    except Exception as ex:
        print("falló uno:", type(ex).__name__)
        return []


with ThreadPoolExecutor(3) as ex:
    F = [x for xs in ex.map(uno, UNI) for x in xs]
R = np.random.default_rng(7)


def ic(xs, plazo):
    """Intervalo 90% de la mediana contra el S&P, sorteando empresas (los balances de una misma empresa no son independientes)."""
    g = collections.defaultdict(list)
    for x in xs: g[x["t"]].append(x["e"][plazo])
    k = list(g)
    m = [np.median(np.concatenate([g[k[z]] for z in R.integers(0, len(k), len(k))])) for _ in range(600)]
    return np.percentile(m, 5) * 100, np.percentile(m, 95) * 100


def linea(nom, xs):
    p = [nom, f"{len(xs)} casos/{len({x['t'] for x in xs})} emp"]
    for pl in ("1a", "3a"):
        ys = [x for x in xs if pl in x["e"]]
        if len(ys) < 15: p.append(f"{pl}: pocos ({len(ys)})"); continue
        e = np.array([x["e"][pl] for x in ys]); r = np.array([x["r"][pl] for x in ys]); a, b = ic(ys, pl)
        p.append(f"{pl}: rinde med {np.median(r)*100:+.1f}% | vs S&P med {np.median(e)*100:+.1f}% [{a:+.1f};{b:+.1f}] prom {e.mean()*100:+.1f}% gana {np.mean(e>0)*100:.0f}% | peor10 {np.percentile(r,10)*100:+.0f}%")
    print("::notice::" + " · ".join(p))


m = lambda x, k="m": -9 if x[k] is None else x[k]
print(f"::notice::{len(F)} balances, {len({x['t'] for x in F})} empresas, {min(x['a'] for x in F)}-{max(x['a'] for x in F)}")
linea("todas", F)
for a, b in ((0, 2), (3, 4), (5, 7)): linea(f"cumple {a}-{b}", [x for x in F if a <= x["n"] <= b])
linea("HOY: 5+ y margen>=0", [x for x in F if x["n"] >= 5 and m(x) >= 0])
linea("GUIA: 5+ y margen>=1/3", [x for x in F if x["n"] >= 5 and m(x) >= 1 / 3])
linea("intermedio: 5+ y margen>=20%", [x for x in F if x["n"] >= 5 and m(x) >= .2])
linea("5+ y margen 0 a 1/3", [x for x in F if x["n"] >= 5 and 0 <= m(x) < 1 / 3])
linea("5+ sin margen", [x for x in F if x["n"] >= 5 and m(x) < 0])
linea("margen>=1/3 solo", [x for x in F if m(x) >= 1 / 3])
linea("margen>=0 solo", [x for x in F if m(x) >= 0])
linea("formula crecimiento margen>=1/3", [x for x in F if m(x, "gf") >= 1 / 3])
linea("formula crecimiento sin margen", [x for x in F if x["gf"] is not None and x["gf"] < 0])
linea("net-net", [x for x in F if x["nn"]])
linea("puntaje alto (7 criterios + margen 1/3 >= 6 de 8)", [x for x in F if x["n"] + (m(x) >= 1 / 3) >= 6])
for nom, f in (("5+ y margen>=0", lambda x: x["n"] >= 5 and m(x) >= 0), ("todas", lambda x: True)):
    for a, b in (("2010", "2017"), ("2018", "2026")): linea(f"{nom} {a}-{b}", [x for x in F if f(x) and a <= x["a"] <= b])
    y = [x for x in F if f(x) and x["sal"]]
    if y:
        h = np.array([x["r"]["3a"] for x in y])
        print(f"::notice::SALIDA {nom} ({len(y)}): aguantar 3 años med {np.median(h)*100:+.1f}% prom {h.mean()*100:+.1f}% peor10 {np.percentile(h,10)*100:+.0f}% | " + " | ".join(
            f"{k}: med {np.median(v)*100:+.1f}% prom {v.mean()*100:+.1f}% peor10 {np.percentile(v,10)*100:+.0f}% mejor que aguantar {np.mean(v>h)*100:.0f}%" for k in y[0]["sal"] for v in [np.array([x["sal"][k] for x in y])]))
linea("COMO ANTES (sin deshacer splits): cumple 5-7", [x for x in F if x["vn"] >= 5])
linea("COMO ANTES: 5+ y margen>=0", [x for x in F if x["vn"] >= 5 and (x["vm"] if x["vm"] is not None else -1) >= 0])
linea("COMO ANTES: las que entraban solo por el error", [x for x in F if x["vn"] >= 5 and (x["vm"] if x["vm"] is not None else -1) >= 0 and not (x["n"] >= 5 and m(x) >= 0)])
# regla 25-75, con S&P y bonos del Tesoro de EE. UU. (IEF)
bf, _, ba, _ = precios("IEF"); mb = dict(zip(bf, ba)); ms = dict(zip(SF, SA)); fe = sorted(set(mb) & set(ms))
rs = np.array([ms[b] / ms[a] - 1 for a, b in zip(fe, fe[1:])]); rb = np.array([mb[b] / mb[a] - 1 for a, b in zip(fe, fe[1:])])
o = []
for w in (.18, .25, .5, .75):
    for reb in (True, False):
        s, b, c = w, 1 - w, []
        for n, (x, y) in enumerate(zip(rs, rb)):
            s *= 1 + x; b *= 1 + y; c.append(s + b)
            if reb and fe[n + 1][:4] != fe[n][:4]: s, b = (s + b) * w, (s + b) * (1 - w)
        c = np.array(c); an = c[-1] ** (252 / len(c)) - 1; dd = (c / np.maximum.accumulate(c) - 1).min()
        o.append(f"{w*100:.0f}% acc {'rebal' if reb else 'sin rebal'}: {an*100:+.1f}%/año, peor caída {dd*100:.0f}%")
print(f"::notice::25-75 desde {fe[0]}: " + " | ".join(o))
