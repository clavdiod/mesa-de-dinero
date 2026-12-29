"""29/12/2026 (pedido de Clau, por un post de @MakarovsRD, "Makarov Terminal"): ¿las cuatro banderas del balance anual le sirven a la mesa?
SOLO PRUEBA, solo fuentes públicas (SEC, Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Umbrales de "Alerta": los del autor, tal cual.
  CAJA_FLOJA: caja libre de 12 meses (operación menos inversión en equipos) menor al 70% de la ganancia. Solo empresas con ganancia.
  CAPEX_ALTO: inversión en equipos de 25% o más de las ventas.
  DILUYE: acciones diluidas más de 2% arriba de las de 4 años antes (corregido por desdoblamientos).
  MARGEN_CAE: margen operativo 3 puntos o más abajo del de un año antes.
  DOS_O_MAS: dos o más de las anteriores (con al menos 3 medidas).
Diferencia con el autor: últimos 12 meses y no solo el año fiscal; solo lo publicado hasta cada fecha, con la primera cifra. Sin financieras ni las de afuera.
Cada 63 ruedas desde 2010, compra al cierre del día siguiente, con dividendos. Con bandera contra sin bandera, cada fecha pesa igual.
VARA 1 (precio, 252 ruedas): sirve para frenar compras si en los DOS exámenes (CEDEARs; S&P 500 fuera de CEDEARs) el rango 99% (son 5 pruebas), sorteando años,
  queda debajo de cero y la diferencia es peor que -1,2 puntos. Plazos de 21 y 63 ruedas: informan.
VARA 2 (aviso, como el chequeo de trampa): sirve para informar si en los DOS exámenes, entre las empresas con ganancia, la ganancia cae a la mitad o peor al año
  siguiente al menos 5 puntos más seguido con bandera, con el rango 99% arriba de cero, Y lo mismo entre las que el chequeo de trampa de la mesa NO marca
  (o sea: agrega algo que hoy no se ve).
Testigos: azar no pasa; tramposa (mira el futuro) sí.
Límites: solo empresas que hoy existen y están en esas listas; los 12 meses se pisan entre fechas.
"""
import bisect, csv, io, json, os, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_flujo_caja import acciones, dia, doce_meses, r2, rango, tabla_sec

PRINC = ("CAJA_FLOJA", "CAPEX_ALTO", "DILUYE", "MARGEN_CAE", "DOS_O_MAS")
NI = ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic")
OC = ("NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations")
CX = ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")
VE = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet")
OP = ("OperatingIncomeLoss",)
AC = ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic")
mas = lambda f, n: (dia(f) + timedelta(days=n)).isoformat()


def en(Ts, hoy, fin):
    """12 meses que terminan en `fin` (±8 días) con lo publicado hasta `hoy`; prueba las etiquetas en orden."""
    for T in Ts:
        x = doce_meses([t for t in T if t[2] <= mas(fin, 8)], hoy)
        if x and abs((dia(x[0]) - dia(fin)).days) <= 8: return x[1]
    return None


def senales(d, hoy):
    """Banderas de una empresa con lo publicado hasta `hoy`. True/False/None (no se puede medir)."""
    xs = [x for x in (doce_meses(T, hoy) for T in d["ni"]) if x]
    if not xs: return None
    fin = max(x[0] for x in xs); ni = next(x[1] for x in xs if x[0] == fin)
    if (dia(hoy) - dia(fin)).days > 300: return None
    o, c, v, p = (en(d[k], hoy, fin) for k in ("oc", "cx", "ve", "op")); ant = mas(fin, -365); v1, p1 = en(d["ve"], hoy, ant), en(d["op"], hoy, ant)
    s = {"CAJA_FLOJA": (o - c) / ni < .7 if ni > 0 and o is not None and c is not None else None,
         "CAPEX_ALTO": c / v >= .25 if c is not None and v and v > 0 else None,
         "MARGEN_CAE": p / v - p1 / v1 <= -.03 if None not in (p, v, p1, v1) and v > 0 and v1 > 0 else None, "DILUYE": None}
    a = acciones(d["j"], hoy); b = acciones(d["j"], mas(hoy, -1461))
    if a and b:
        k = float(np.prod([r for f, r in d["sp"] if b[0] < f <= a[0]] or [1.0])); q = a[1] / (b[1] * k)
        if .3 < q < 3: s["DILUYE"] = q > 1.02
    s = {k: None if x is None else bool(x) for k, x in s.items()}
    med = [x for x in s.values() if x is not None]
    s["DOS_O_MAS"] = sum(med) >= 2 if len(med) >= 3 else None
    f1 = en(d["ni"], "9999", mas(fin, 365))
    return {"s": s, "ni": ni, "cae": None if ni <= 0 or f1 is None else f1 <= ni / 2}


def bajar(t, cik):
    from mesa.agentes import trampa as TR
    from mesa.agentes.fundamentos import H, hechos
    from mesa.datos import gratis
    try:
        time.sleep(.5); sic = int(gratis._S.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=H, timeout=40).json().get("sic") or 0)
        if 6000 <= sic < 6800: return t, "financiera"
        j = hechos(cik); g = j["facts"].get("us-gaap", {}); usd = lambda k: ((g.get(k) or {}).get("units") or {}).get("USD") or []
        if any(str(x.get("form", "")).startswith(("20-F", "40-F")) for x in usd("Assets")): return t, "de afuera"
        d = {n: [tabla_sec(usd(k)) for k in ks] for n, ks in (("ni", NI), ("oc", OC), ("cx", CX), ("ve", VE), ("op", OP))}
        if not any(d["ni"]): return t, "sin ganancia publicada"
        x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-')}?period1=1199145600&period2={int(time.time())}&interval=1d&events=split%2Cdiv", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
        f = lambda ts: datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
        d["P"] = {f(ts): a for ts, a in zip(x["timestamp"], x["indicators"]["adjclose"][0]["adjclose"]) if a}
        d["sp"] = [(f(s["date"]), s["numerator"] / s["denominator"]) for s in ((x.get("events") or {}).get("splits") or {}).values() if s.get("denominator") and s.get("numerator")]
        d["j"] = {"facts": {"us-gaap": {k: g[k] for k in AC if k in g}, "dei": j["facts"].get("dei", {})}, "_acc": {}}
        d["tr"] = {"facts": {"us-gaap": {k: g[k] for k in TR.GANANCIA + TR.VENTAS + TR.OPERATIVA if k in g}}}
        return t, d
    except Exception as ex:
        return t, "error " + type(ex).__name__


def foto(datos, cal, idx):
    from mesa.agentes import trampa as TR
    out = {i: [] for i in idx}; memo = {}
    for t, d in datos.items():
        A = np.array([d["P"].get(x, np.nan) for x in cal])
        pubs = sorted({x[0] for T in d["ni"] + d["ve"] + d["op"] for x in T})
        for i in idx:
            if not np.isfinite(A[i + 1]): continue
            e = senales(d, cal[i])
            if not e: continue
            k = (t, bisect.bisect_right(pubs, cal[i]))
            if k not in memo:
                tr = TR.evaluar(d["tr"], cal[i]); memo[k] = bool(tr and tr["senales"])
            out[i].append({**e, "t": t, "tr": memo[k], "r": {h: (A[i + h] / A[i + 1] - 1) * 100 for h in (21, 63, 252) if i + h < len(cal) and np.isfinite(A[i + h])}})
    return out


def comparar(F, cal, R, marca, valor, minimo=3):
    """[con - sin] por fecha, cada fecha pesa igual."""
    D = []
    for i, x in F.items():
        a = [valor(e) for e in x if marca(e) is True and valor(e) is not None]; b = [valor(e) for e in x if marca(e) is False and valor(e) is not None]
        if len(a) >= minimo and len(b) >= minimo: D.append((int(cal[i][:4]), np.mean(a), np.mean(b), np.median(a) - np.median(b), len(a), len(b)))
    if len(D) < 15: return {"fechas": len(D)}
    D = np.array(D, float); d = D[:, 1] - D[:, 2]; an = D[:, 0].astype(int)
    return dict(fechas=len(D), casos=[int(D[:, 4].sum()), int(D[:, 5].sum())], con=r2(D[:, 1].mean()), sin=r2(D[:, 2].mean()), dif=r2(d.mean()), rango99=rango(d, an, R, 99),
                mediana_dif=r2(D[:, 3].mean()), hasta_2017_y_desde_2018=[r2(d[w].mean()) if w.any() else None for w in (an < 2018, an >= 2018)])


def medir(nom, F, cal):
    R = np.random.default_rng(20261229); dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
    F = {i: x for i, x in F.items() if len(x) >= 40}; todos = [e for x in F.values() for e in x]
    dice(fechas=len(F), desde=cal[min(F)], hasta=cal[max(F)], empresas=len({e["t"] for e in todos}), casos=len(todos), marcadas_pct={k: r2(100 * np.mean([e["s"][k] for e in todos if e["s"][k] is not None])) for k in PRINC}, trampa_pct=r2(100 * np.mean([e["tr"] for e in todos])))
    for x in F.values():
        for e in x: e["azar"] = bool(R.random() < .25)
        q = np.quantile([e["r"][252] for e in x if 252 in e["r"]] or [0], .3)
        for e in x: e["futuro"] = bool(e["r"][252] <= q) if 252 in e["r"] else None
    V = {}
    marcas = {**{k: (lambda e, k=k: e["s"][k]) for k in PRINC}, "testigo_azar": lambda e: e["azar"], "testigo_tramposa": lambda e: e["futuro"], "trampa_actual": lambda e: e["tr"]}
    for k, m in marcas.items():
        for h in (252, 63, 21):
            o = comparar(F, cal, R, m, lambda e: e["r"].get(h)); ok = "rango99" in o and o["rango99"][1] < 0 and o["dif"] < -1.2
            dice(precio=k, plazo=h, **o, pasa=bool(ok))
            if h == 252: V[k] = {"precio": bool(ok)}
        cae = lambda e: None if e["cae"] is None else 100. * e["cae"]
        a = comparar(F, cal, R, m, cae); b = comparar(F, cal, R, lambda e: m(e) if not e["tr"] else None, cae)
        ok = all("rango99" in o and o["rango99"][0] > 0 and o["dif"] >= 5 for o in (a, b))
        dice(ganancia_a_la_mitad=k, todas=a, sin_senal_de_trampa=b, pasa=bool(ok)); V[k]["aviso"] = bool(ok)
    return V


def main():
    import probar_permutacion as PP
    from mesa.agentes.fundamentos import _ciks
    from mesa.datos import gratis
    ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); cik = _ciks()
    cal = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2008-01"]
    if len(cal) < 4000: raise SystemExit("Yahoo no dio velas diarias largas")
    idx = list(range(bisect.bisect_left(cal, "2010-01"), len(cal) - 22, 63)); V = []
    for nom, u in (("EXAMEN_CEDEARS", ced), ("EXAMEN_SP", otras)):
        ck = {t: cik.get(t.replace(".", "-")) for t in u}
        with ThreadPoolExecutor(3) as ex: res = dict(ex.map(lambda t: bajar(t, ck[t]), [t for t in u if ck[t]]))
        D = {t: x for t, x in res.items() if not isinstance(x, str)}
        print("@@", nom, "pedidas", len(u), "quedan", len(D), "descartes", json.dumps(Counter(x for x in res.values() if isinstance(x, str)), ensure_ascii=False), flush=True)
        for t in ("MSFT", "AAPL", "NVDA", "KO", "DHI"):
            if t in D:
                xs = [x for x in (doce_meses(T, cal[-1]) for T in D[t]["ni"]) if x]; fin = max(x[0] for x in xs)
                print("@@ control", t, fin, {k: en(D[t][k], cal[-1], fin) for k in ("ni", "oc", "cx", "ve", "op")}, senales(D[t], cal[-1])["s"], flush=True)
        if "MSFT" in D: print("@@ control MSFT año fiscal 2026", {k: en(D["MSFT"][k], cal[-1], "2026-06-30") for k in ("ni", "oc", "cx")}, flush=True)
        V.append(medir(nom, foto(D, cal, idx), cal)); print("segundos", round(time.time() - t0), flush=True)
    print("@@ VARA", json.dumps({k: {q: [v[k][q] for v in V] for q in ("precio", "aviso")} for k in V[0]}), flush=True)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
