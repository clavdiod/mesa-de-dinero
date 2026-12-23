"""23/12/2026 (Clau): Lynch y Greenblatt (y Buffett, que usa la misma prueba) medidos de nuevo con la corrección de Graham:
se deshacen los desdoblamientos (Yahoo ajusta los precios viejos, la SEC no ajusta las acciones), se excluyen las extranjeras y
se cuentan los dividendos. Compara con cómo se medía antes. Solo imprime agregados."""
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


def regla(ly, q):
    """La misma decisión que mesa/agentes/posiciones.de_libros."""
    if not ly or ly.get("categoria") == "ciclica" or (ly.get("deuda_patrimonio") or 0) > 1: return None
    if (ly.get("caja_neta_pct") or 0) > 10: return "caja"
    if B.es_combo_lynch(ly): return "combo"
    return "greenblatt" if B.es_formula_magica(q) else None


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
            ly, q = B.evaluar_lynch(s, cs[i] * k, pub, ticker=t), B.evaluar_calidad(s, cs[i] * k, pub, t)
            lv, qv = B.evaluar_lynch(s, cs[i], pub, ticker=t), B.evaluar_calidad(s, cs[i], pub, t)
            j0 = bisect.bisect_left(SF, fs[i])
            fila = {"t": t, "a": pub[:4], "ly": ly, "q": q, "lv": lv, "qv": qv, "reg": regla(ly, q), "rv": regla(lv, qv), "r": {}, "e": {}}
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
caja = lambda l: bool(l and (l.get("caja_neta_pct") or 0) > 10)
linea("todas", F)
for nom, f, g in (("LYNCH caja neta >10%", lambda x: caja(x["ly"]), lambda x: caja(x["lv"])),
                  ("LYNCH crece+PEG<1+poca deuda", lambda x: B.es_combo_lynch(x["ly"]), lambda x: B.es_combo_lynch(x["lv"])),
                  ("GREENBLATT formula magica", lambda x: B.es_formula_magica(x["q"]), lambda x: B.es_formula_magica(x["qv"])),
                  ("BUFFETT ROE 15%+ y poca deuda", lambda x: B.es_buffett(x["q"]), lambda x: B.es_buffett(x["qv"])),
                  ("PROPUESTA mesa: caja", lambda x: x["reg"] == "caja", lambda x: x["rv"] == "caja"),
                  ("PROPUESTA mesa: combo", lambda x: x["reg"] == "combo", lambda x: x["rv"] == "combo"),
                  ("PROPUESTA mesa: greenblatt", lambda x: x["reg"] == "greenblatt", lambda x: x["rv"] == "greenblatt"),
                  ("PROPUESTA mesa: cualquiera", lambda x: x["reg"], lambda x: x["rv"])):
    linea("BIEN " + nom, [x for x in F if f(x)])
    linea("ANTES " + nom, [x for x in F if g(x)])
    linea("solo por el error " + nom, [x for x in F if g(x) and not f(x)])
    for a, b in (("2009", "2017"), ("2018", "2026")): linea(f"BIEN {nom} {a}-{b}", [x for x in F if f(x) and a <= x["a"] <= b])
linea("ciclicas", [x for x in F if x["ly"] and x["ly"]["categoria"] == "ciclica"])
linea("mucha deuda", [x for x in F if x["ly"] and (x["ly"]["deuda_patrimonio"] or 0) > 1])
