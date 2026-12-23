"""23/12/2026 (Clau): el foso de Buffett y el precio razonable, medidos de nuevo con la corrección de los desdoblamientos,
sin extranjeras y con dividendos. Compara con cómo se medía antes. Solo imprime agregados."""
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
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.agentes.fundamentos import NO_EMPRESA
_pan = (almacen_por_defecto().get("ui/panel") or {}).get("titulos") or {}
UNI = [t for t in dict.fromkeys(UNI + [t for t, x in _pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C"))]) if t not in NO_EMPRESA]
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
        fs, cs, ad, sp = precios(t)
        out = []
        for fin, pub, _ in s["ganancia"]:
            i = bisect.bisect_right(fs, pub)
            if i >= len(fs) or i + 252 >= len(fs): continue
            k = 1.0
            for f, r in sp:
                if f > fs[i]: k *= r
            q, v = B.evaluar_buffett(s, cs[i] * k, pub, t), B.evaluar_buffett(s, cs[i], pub, t)
            if not q: continue
            j0 = bisect.bisect_left(SF, fs[i])
            fila = {"t": t, "a": pub[:4], "q": q, "v": v or q, "r": {}, "e": {}}
            for nom, d in (("1a", 252), ("3a", 756)):
                if i + d < len(ad) and j0 + d < len(SA):
                    fila["r"][nom] = ad[i + d] / ad[i] - 1; fila["e"][nom] = fila["r"][nom] - (SA[j0 + d] / SA[j0] - 1)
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


print(f"::notice::{len(F)} balances, {len({x['t'] for x in F})} empresas, {min(x['a'] for x in F)}-{max(x['a'] for x in F)}")
linea("todas", F)
m = lambda q: q["margen_pct"] if q.get("margen_pct") is not None else None
R_ = (("foso", lambda q: q["foso"]), ("4-5 señales", lambda q: q["evaluadas"] >= 6 and 4 <= q["cumple"] <= 5), ("3 o menos señales", lambda q: q["evaluadas"] >= 6 and q["cumple"] <= 3),
      ("foso y precio razonable", lambda q: q["foso"] and m(q) is not None and m(q) >= 0), ("foso y margen 25%+", lambda q: q["foso"] and m(q) is not None and m(q) >= 25),
      ("foso pero cara", lambda q: q["foso"] and m(q) is not None and m(q) < 0), ("margen 25%+ sin mirar foso", lambda q: m(q) is not None and m(q) >= 25),
      ("cara sin mirar foso", lambda q: m(q) is not None and m(q) < 0), ("rinde 5%+ para el dueño", lambda q: (q.get("rinde_duenio") or 0) >= 5))
for nom, f in R_:
    linea("BIEN " + nom, [x for x in F if f(x["q"])])
    linea("ANTES " + nom, [x for x in F if f(x["v"])])
    for a, b in (("2009", "2017"), ("2018", "2026")): linea(f"BIEN {nom} {a}-{b}", [x for x in F if f(x["q"]) and a <= x["a"] <= b])
fr = R_[3][1]
linea("solo por el error: foso y precio razonable", [x for x in F if fr(x["v"]) and not fr(x["q"])])
