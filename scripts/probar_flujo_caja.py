"""27/12/2026 (pedido de Clau, por un tweet sobre "The Alchemy of Multibagger Stocks", de A. Yartseva): ¿rinden más las empresas con más caja por precio?
SOLO PRUEBA, solo fuentes públicas (SEC, Yahoo, data912, lista del S&P 500, base de Kenneth French): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.
El trabajo solo mira acciones que ya se habían multiplicado por 10. Acá entran TODAS las que tienen datos, hayan ganado o no.

Definido ANTES de mirar resultados; no se ajusta.
CAJA = flujo de caja libre de 12 meses (caja de la operación menos inversión en equipos) / valor de la empresa en la bolsa. Solo con lo publicado hasta ese día,
  con la primera cifra que se publicó. Sin bancos, seguros ni inmobiliarias (su caja no se lee igual) y sin las que presentan 20-F/40-F.
RANGO = (precio - mínimo de 12 meses) / (máximo - mínimo de 12 meses).
Cada 63 ruedas, desde 2010, se ordenan todas las empresas del grupo. Compra al cierre del día siguiente, con dividendos.
  CAJA_ALTA: el 20% con más caja por precio, contra todas las demás de ese día.
  CAJA_ALTA_Y_LEJOS: ese 20%, si además RANGO es 50% o menos, contra todas las demás de ese día.
  Informan: el 20% con menos caja; RANGO 50% o menos solo; CAJA_ALTA con RANGO de más de 50%.
Plazo principal 252 ruedas (12 meses); 63 y 126 informan. Cada fecha pesa igual (promedio del grupo menos promedio de las demás).
Vara: sirve si en los DOS exámenes (CEDEARs; S&P 500 fuera de CEDEARs) el rango 97,5% (son 2 pruebas), sorteando años enteros, queda arriba de cero
  y la diferencia promedio supera 1,2 puntos (la comisión). Testigos: azar no pasa; tramposa (mira el futuro) sí.
FRENCH (referencia, no decide): 20% con más caja contable (ganancia + amortizaciones, NO caja libre) por precio contra todo el mercado de EE.UU., desde 1951,
  con las empresas que desaparecieron incluidas.
Límites: solo empresas que hoy existen y hoy están en esas listas (las que quebraron no están); 12 meses cada 63 ruedas se pisan entre sí.
"""
import bisect, csv, io, json, os, re, sys, time, zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
r2 = lambda v: round(float(v), 2)
dia = date.fromisoformat


def tabla_sec(xs):
    """[(publicado, desde, hasta, valor)] con la primera publicación de cada período."""
    q = {}
    for x in xs or []:
        if x.get("start") and x.get("end") and x.get("filed"):
            k = (x["start"], x["end"]); q[k] = min(q.get(k, (x["filed"], x["val"])), (x["filed"], x["val"]))
    return sorted((f, a, b, v) for (a, b), (f, v) in q.items())


def doce_meses(T, hoy):
    """(hasta, suma de 12 meses) con lo publicado hasta `hoy`. Año completo, o año anterior + lo que va - lo mismo del año anterior."""
    T = [t for t in T if t[0] <= hoy]
    if not T: return None
    largo = lambda t: (dia(t[2]) - dia(t[1])).days
    for fin in sorted({t[2] for t in T}, reverse=True)[:3]:
        de = max((t for t in T if t[2] == fin), key=largo); n = largo(de)
        if 350 <= n <= 380: return fin, de[3]
        if n > 380: continue
        fy = [t for t in T if 350 <= largo(t) <= 380 and abs((dia(de[1]) - dia(t[2])).days - 1) <= 7]
        an = [t for t in T if abs(largo(t) - n) <= 10 and abs((dia(fin) - dia(t[2])).days - 365) <= 10]
        if fy and an: return fin, fy[-1][3] + de[3] - an[-1][3]
    return None


def acciones(j, hoy):
    """(publicado, acciones) más nuevas a esa fecha: promedio diluido del último período; si no hay, las de la tapa del balance."""
    g = j["facts"].get("us-gaap", {}); u = lambda k: ((g.get(k) or {}).get("units") or {}).get("shares") or []
    for k in ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"):
        T = [t for t in j["_acc"].setdefault(k, tabla_sec(u(k))) if t[0] <= hoy]
        if T:
            t = max(T, key=lambda t: (t[2], t[1]))
            if t[3] > 0 and (dia(hoy) - dia(t[2])).days < 400: return t[0], t[3]
    T = [x for x in ((j["facts"].get("dei", {}).get("EntityCommonStockSharesOutstanding") or {}).get("units") or {}).get("shares") or [] if x.get("filed", "9") <= hoy and x["val"] > 0]
    return (lambda x: (x["filed"], x["val"]))(max(T, key=lambda x: x["end"])) if T else None


def caja_precio(j, oc, cx, sp, hoy, precio):
    """Caja libre de 12 meses / valor en bolsa. `precio` ya viene ajustado por desdoblamientos (Yahoo); las acciones de la SEC, no."""
    o = doce_meses(oc, hoy)
    if not o or (dia(hoy) - dia(o[0])).days > 300: return None
    c = doce_meses(cx, hoy); a = acciones(j, hoy)
    if not c or c[0] != o[0] or not a: return None
    k = float(np.prod([r for f, r in sp if f > a[0]] or [1.0])); y = (o[1] - c[1]) / (a[1] * k * precio)
    return y if abs(y) < .5 else None


def bajar(t, cik):
    from mesa.agentes.fundamentos import H, hechos
    from mesa.datos import gratis
    try:
        time.sleep(.5); s = gratis._S.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=H, timeout=40).json(); sic = int(s.get("sic") or 0)
        if 6000 <= sic < 6800: return t, "financiera"
        j = hechos(cik); g = j["facts"].get("us-gaap", {}); j["_acc"] = {}
        usd = lambda k: ((g.get(k) or {}).get("units") or {}).get("USD") or []
        if any(str(x.get("form", "")).startswith(("20-F", "40-F")) for x in usd("Assets")): return t, "de afuera"
        oc = tabla_sec(usd("NetCashProvidedByUsedInOperatingActivities") + usd("NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"))
        cx = tabla_sec(usd("PaymentsToAcquirePropertyPlantAndEquipment") + usd("PaymentsToAcquireProductiveAssets"))
        if not oc or not cx: return t, "sin caja o inversión"
        r = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-')}?period1=1199145600&period2={int(time.time())}&interval=1d&events=split%2Cdiv", headers=gratis._UA_JSON, timeout=40)
        x = r.json()["chart"]["result"][0]; f = lambda ts: datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
        q = x["indicators"]["quote"][0]["close"]; ad = x["indicators"]["adjclose"][0]["adjclose"]
        P = {f(ts): (c, a) for ts, c, a in zip(x["timestamp"], q, ad) if c and a}
        sp = [(f(s_["date"]), s_["numerator"] / s_["denominator"]) for s_ in ((x.get("events") or {}).get("splits") or {}).values() if s_.get("denominator") and s_.get("numerator")]
        j = {"facts": {"us-gaap": {k: g[k] for k in ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic") if k in g}, "dei": j["facts"].get("dei", {})}, "_acc": {}}
        return t, (j, oc, cx, sp, P)
    except Exception as ex:
        return t, "error " + type(ex).__name__


def foto(datos, cal, idx):
    """Por fecha: [(papel, caja/precio, rango, {plazo: rinde %})]."""
    out = {i: [] for i in idx}
    for t, (j, oc, cx, sp, P) in datos.items():
        C = np.array([P[d][0] if d in P else np.nan for d in cal]); A = np.array([P[d][1] if d in P else np.nan for d in cal])
        for i in idx:
            w = C[i - 251:i + 1]
            if not np.isfinite(C[i]) or not np.isfinite(A[i + 1]) or np.isfinite(w).sum() < 240: continue
            y = caja_precio(j, oc, cx, sp, cal[i], C[i])
            if y is None: continue
            lo, hi = np.nanmin(w), np.nanmax(w)
            out[i].append((t, y, (C[i] - lo) / (hi - lo) if hi > lo else .5, {h: (A[i + h] / A[i + 1] - 1) * 100 for h in (63, 126, 252) if i + h < len(cal) and np.isfinite(A[i + h])}))
    return out


def rango(x, g, R, a=97.5):
    u, inv = np.unique(g, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def medir(nom, F, cal, spy):
    R = np.random.default_rng(20261227); v = {}; dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
    F = {i: x for i, x in F.items() if len(x) >= 40}
    ys = [y for x in F.values() for _, y, _, _ in x]
    dice(fechas=len(F), desde=cal[min(F)], hasta=cal[max(F)], papeles=len({t for x in F.values() for t, *_ in x}), por_fecha=[min(map(len, F.values())), max(map(len, F.values()))],
         caja_precio_pct={p: r2(np.percentile(ys, p) * 100) for p in (5, 20, 50, 80, 95)})
    def grupos(x, h):
        y, g = np.array([a[1] for a in x]), np.array([a[2] for a in x]); f = np.array([a[3][h] for a in x]); alta = y >= np.quantile(y, .8)
        return f, {"CAJA_ALTA": alta, "CAJA_ALTA_Y_LEJOS": alta & (g <= .5), "caja_baja": y <= np.quantile(y, .2), "lejos_del_maximo": g <= .5, "caja_alta_cerca_del_maximo": alta & (g > .5),
                   "testigo_azar": R.random(len(x)) < .2, "testigo_tramposa": f >= np.quantile(f, .7)}
    for h in (252, 63, 126):
        D = {}
        for i, x in F.items():
            x = [a for a in x if h in a[3]]
            if len(x) < 40: continue
            f, G = grupos(x, h); s = (spy[i + h] / spy[i + 1] - 1) * 100
            for k, m in G.items():
                if m.sum() >= 3 and (~m).sum() >= 3: D.setdefault(k, []).append((i, f[m].mean(), f[~m].mean(), np.median(f[m]), np.median(f[~m]), (f[m] > s).mean() * 100, m.sum(), s, (f[~m] > s).mean() * 100))
        for k, d in D.items():
            d = np.array(d, float); a = np.array([int(cal[int(i)][:4]) for i in d[:, 0]]); x = d[:, 1] - d[:, 2]; m = d[:, 3] - d[:, 4]; q = rango(x, a, R); mi = a < 2018
            o = dict(prueba=k, plazo=h, principal=h == 252 and k.startswith("CAJA"), fechas=len(d), casos=int(d[:, 6].sum()), rinde=r2(d[:, 1].mean()), las_demas=r2(d[:, 2].mean()), diferencia=r2(x.mean()), rango97_5=q,
                     mediana_dif=r2(m.mean()), mediana_rango97_5=rango(m, a, R), gana_al_SPY_pct=[r2(d[:, 5].mean()), r2(d[:, 8].mean())], SPY=r2(d[:, 7].mean()), fechas_a_favor_pct=r2((x > 0).mean() * 100),
                     hasta_2017_y_desde_2018=[r2(x[w].mean()) if w.any() else None for w in (mi, ~mi)], por_anio={int(y): r2(x[a == y].mean()) for y in np.unique(a)} if h == 252 and k.startswith("CAJA") else None,
                     pasa=bool(q[0] > 0 and x.mean() > 1.2))
            dice(**o)
            if h == 252 and (k.startswith("CAJA") or k.startswith("testigo")): v[k] = o["pasa"]
    return v


def french():
    from mesa.datos import gratis
    def baja(n):
        z = zipfile.ZipFile(io.BytesIO(gratis._S.get(f"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{n}_CSV.zip", headers=gratis._UA, timeout=90).content)); return z.read(z.namelist()[0]).decode("latin-1").splitlines()
    def tabla(ls, titulo):
        k = next(n for n, l in enumerate(ls) if titulo.lower() in l.lower()) if titulo else 0
        while not re.match(r"^\s*\d{6}\s*,", ls[k]): k += 1
        cols = [c.strip() for c in ls[k - 1].split(",")][1:]; out = {}
        while k < len(ls) and re.match(r"^\s*\d{6}\s*,", ls[k]): p = ls[k].split(","); out[p[0].strip()] = [float(x) for x in p[1:]]; k += 1
        return cols, out
    cf, ff = tabla(baja("F-F_Research_Data_Factors"), None); mk = {a: v[0] + v[cf.index("RF")] for a, v in ff.items()}; ls = baja("Portfolios_Formed_on_CF-P"); R = np.random.default_rng(3)
    for t in ("Value Weight", "Equal Weight"):
        cols, vw = tabla(ls, t)
        for c in ("Hi 20", "Lo 20"):
            for a, b in (("195107", "202612"), ("195107", "200312"), ("200401", "202612"), ("201001", "202612")):
                me = [m for m in sorted(set(vw) & set(mk)) if a <= m <= b and vw[m][cols.index(c)] > -99]; x = np.array([vw[m][cols.index(c)] for m in me]); M = np.array([mk[m] for m in me]); an = lambda z: (np.exp(np.log1p(z / 100).mean() * 12) - 1) * 100
                print("@@ FRENCH", json.dumps({"pesos": t, "grupo": c, "desde": me[0], "hasta": me[-1], "por_anio": r2(an(x)), "mercado": r2(an(M)), "diferencia_simple_anual": r2((x - M).mean() * 12), "rango95_anual": [r2(z * 12) for z in rango(x - M, np.array([m[:4] for m in me]), R, 95)]}), flush=True)


def main():
    import probar_permutacion as PP
    from mesa.agentes.fundamentos import _ciks
    from mesa.datos import gratis
    ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); cik = _ciks()
    S = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2008-01"]; cal = [x["fecha"] for x in S]
    if len(cal) < 4000: raise SystemExit("Yahoo no dio velas diarias largas")
    r = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=1199145600&period2={int(time.time())}&interval=1d&events=div", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
    ad = {datetime.fromtimestamp(t, timezone.utc).date().isoformat(): a for t, a in zip(r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]) if a}; cal = [d for d in cal if d in ad]; spy = np.array([ad[d] for d in cal])
    idx = list(range(bisect.bisect_left(cal, "2010-01"), len(cal) - 64, 63)); V = []
    for nom, u in (("EXAMEN_CEDEARS", ced), ("EXAMEN_SP", otras)):
        ck = {t: cik.get(t.replace(".", "-")) for t in u}
        with ThreadPoolExecutor(3) as ex: res = dict(ex.map(lambda t: bajar(t, ck[t]), [t for t in u if ck[t]]))
        print("@@", nom, "pedidas", len(u), "sin número SEC", sum(not c for c in ck.values()), "descartes", json.dumps(Counter(x for x in res.values() if isinstance(x, str)), ensure_ascii=False), flush=True)
        D = {t: x for t, x in res.items() if not isinstance(x, str)}
        for t in ("AAPL", "KO", "XOM", "VST", "DHI"):  # control a ojo: caja por precio de hoy
            if t in D: y = caja_precio(*D[t][:4], cal[-1], D[t][4][max(D[t][4])][0]); print("@@ control", t, None if y is None else r2(y * 100), doce_meses(D[t][1], cal[-1]), doce_meses(D[t][2], cal[-1]), flush=True)
        V.append(medir(nom, foto(D, cal, idx), cal, spy))
    print("@@ VARA", json.dumps({k: [x.get(k) for x in V] for k in V[0]}), flush=True)
    try: french()
    except Exception as ex: print("@@ FRENCH falló", type(ex).__name__, ex)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
