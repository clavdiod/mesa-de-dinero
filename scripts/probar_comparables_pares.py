"""30/12/2026 (pedido de Clau, por dos tweets: guía de valuación de @LitoralFinanzas y equipo de "pairs trading" de @RitOnchain).
SOLO PRUEBA, solo fuentes públicas (SEC, Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.
Definido ANTES de mirar resultados; no se ajusta.

RUBRO = dos primeros números del código SIC de la SEC. EXÁMENES: CEDEARs; S&P 500 fuera de CEDEARs.

A) COMPARABLES. MÚLTIPLO = EV/EBITDA de 12 meses, solo con lo publicado hasta ese día (primera cifra publicada). EV = valor en bolsa + deuda + minoritarios +
   preferidas - caja. Sin financieras ni las que presentan 20-F/40-F; sin EBITDA o EV negativos ni múltiplos de más de 100.
   RELATIVO = múltiplo contra la mediana de su rubro ese día (los dos grupos juntos, 5 empresas o más).
   BARATA = 20% con menor RELATIVO; CARA = 20% con mayor. Compra al cierre del día siguiente, con dividendos, a 20 y a 60 ruedas, sin pisarse, desde 2010.
   Medida: lo que rindió menos el promedio de las otras de su rubro en los mismos días.
   BARATA sirve si en los DOS exámenes el rango 98,75% (4 pruebas), sorteando años enteros, queda arriba de cero y el promedio supera 1,2 (la comisión).
   CARA sirve para descartar entradas si en los DOS el rango queda debajo de cero.
B) PARES, con los números del tweet: 250 ruedas para aprender, 60 para operar, y se avanza. Dos papeles del mismo rubro (no la misma empresa).
   Filtros: Engle-Granger de -3,4 o menos en los dos sentidos; beta positiva que no cambió más de 25% contra las 250 anteriores; media vida de 2 a 20 ruedas.
   Entra con puntaje de 2 a 3, sale en 0, en 3,5 o a las 3 medias vidas. Se ejecuta al cierre siguiente. Después de un corte espera la vuelta a 0.
   LITERAL: los 20 pares más parecidos de cada período. AMPLIA: los 200 más parecidos.
   SOLO_COMPRA: comprar el que quedó atrás, contra el promedio de su rubro en los mismos días, neto de 1,2. Es lo que Clau puede hacer.
   LARGO_CORTO: comprar uno y vender en corto el otro, % sobre la plata de cada lado, con 2,4 (cuatro órdenes a 0,6) y con 0,28 (la del tweet; informa).
   Pasa si en los DOS exámenes el rango 98,75% por años queda arriba de cero y hay 100 operaciones o más. Principales: SOLO_COMPRA en LITERAL y en AMPLIA;
   LARGO_CORTO en LITERAL y en AMPLIA. Informan: pares sin filtros (testigo de los filtros) y bancos y energéticas argentinas en Nueva York.
Límites: solo empresas que hoy existen y hoy están en esas listas; el costo de pedir prestado el papel no está.
"""
import bisect, csv, io, json, os, sys, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_flujo_caja import acciones, dia, doce_meses, r2, tabla_sec

ALFA = 98.75
dice = lambda *a, **o: print("@@", *a, json.dumps(o, ensure_ascii=False, default=float), flush=True)


def rango(x, g, R, a=ALFA):
    x, g = np.asarray(x, float), np.asarray(g)
    u, inv = np.unique(g, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


# ---------- balances ----------
def saldos(xs):
    q = {}
    for x in xs or []:
        if x.get("end") and x.get("filed") and not x.get("start"): q[x["end"]] = min(q.get(x["end"], (x["filed"], x["val"])), (x["filed"], x["val"]))
    return sorted((e, f, v) for e, (f, v) in q.items())


def saldo(T, hoy, edad=400):
    v = [(e, x) for e, f, x in T if f <= hoy]
    return v[-1][1] if v and (dia(hoy) - dia(v[-1][0])).days <= edad else None


FLUJO = {"ebit": ["OperatingIncomeLoss"],
         "antes_imp": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
         "interes": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestAndDebtExpense"],
         "da": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAndAmortization", "DepreciationAmortizationAndOther"],
         "dep": ["Depreciation"], "amo": ["AmortizationOfIntangibleAssets"]}
STOCK = {"caja": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"], "inv": ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
         "lt": ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"], "ltn": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
         "ltc": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"], "dc": ["DebtCurrent"], "st": ["ShortTermBorrowings", "CommercialPaper"],
         "min": ["MinorityInterest"], "pref": ["PreferredStockValue"]}


def flujo(B, k, hoy, fin=None):
    for T in B[k]:
        o = doce_meses(T, hoy)
        if o and (dia(hoy) - dia(o[0])).days <= 300 and (fin is None or o[0] == fin): return o
    return None


def ev_ebitda(B, hoy, precio):
    e = flujo(B, "ebit", hoy)
    if not e:
        a = flujo(B, "antes_imp", hoy); i = a and flujo(B, "interes", hoy, a[0])
        if not a: return None
        e = (a[0], a[1] + (i[1] if i else 0))
    d = flujo(B, "da", hoy, e[0])
    if not d:
        p = flujo(B, "dep", hoy, e[0]); m = flujo(B, "amo", hoy, e[0])
        if not p: return None
        d = (e[0], p[1] + (m[1] if m else 0))
    ac = acciones(B["j"], hoy); s = lambda k: next((v for v in (saldo(T, hoy) for T in B[k]) if v is not None), None); z = lambda k: s(k) or 0
    if not ac or s("caja") is None: return None
    if s("ltn") is not None: deuda = z("ltn") + (z("dc") if s("dc") is not None else z("ltc") + z("st"))
    else: deuda = z("lt") + z("st") if s("lt") is not None else z("dc") + z("st")
    k = float(np.prod([r for f, r in B["sp"] if f > ac[0]] or [1.0]))
    ev = ac[1] * k * precio + deuda + z("min") + z("pref") - z("caja") - z("inv"); eb = e[1] + d[1]
    return ev / eb if eb > 0 and ev > 0 and ev / eb <= 100 else None


def yahoo(t):
    from mesa.datos import gratis
    r = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-')}?period1=1199145600&period2={int(time.time())}&interval=1d&events=split%2Cdiv", headers=gratis._UA_JSON, timeout=40)
    x = r.json()["chart"]["result"][0]; f = lambda ts: datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
    P = {f(ts): (c, a) for ts, c, a in zip(x["timestamp"], x["indicators"]["quote"][0]["close"], x["indicators"]["adjclose"][0]["adjclose"]) if c and a}
    return P, [(f(s["date"]), s["numerator"] / s["denominator"]) for s in ((x.get("events") or {}).get("splits") or {}).values() if s.get("denominator") and s.get("numerator")]


def bajar(t, cik):
    from mesa.agentes.fundamentos import H, hechos
    from mesa.datos import gratis
    o = {"cik": cik}
    try: o["P"], o["sp"] = yahoo(t)
    except Exception as ex: return t, "sin precios " + type(ex).__name__
    if not cik: return t, "sin número SEC"
    try:
        time.sleep(.5); o["sic"] = int(gratis._S.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=H, timeout=40).json().get("sic") or 0)
    except Exception as ex: return t, "sin rubro " + type(ex).__name__
    o["B"] = None; o["nota"] = "financiera"
    if not 6000 <= o["sic"] < 6800:
        try:
            j = hechos(cik); g = j["facts"].get("us-gaap", {}); usd = lambda k: ((g.get(k) or {}).get("units") or {}).get("USD") or []
            o["nota"] = "ok"
            if any(str(x.get("form", "")).startswith(("20-F", "40-F")) for x in usd("Assets")): o["nota"] = "de afuera"
            else:
                B = {k: [T for T in (tabla_sec(usd(n)) for n in ns) if T] for k, ns in FLUJO.items()}; B.update({k: [T for T in (saldos(usd(n)) for n in ns) if T] for k, ns in STOCK.items()})
                B["j"] = {"facts": {"us-gaap": {k: g[k] for k in ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic") if k in g}, "dei": j["facts"].get("dei", {})}, "_acc": {}}
                B["sp"] = o["sp"]; o["B"] = B
        except Exception as ex: o["nota"] = "sin balance " + type(ex).__name__
    return t, o


# ---------- A) comparables ----------
def comparables(D, uni, cal, A, C, tks):
    R = np.random.default_rng(20261230); col = {t: n for n, t in enumerate(tks)}; V = {}
    foto = {}
    for i in range(bisect.bisect_left(cal, "2010-01"), len(cal) - 21, 20):
        x = []
        for t in tks:
            n = col[t]
            if D[t]["B"] is None or not np.isfinite(C[i, n]) or not np.isfinite(A[i + 1, n]): continue
            m = ev_ebitda(D[t]["B"], cal[i], C[i, n])
            if m: x.append((n, D[t]["sic"] // 100, m))
        foto[i] = x
    ms = [m for x in foto.values() for *_, m in x]; dice("COMPARABLES", fechas=len(foto), por_fecha=[min(map(len, foto.values())), max(map(len, foto.values()))], multiplo={p: r2(np.percentile(ms, p)) for p in (5, 20, 50, 80, 95)})
    i0 = min(foto)
    for h in (60, 20):
        filas = defaultdict(list)
        for i, x in foto.items():
            if (i - i0) % h or i + h >= len(cal): continue
            n, g, m = (np.array(v) for v in zip(*x)); f = (A[i + h, n] / A[i + 1, n] - 1) * 100; ok = np.isfinite(f); n, g, m, f = n[ok], g[ok], m[ok], f[ok]
            cu = Counter(g); ok = np.array([cu[a] >= 5 for a in g])
            if ok.sum() < 40: continue
            n, g, m, f = n[ok], g[ok], m[ok], f[ok]
            rel = np.array([m[k] / np.median(m[g == g[k]]) for k in range(len(m))]); ex = np.array([f[k] - (f[g == g[k]].sum() - f[k]) / (cu[g[k]] - 1) for k in range(len(m))])
            for nom, U in uni.items():
                w = np.array([tks[a] in U for a in n])
                if w.sum() < 25: continue
                lo, hi = np.quantile(rel[w], [.2, .8]); y = cal[i][:4]
                for k, q in (("BARATA", w & (rel <= lo)), ("CARA", w & (rel >= hi)), ("testigo_azar", w & (R.random(len(w)) < .2)), ("testigo_tramposa", w & (ex >= np.quantile(ex[w], .8)))):
                    if q.any(): filas[nom, k].append((y, ex[q].mean(), np.median(ex[q]), q.sum(), f[q].mean(), (ex[q] > 0).mean() * 100, rel[q].mean()))
        for (nom, k), d in filas.items():
            y = np.array([a[0] for a in d]); z = np.array([a[1:] for a in d], float); q = rango(z[:, 0], y, R); mi = y < "2018"
            pasa = bool(q[1] < 0) if k == "CARA" else bool(q[0] > 0 and z[:, 0].mean() > 1.2)
            if not k.startswith("testigo"): V[f"{k}_{h}", nom] = pasa
            dice(nom, prueba=k, plazo=h, fechas=len(d), casos=int(z[:, 2].sum()), rinde=r2(z[:, 3].mean()), contra_su_rubro=r2(z[:, 0].mean()), rango=q, mediana=r2(z[:, 1].mean()), le_ganan_al_rubro_pct=r2(np.average(z[:, 4], weights=z[:, 2])),
                 multiplo_contra_rubro=r2(z[:, 5].mean()), hasta_2017_y_desde_2018=[r2(z[mi, 0].mean()), r2(z[~mi, 0].mean())], por_anio={a: r2(z[y == a, 0].mean()) for a in np.unique(y)} if h == 60 and k in ("BARATA", "CARA") else None, pasa=pasa)
    return V


# ---------- B) pares ----------
def ajuste(a, b):
    be = np.cov(a, b)[0, 1] / b.var(ddof=1); al = a.mean() - be * b.mean()
    return al, be, a - al - be * b


def filtros(la, lb, pa, pb):
    """(alfa, beta, desvío, límite) o el motivo del rechazo. la, lb: 250 ruedas; pa, pb: las 250 anteriores."""
    from statsmodels.tsa.stattools import coint
    al, be, e = ajuste(la, lb); b0 = ajuste(pa, pb)[1]
    if be <= 0 or b0 <= 0 or abs(be / b0 - 1) > .25: return "beta"
    fi = (e[1:] @ e[:-1]) / (e[:-1] @ e[:-1])
    if not 0 < fi < 1: return "media vida"
    mv = np.log(.5) / np.log(fi)
    if not 2 <= mv <= 20: return "media vida"
    if max(coint(la, lb)[0], coint(lb, la)[0]) > -3.4: return "gemelos falsos"
    return al, be, e.std(), int(np.ceil(3 * mv))


def operar(L, a, b, i, fin, al, be, sd, lim):
    """Operaciones que se abren en las ruedas (i, fin]. Devuelve (entra, sale, comprado, vendido, plata en el comprado / vendido, motivo)."""
    z = (L[:, a] - al - be * L[:, b]) / sd; out = []; t = i + 1; espera = 0
    while t <= fin and t + 1 < len(L):
        if not np.isfinite(z[t]): break
        if espera and np.sign(z[t]) != espera: espera = 0
        if espera or not 2 <= abs(z[t]) <= 3: t += 1; continue
        s = np.sign(z[t]); k = t + 1; mot = "tiempo"
        while k + 1 < len(L) and k - t < lim:
            if not np.isfinite(z[k]): mot = "sin datos"; break
            if np.sign(z[k]) != s: mot = "cerró"; break
            if abs(z[k]) >= 3.5: mot = "corte"; break
            k += 1
        sale = min(k + 1, len(L) - 1)
        if sale <= t + 1 or not np.isfinite(L[[t + 1, sale]][:, [a, b]]).all(): break
        out.append((t + 1, sale, b if s > 0 else a, a if s > 0 else b, be if s > 0 else 1 / be, mot))
        if mot == "corte" or np.sign(z[min(sale, len(z) - 1)]) == s: espera = s
        t = sale
    return out


def pares(nom, L, grupo, ident, cal, V, fijos=None):
    R = np.random.default_rng(7); T = defaultdict(list); rech = Counter(); lin = np.exp(L); quien = Counter()
    for i in range(500, len(L) - 2, 60):
        fin = min(i + 60, len(L) - 2); W = L[i - 499:i + 1]; ok = np.isfinite(W).all(0); cand = []
        if fijos: cand = [(0, a, b) for a, b in fijos if ok[a] and ok[b]]
        else:
            for g in set(grupo):
                ns = [n for n in np.flatnonzero(ok) if grupo[n] == g]
                if len(ns) < 2: continue
                N = np.exp(W[250:, ns] - W[250, ns])
                for p in range(len(ns)):
                    d = ((N[:, p + 1:] - N[:, [p]]) ** 2).sum(0)
                    cand += [(d[q], ns[p], ns[p + 1 + q]) for q in range(len(d)) if ident[ns[p]] != ident[ns[p + 1 + q]]]
            cand.sort()
        for r, (d, a, b) in enumerate(cand[:200]):
            f = filtros(W[250:, a], W[250:, b], W[:250, a], W[:250, b])
            if not isinstance(f, str): rech["pasa"] += 1; quien[r < 20] += 1
            else: rech[f] += 1
            al, be, e = ajuste(W[250:, a], W[250:, b])
            sin = operar(L, a, b, i, fin, al, be, e.std(), 20) if be > 0 and r < 20 else []
            con = operar(L, a, b, i, fin, *f) if not isinstance(f, str) else []
            for k, xs in (("LITERAL", con if r < 20 else []), ("AMPLIA", con), ("sin_filtros", sin)):
                for en, sa, c, v, w, mot in xs:
                    otros = [n for n in range(L.shape[1]) if grupo[n] == grupo[c] and n not in (c, v) and np.isfinite(L[en, n]) and np.isfinite(L[sa, n])]
                    if not otros: otros = [v]
                    rc, rv = (lin[sa, c] / lin[en, c] - 1) * 100, (lin[sa, v] / lin[en, v] - 1) * 100
                    T[k].append((cal[en][:4], rc, rc - (lin[sa][otros] / lin[en][otros] - 1).mean() * 100, (w * rc - rv) / ((1 + w) / 2), sa - en, mot))
    dice(nom, pares_mirados=dict(rech), pasaron_entre_los_20=quien[True])
    for k, xs in T.items():
        y = np.array([x[0] for x in xs]); z = np.array([x[1:5] for x in xs], float); mi = y < "2018"
        for m, v in (("SOLO_COMPRA", z[:, 1] - 1.2), ("LARGO_CORTO", z[:, 2] - 2.4), ("largo_corto_0,28", z[:, 2] - .28), ("solo_compra_sin_comision", z[:, 1])):
            q = rango(v, y, R) if len(np.unique(y)) > 1 else [None, None]; pasa = bool(q[0] is not None and q[0] > 0 and len(v) >= 100)
            if k != "sin_filtros" and m.isupper() and not fijos: V[f"PARES_{k}_{m}", nom] = pasa
            dice(nom, prueba=f"PARES {k} {m}", operaciones=len(v), neto=r2(v.mean()), rango=q, mediana=r2(np.median(v)), ganan_pct=r2((v > 0).mean() * 100), peor_5pct=r2(np.percentile(v, 5)), ruedas=r2(z[:, 3].mean()),
                 rinde_solo_la_compra=r2(z[:, 0].mean()), salidas=dict(Counter(x[5] for x in xs)), hasta_2017_y_desde_2018=[r2(v[w].mean()) if w.any() else None for w in (mi, ~mi)], pasa=pasa)


def main():
    import probar_permutacion as PP
    from mesa.agentes.fundamentos import _ciks
    from mesa.datos import gratis
    ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); cik = _ciks()
    spy = yahoo("SPY")[0]; cal = sorted(spy)
    if len(cal) < 4000: raise SystemExit("Yahoo no dio velas diarias largas")
    with ThreadPoolExecutor(3) as ex: res = dict(ex.map(lambda t: bajar(t, cik.get(t.replace(".", "-"))), ced + otras))
    D = {t: x for t, x in res.items() if not isinstance(x, str) and x["sic"]}
    for nom, u in (("CEDEARS", ced), ("SP", otras)): dice(nom, pedidas=len(u), con_precio_y_rubro=sum(t in D for t in u), con_balance=sum(t in D and D[t]["B"] is not None for t in u), notas=dict(Counter(res[t] if isinstance(res[t], str) else res[t]["nota"] for t in u)))
    tks = sorted(D); C = np.array([[D[t]["P"].get(d, (np.nan,))[0] for t in tks] for d in cal]); A = np.array([[D[t]["P"].get(d, (0, np.nan))[1] for t in tks] for d in cal])
    ult = len(cal) - 1
    for t in ("AAPL", "KO", "PEP", "XOM", "CVX", "WMT", "HD", "CAT", "DHI"):  # control a ojo
        if t in D and D[t]["B"]: print("@@ control EV/EBITDA", t, ev_ebitda(D[t]["B"], cal[ult], C[ult, tks.index(t)]), flush=True)
    uni = {"CEDEARS": set(ced), "SP": set(otras)}; V = {}
    try: V.update(comparables(D, uni, cal, A, C, tks))
    except Exception as ex: print("@@ COMPARABLES falló", type(ex).__name__, ex, flush=True)
    with np.errstate(all="ignore"): L = np.log(A)
    for nom, U in uni.items():
        ns = [n for n, t in enumerate(tks) if t in U]
        try: pares(nom, L[:, ns], [D[tks[n]]["sic"] // 100 for n in ns], [D[tks[n]]["cik"] for n in ns], cal, V)
        except Exception as ex: print("@@ PARES falló", nom, type(ex).__name__, ex, flush=True)
    try:
        ar = ["GGAL", "BMA", "BBAR", "SUPV", "YPF", "PAM", "CEPU", "EDN", "TGS"]; Pa = {t: yahoo(t)[0] for t in ar}; La = np.log(np.array([[Pa[t].get(d, (0, np.nan))[1] for t in ar] for d in cal]))
        g = [0] * 4 + [1] * 5; pares("ARG_EN_NY", La, g, ar, cal, V, [(a, b) for a in range(9) for b in range(a + 1, 9) if g[a] == g[b]])
    except Exception as ex: print("@@ ARG falló", type(ex).__name__, ex, flush=True)
    k = sorted({a for a, _ in V}); dice("VARA", **{a: {"CEDEARS": V.get((a, "CEDEARS")), "SP": V.get((a, "SP")), "SIRVE": bool(V.get((a, "CEDEARS")) and V.get((a, "SP")))} for a in k})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
