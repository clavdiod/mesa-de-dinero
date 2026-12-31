"""31/12/2026 (Clau, por la herramienta de balances de @RyshabTalks: 30 de sus 100 puntos son "aceleración"): ¿conviene comprar cuando las ventas se aceleran?
SOLO PRUEBA, fuentes públicas (SEC, Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
Ventas de cada trimestre con la primera cifra publicada (el cuarto = año menos nueve meses). Crecimiento = contra el mismo trimestre del año anterior.
Aceleración = crecimiento de este trimestre menos el del anterior, en puntos.
  ACELERA = crece 10% o más y acelera 5 puntos o más (principal).  CRECE_IGUAL = crece 10% o más y acelera menos de 5.  FRENA = desacelera 5 puntos o más.
  ACELERA_2 = acelera dos trimestres seguidos y crece 10% o más.  ACELERA_Y_MARGEN = ACELERA y además sube el margen operativo contra un año antes.
Una compra por balance: cierre de la rueda siguiente a la presentación en la SEC (10-Q o 10-K), 60 ruedas, con dividendos, 1,2%. Informa 20 y 120.
Medida: ganancia de la compra menos el promedio de los papeles del examen en esas mismas ruedas. Rango 95% sorteando semestres enteros.
Control de "empresas que hoy sabemos que ganaron": a cada compra se le resta el promedio de TODOS los balances de esa misma empresa.
Exámenes: CEDEARs desde 2016 y S&P 500 fuera de CEDEARs desde 2011.
VARA: PASA = ACELERA a 60 ruedas, en los dos exámenes, neto contra el grupo con rango sobre cero Y contra los otros balances de la misma empresa mayor que cero.
Límites: solo empresas de EE.UU. que hoy existen; la presentación en la SEC sale el mismo día o días después del anuncio; no mide lo que se dijo en la charla,
ni las proyecciones de la empresa, ni la sorpresa contra los analistas (no hay historia gratis)."""
import bisect, csv, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
VE = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet")
OP = ("OperatingIncomeLoss",)
r2 = lambda v: round(float(v), 2)
D = date.fromisoformat


def trimestres(hechos, etiquetas):
    """{fin: (valor, publicado)} por trimestre, primera cifra publicada; junta etiquetas (las empresas cambiaron de nombre la cuenta)."""
    out = {}
    for e in etiquetas:
        x = {}
        for h in hechos.get(e) or []:
            if h.get("start") and str(h.get("form", "")).startswith(("10-Q", "10-K")):
                k = (h["start"], h["end"])
                if k not in x or h["filed"] < x[k][1]: x[k] = (float(h["val"]), h["filed"])
        q = {f: v for (s, f), v in x.items() if 80 <= (D(f) - D(s)).days <= 100}
        for (s, f), (v, p) in x.items():  # cuarto trimestre
            if 350 <= (D(f) - D(s)).days <= 380 and f not in q:
                n = [(w, g) for (s2, g), w in x.items() if s2 == s and 260 <= (D(g) - D(s)).days <= 285]
                if n: q[f] = (v - n[0][0][0], p)
        for f, v in q.items():
            if f not in out: out[f] = v
    return out


def cerca(q, f, dias):
    t = D(f) - timedelta(days=dias); c = [k for k in q if abs((D(k) - t).days) <= 12]
    return min(c, key=lambda k: abs((D(k) - t).days)) if c else None


def balances(ve, op):
    """[(publicado, crecimiento %, aceleración, aceleración anterior, cambio de margen)]"""
    cr = {}
    for f, (v, p) in ve.items():
        a = cerca(ve, f, 365)
        if a and ve[a][0] > 1e6 and v > 0: cr[f] = (v / ve[a][0] - 1) * 100
    out = []
    for f in cr:
        b = cerca(cr, f, 91); c = cerca(cr, b, 91) if b else None; a = cerca(ve, f, 365); p = ve[f][1]
        if not b or (D(p) - D(f)).days > 120 or ve[b][1] > p: continue
        m = op[f][0] / ve[f][0] - op[a][0] / ve[a][0] if f in op and a in op else None
        out.append((p, cr[f], cr[f] - cr[b], cr[b] - cr[c] if c else None, m))
    return sorted(out)


def marcas(g, a, a0, m):
    return {"ACELERA": g >= 10 and a >= 5, "CRECE_IGUAL": g >= 10 and a < 5, "FRENA": a <= -5, "ACELERA_2": g >= 10 and a > 0 and a0 is not None and a0 > 0,
            "ACELERA_Y_MARGEN": g >= 10 and a >= 5 and m is not None and m > 0, "todos": True}


def bajar(t, cik):
    from mesa.agentes.fundamentos import H, hechos
    from mesa.datos import gratis
    try:
        time.sleep(.5); sic = int(gratis._S.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=H, timeout=40).json().get("sic") or 0)
        if 6000 <= sic < 6800: return t, "financiera"
        g = hechos(cik)["facts"].get("us-gaap", {}); u = {k: ((g.get(k) or {}).get("units") or {}).get("USD") or [] for k in VE + OP}
        b = balances(trimestres(u, VE), trimestres(u, OP))
        if len(b) < 8: return t, "sin trimestres"
        x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-')}?period1=1262304000&period2={int(time.time())}&interval=1d&events=split%2Cdiv", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
        return t, (b, {datetime.fromtimestamp(ts, timezone.utc).date().isoformat(): a for ts, a in zip(x["timestamp"], x["indicators"]["adjclose"][0]["adjclose"]) if a})
    except Exception as ex: return t, "error " + type(ex).__name__


def rango(x, s, R, n=4000):
    u, z = np.unique(s, return_inverse=True); a, c = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (n, len(u)))
    return [r2(q) for q in np.percentile(a[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def medir(nom, datos, cal, desde):
    R = np.random.default_rng(20261231); tks = sorted(datos); A = np.array([[datos[t][1].get(f, np.nan) for t in tks] for f in cal])
    with np.errstate(all="ignore"): v = A[1:] / A[:-1] - 1
    I = np.concatenate([[0], np.log1p(np.nan_to_num(np.nanmean(np.clip(v, -.6, .6), axis=1))).cumsum()]); I = np.exp(I); out = {}
    for h in (60, 20, 120):
        F = []
        for j, t in enumerate(tks):
            for p, g, a, a0, m in datos[t][0]:
                i = bisect.bisect_right(cal, p)
                if p < desde or i + h >= len(cal) or not (np.isfinite(A[i, j]) and np.isfinite(A[i + h, j])): continue
                r = (A[i + h, j] / A[i, j] - 1) * 100; F.append((j, i, r, r - (I[i + h] / I[i] - 1) * 100, marcas(g, a, a0, m)))
        J, x, neto = np.array([f[0] for f in F]), np.array([f[3] for f in F]), np.array([f[2] for f in F]) - 1.2
        s = np.array([int(cal[f[1]][:4]) * 2 + (int(cal[f[1]][5:7]) > 6) for f in F]); prop = x - (np.bincount(J, x) / np.maximum(np.bincount(J), 1))[J]
        for k in ("ACELERA", "CRECE_IGUAL", "FRENA", "ACELERA_2", "ACELERA_Y_MARGEN", "todos"):
            q = np.array([f[4][k] for f in F])
            if q.sum() < 40: continue
            e = x[q] - (1.2 if k not in ("FRENA", "todos") else 0)
            o = {"compras": int(q.sum()), "empresas": len(set(J[q])), "gana_neto": r2(neto[q].mean()), "suben_pct": r2((neto[q] > 0).mean() * 100), "contra_grupo": r2(e.mean()), "rango95": rango(e, s[q], R),
                 "mediana_contra_grupo": r2(np.median(e)), "contra_otros_balances_suyos": r2(prop[q].mean()), "rango95_suyos": rango(prop[q], s[q], R), "por_mitades": [r2(e[s[q] <= np.median(s)].mean()), r2(e[s[q] > np.median(s)].mean())]}
            out[h, k] = o; print("@@", nom, h, k, json.dumps(o), flush=True)
    a = out.get((60, "ACELERA"), {}); return bool(a and a["rango95"][0] > 0 and a["contra_otros_balances_suyos"] > 0)


def main():
    import probar_permutacion as PP
    from collections import Counter
    from mesa.agentes.fundamentos import _ciks
    from mesa.datos import gratis
    ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); ck = _ciks(); V = {}
    cal = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2010-01"]
    if len(cal) < 4000: raise SystemExit("Yahoo no dio velas diarias largas")
    for nom, u, des in (("CEDEARS", ced, "2016-01"), ("SP500", otras, "2011-01")):
        with ThreadPoolExecutor(4) as ex: r = list(ex.map(lambda t: bajar(t, ck[t]), [t for t in u if t in ck]))
        d = {t: x for t, x in r if isinstance(x, tuple)}; print("@@", nom, "empresas", len(d), Counter(x for _, x in r if isinstance(x, str)).most_common(5), flush=True); V[nom] = medir(nom, d, cal, des)
    print("@@ VARA", V, "PASA", all(V.values()))


if __name__ == "__main__": main()
