"""23/12/2026: ¿el chequeo de trampa (mesa/agentes/trampa.py) separa lo barato de verdad de lo que parece barato?
Balances de la SEC con lo publicado en cada fecha, precio de Yahoo. Solo lee fuentes públicas (ni IOL ni la base) e imprime agregados."""
import bisect, collections, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import numpy as np
from mesa.agentes import trampa as T
from mesa.agentes import fundamentos as FU
from mesa.agentes.fundamentos import _ciks, H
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
        if not c: falla["sin SEC"] += 1; return [], None
        time.sleep(0.4)
        j = gratis._S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json", headers=H, timeout=60).json()
        g = j["facts"].get("us-gaap", {})
        acc = ((g.get("WeightedAverageNumberOfDilutedSharesOutstanding") or {}).get("units") or {}).get("shares") or []
        gan = ((g.get("NetIncomeLoss") or g.get("ProfitLoss") or {}).get("units") or {}).get("USD") or []
        fs, cs, ad, sp = precios(t)
        out = []
        futuro = T._serie(g, T.GANANCIA, "9999")
        for pub in sorted({x["filed"] for x in gan if str(x.get("form", "")).startswith(("10-Q", "10-K"))}):
            i = bisect.bisect_right(fs, pub)  # se compra el día siguiente a la publicación
            if i >= len(fs) or fs[i] > pub[:4] + "-12-31" and i == 0 or fs[0] > pub: continue
            e = T.evaluar(j, pub)
            if not e or e["ganancia"] <= 0 or T._dias(e["al"], pub) > 150: continue
            a_ = [x for x in acc if x["filed"] <= pub and x["end"] == e["al"]]
            if not a_: continue
            n = min(a_, key=lambda x: (T._dias(x["start"], x["end"]), x["filed"]))["val"]
            k = 1.0
            for f, r in sp:
                if f > pub: k *= r
            if not n: continue
            pe = cs[i] * k * n / e["ganancia"]
            fila = {"t": t, "a": pub[:4], "pub": pub, "pe": pe, "e": e, "x": {}, "r": {},
                    "pn": cs[i] * k * n / e["prom_5a"] if e.get("prom_5a", 0) > 0 else None}
            fut = next((v for z, v in futuro.items() if abs(T._dias(e["al"], z) - 365) <= 15), None)
            fila["cae"] = None if fut is None else fut / e["ganancia"] - 1
            s = bisect.bisect_left(SF, fs[i])
            for nom, d in (("1m", 21), ("3m", 63), ("1a", 252)):
                if i + d < len(ad) and s + d < len(SA):
                    fila["r"][nom] = ad[i + d] / ad[i] - 1; fila["x"][nom] = fila["r"][nom] - (SA[s + d] / SA[s] - 1)
            out.append(fila)
        # control de la ganancia de 12 meses que hoy usa la mesa (suma 4 trimestres) contra la correcta
        eps = lambda: (((g.get("EarningsPerShareDiluted") or {}).get("units") or {}).get("USD/shares") or [])
        p = FU._periodos(eps(), 80, 100)
        ctrl = (t, _dias4(p), round(sum(v for _, v in p[-4:]), 2), p[-1][0], T.doce_meses(eps()).get(p[-1][0])) if len(p) >= 8 else None
        return out, ctrl
    except Exception as ex:
        falla[type(ex).__name__] += 1
        return [], None


def _dias4(p): return T._dias(p[-4][0], p[-1][0])


with ThreadPoolExecutor(3) as ex:
    todo = list(ex.map(uno, UNI))
F = [x for xs, _ in todo for x in xs]
P = lambda s: print("::notice::" + s)
P(f"{len(F)} balances con ganancia, {len({x['t'] for x in F})} empresas, {min(x['a'] for x in F)}-{max(x['a'] for x in F)}; sin datos: {dict(falla)}")
R = np.random.default_rng(7)


def linea(nom, xs):
    p = [f"{nom}: {len(xs)} casos/{len({x['t'] for x in xs})} emp"]
    c = np.array([x["cae"] for x in xs if x["cae"] is not None])
    if len(c): p.append(f"ganancia al año: baja {np.mean(c < 0)*100:.0f}%, se parte al medio o peor {np.mean(c <= -.5)*100:.0f}%")
    for pl in ("1m", "3m", "1a"):
        y = [x for x in xs if pl in x["x"]]
        if len(y) < 30: p.append(f"{pl} pocos"); continue
        e, r = np.array([x["x"][pl] for x in y]), np.array([x["r"][pl] for x in y])
        p.append(f"{pl}: med {np.median(r)*100:+.1f}%, vs SP med {np.median(e)*100:+.1f}% prom {e.mean()*100:+.1f}%, gana {np.mean(e>0)*100:.0f}%, pierde 20%+ {np.mean(r<-.2)*100:.0f}%")
    P(" · ".join(p))


def dif(nom, A, B):
    """Diferencia A menos B con intervalo 90%, sorteando empresas enteras."""
    o = [f"DIF {nom}"]
    ts = sorted({x["t"] for x in A + B})
    for et, val in [("ganancia se parte al medio", lambda x: None if x["cae"] is None else float(x["cae"] <= -.5))] + \
            [(f"{pl} vs SP prom", lambda x, pl=pl: x["x"].get(pl)) for pl in ("1m", "3m", "1a")]:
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


med = [x for x in F if x["e"]["medidas"] >= 2]
for nom, xs in (("TODAS", med), ("P/E<15", [x for x in med if x["pe"] < 15])):
    con, sin = [x for x in xs if x["e"]["senales"]], [x for x in xs if not x["e"]["senales"]]
    linea(nom, xs); linea(nom + " limpias", sin); linea(nom + " con señal", con); dif(nom + " con señal - limpias", con, sin)
    for s in ("salto", "ventas_baja", "unica_vez"):
        A, B = [x for x in xs if x["e"][s] is True], [x for x in xs if x["e"][s] is False]
        linea(f"{nom} {s}", A); dif(f"{nom} {s} sí - no", A, B)
    d2 = [x for x in xs if len(x["e"]["senales"]) >= 2]
    linea(nom + " 2+ señales", d2); dif(nom + " 2+ señales - limpias", d2, sin)
bar = [x for x in med if x["pe"] < 15]
# las dos pruebas de precio: la "mitad" de la guía (P/E x2 sigue < 25) y el promedio de 5 años
A, B = [x for x in bar if x["pe"] * 2 >= 25], [x for x in bar if x["pe"] * 2 < 25]
linea("P/E<15 NO pasa la prueba de la mitad", A); linea("P/E<15 pasa la mitad", B); dif("no pasa mitad - pasa", A, B)
A, B = [x for x in bar if "prom_5a" in x["e"] and (x["pn"] is None or x["pn"] >= 25)], [x for x in bar if x["pn"] and x["pn"] < 25]
linea("P/E<15 pero 25+ con ganancia prom 5a", A); linea("P/E<15 y <25 con prom 5a", B); dif("cara con prom 5a - barata", A, B)
for a, b in (("2010", "2017"), ("2018", "2026")):
    s = [x for x in bar if a <= x["a"] <= b]
    dif(f"P/E<15 {a}-{b} con señal - limpias", [x for x in s if x["e"]["senales"]], [x for x in s if not x["e"]["senales"]])
for t, d in (("MRNA", "2022-02"), ("PFE", "2023-02"), ("NVDA", "2026-1"), ("MU", "2018-1"), ("MU", "2022-0"), ("COST", "2026-1"), ("TGT", "2026-1")):
    for x in [x for x in F if x["t"] == t and x["pub"].startswith(d)][-1:]:
        P(f"CASO {t} {x['pub']}: P/E {x['pe']:.1f}, con prom 5a {x['pn'] and round(x['pn'],1)}, señales {x['e']['senales']}, veces {x['e'].get('veces')}, ventas {x['e'].get('ventas_pct')}%, ganancia al año {x['cae']}, 1a {x['r'].get('1a')}")
C = [c for _, c in todo if c]
mal = [c for c in C if c[1] > 300]
P(f"CONTROL ganancia 12m de la mesa: {len(mal)} de {len(C)} empresas suman 4 trimestres que NO son seguidos (falta el cuarto)")
cmpb = [(t, a, b) for t, d, a, f, b in C if b and abs(a / b - 1) > .1]
P(f"CONTROL difiere más de 10%: {len(cmpb)} de {sum(1 for c in C if c[4])}. Ejemplos (mesa vs correcto): " + "; ".join(f"{t} {a} vs {b:.2f}" for t, a, b in cmpb if t in ("NVDA","COST","TGT","AVGO","AMD","MSFT","AAPL","MU","GOOGL","PLTR","META","KO","AMZN","WMT","XOM")))
