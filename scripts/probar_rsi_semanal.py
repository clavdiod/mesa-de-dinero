"""29/12/2026 (pedido de Clau, por un tweet de @MarketMovesMatt): comprar empresas de calidad cuando el RSI semanal cae a 30 o menos.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, SEC, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Precios en dólares con dividendos. RSI de Wilder de 14 semanas, con el cierre de la última
rueda de cada semana. Señal: RSI <= 30, sin otra señal del mismo papel en las 13 semanas previas. Se compra al cierre de la rueda siguiente.
CALIDAD (con lo publicado en la SEC hasta ese día): los últimos 4 balances anuales con ganancia, el último de menos de 500 días, y ganancia sobre
patrimonio de 12% o más (patrimonio negativo se acepta: es el caso de McDonald's). Sin datos en la SEC, no entra.
Contra: el promedio de los papeles que ese mismo día cumplen el mismo filtro (calidad o todos), sin costo. A la compra se le cobra 1,2% ida y vuelta.
PRINCIPAL: calidad, 60 ruedas. VARA, en CEDEARs Y en S&P 500 fuera de CEDEARs: (a) neto contra el grupo, rango 99% por semestres sobre cero;
(b) en el 30% final de las compras, con costo doble, promedio contra el grupo sobre cero.
Informan (no deciden): todos sin filtro; 20, 120 y 250 ruedas; RSI <= 25 y <= 35; esperar a que el RSI vuelva arriba de 30; por año; argentinas.
Testigos: azar (mismos días, otro papel del grupo) tiene que dar cerca de -1,2; tramposa (mira el futuro) tiene que pasar.
Límite: solo papeles que hoy existen. Los que cayeron y desaparecieron no están: infla el resultado de comprar caídas.
"""
import bisect, csv, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import bajar_adj, limpiar, panel, rango, r2, dice

COSTO, HS = 1.2, (20, 60, 120, 250)


def rsi_wilder(c, n=14):
    out = np.full(len(c), np.nan)
    if len(c) <= n + 1: return out
    d = np.diff(c); u, b = np.maximum(d, 0), np.maximum(-d, 0); au, ab = u[:n].mean(), b[:n].mean(); out[n] = 100 * au / (au + ab) if au + ab else 50
    for i in range(n, len(d)):
        au, ab = (au * (n - 1) + u[i]) / n, (ab * (n - 1) + b[i]) / n; out[i + 1] = 100 * au / (au + ab) if au + ab else 50
    return out


def finsem(cal):
    s = pd.to_datetime(pd.Series(cal)).dt.to_period("W").astype(str).to_numpy(); return np.flatnonzero(s[1:] != s[:-1])


def rsi_panel(C, fs):
    R = np.full((len(fs), C.shape[1]), np.nan)
    for j in range(C.shape[1]):
        k = np.flatnonzero(np.isfinite(C[fs, j]))
        if len(k) > 30: R[k, j] = rsi_wilder(C[fs[k], j]); R[k[:30], j] = np.nan
    return R


def balances(j):
    """[(publicado, cierre, ganancia, patrimonio)] anuales, con el primer valor publicado de cada ejercicio."""
    g, p = {}, {}; dias = lambda x: (pd.Timestamp(x["end"]) - pd.Timestamp(x["start"])).days
    for tax, kg, kp in (("us-gaap", ("NetIncomeLoss", "ProfitLoss"), ("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")), ("ifrs-full", ("ProfitLossAttributableToOwnersOfParent", "ProfitLoss"), ("EquityAttributableToOwnersOfParent", "Equity"))):
        F = (j.get("facts") or {}).get(tax) or {}
        for ks, dest, flujo in ((kg, g, True), (kp, p, False)):
            for k in ks:
                nuevo = {}
                for xs in ((F.get(k) or {}).get("units") or {}).values():
                    for x in xs:
                        if not str(x.get("form", "")).startswith(("10-K", "20-F", "40-F")) or (flujo and not ("start" in x and 340 <= dias(x) <= 385)): continue
                        if x["end"] not in nuevo or x["filed"] < nuevo[x["end"]][0]: nuevo[x["end"]] = (x["filed"], x["val"])
                for e, v in nuevo.items(): dest.setdefault(e, v)
    return sorted((v[0], e, v[1], p[e][1] if e in p else None) for e, v in g.items())


def calidad_serie(b, fechas):
    out = np.zeros(len(fechas), bool)
    for i, f in enumerate(fechas):
        v = sorted((x for x in b if x[0] <= f), key=lambda x: x[1])[-4:]
        if len(v) < 4 or (pd.Timestamp(f) - pd.Timestamp(v[-1][1])).days > 500 or min(x[2] for x in v) <= 0 or v[-1][3] is None: continue
        out[i] = v[-1][3] <= 0 or v[-1][2] / v[-1][3] >= .12
    return out


def calidad(tks, fechas):
    from mesa.agentes.fundamentos import _ciks, hechos
    ck = _ciks(); Q = np.zeros((len(fechas), len(tks)), bool); con = 0
    def uno(t):
        c = ck.get(t.replace(".", "-"))
        for k in range(3):
            try: time.sleep(.4); return balances(hechos(c)) if c else []
            except Exception: time.sleep(2 + k)
        return []
    with ThreadPoolExecutor(3) as ex: bs = list(ex.map(uno, tks))
    for j, b in enumerate(bs):
        if b: con += 1; Q[:, j] = calidad_serie(b, fechas)
    print(f"@@ balances en la SEC: {con} de {len(tks)}", flush=True); return Q


def señales(R, ok, tope=30, vuelve=False, sep=13):
    S = []
    for j in range(R.shape[1]):
        ult = -99
        for w in range(1, len(R)):
            x = R[w - 1, j] <= tope < R[w, j] if vuelve else R[w, j] <= tope
            if x and w - ult >= sep:
                ult = w
                if ok[w, j]: S.append((w, j))
    return sorted(S)


def medir(nom, C, cal, fs, R, ok, S, h, principal=False, azar=False, **extra):
    G = np.random.default_rng(20261229); X, ab, sem, an, dd, dias, az, tr = [], [], [], [], [], [], [], []
    for w, j in S:
        a = fs[w] + 1
        if a + h >= len(C): continue
        el = ok[w] & np.isfinite(R[w]) & np.isfinite(C[a]) & np.isfinite(C[a + h])
        if not el[j] or el.sum() < 10: continue
        r = (C[a + h] / C[a] - 1) * 100; m = r[el].mean(); X.append(r[j] - m); ab.append(r[j]); f = cal[a]; an.append(int(f[:4])); sem.append(int(f[:4]) * 2 + (int(f[5:7]) > 6))
        p = C[a:a + h + 1, j] / C[a, j] - 1; dd.append(np.nanmin(p) * 100); k = np.flatnonzero(p >= .10); dias.append(k[0] if len(k) else np.nan)
        e = np.flatnonzero(el); az.append(r[G.choice(e, 50)] - m); tr.append(r[el].max() - m)
    if len(X) < 20: dice(nom, h=h, casos=len(X), pocos=True, **extra); return False
    X, ab, sem, an, dias = np.array(X), np.array(ab), np.array(sem), np.array(an), np.array(dias); n = X - COSTO; ne = ab - COSTO; c = int(len(X) * .7); a = rango(n, sem, G); fin = X[c:] - 2 * COSTO
    o = {"casos": len(X), "semestres": len(set(sem)), "contra_grupo_neto": r2(n.mean()), "rango99": a, "final_costo_doble": r2(fin.mean()), "final_rango95": rango(fin, sem[c:], G, 95), "final_desde_anio": int(an[c]),
         "le_gana_al_grupo_pct": r2((n > 0).mean() * 100), "gana_neto": r2(ne.mean()), "mediana": r2(np.median(ne)), "termina_ganando_pct": r2((ne > 0).mean() * 100), "gana_mas_de_10_pct": r2((ne > 10).mean() * 100), "pierde_mas_de_20_pct": r2((ne < -20).mean() * 100),
         "peor_5pct": r2(np.percentile(ne, 5)), "mejor_5pct": r2(np.percentile(ne, 95)), "bajon_en_el_camino_mediana": r2(np.median(dd)), "bajon_peor_10pct": r2(np.percentile(dd, 10)), "toca_mas10_pct": r2(np.isfinite(dias).mean() * 100), "ruedas_hasta_mas10": r2(np.nanmedian(dias)) if np.isfinite(dias).any() else None}
    pasa = a[0] > 0 and fin.mean() > 0; dice(nom, h=h, **extra, **o, pasa=bool(pasa))
    if principal:
        dice(nom, por_anio={int(y): [int((an == y).sum()), r2(n[an == y].mean()), r2(ne[an == y].mean())] for y in sorted(set(an))}, leyenda="casos, contra grupo neto, gana neto")
        s = pd.Series(n).groupby(sem).mean(); dice(nom, promedio_por_semestre_igual_peso=r2(s.mean()), semestres_a_favor_pct=r2((s > 0).mean() * 100))
    if azar: z = np.array(az).mean(0) - COSTO; t = np.array(tr) - COSTO; dice(nom, testigo_azar=[r2(v) for v in np.percentile(z, [5, 50, 95])], testigo_tramposa=[r2(t.mean()), rango(t, sem, G)])
    return bool(pasa)


def grupo(nom, X, cal, con_sec=True):
    C = X.to_numpy(float); fs = finsem(cal); fs = fs[fs + 1 < len(cal)]; R = rsi_panel(C, fs); todo = np.isfinite(R); fechas = [cal[i] for i in fs]; v = False
    dice(nom, papeles=C.shape[1], desde=cal[0], hasta=cal[-1])
    if con_sec:
        Q = calidad(list(X.columns), fechas) & todo; dice(nom, de_calidad_por_semana=[int(x) for x in np.percentile(Q.sum(1)[-52 * 12:], [0, 50, 100])]); S = señales(R, Q)
        for h in HS: p = medir(nom + "_CALIDAD", C, cal, fs, R, Q, S, h, h == 60, h == 60); v = p if h == 60 else v
        for t in (25, 35): medir(nom + "_CALIDAD", C, cal, fs, R, Q, señales(R, Q, t), 60, rsi=t)
        for h in (60, 120): medir(nom + "_CALIDAD", C, cal, fs, R, Q, señales(R, Q, 30, True), h, espera_vuelta=True)
        ya = [(X.columns[j], fechas[w], r2(R[w, j])) for w, j in S if w >= len(fs) - 13]; dice(nom, señales_ultimas_13_semanas=ya)
        dice(nom, calidad_hoy_mas_baja=[(X.columns[j], r2(R[-1, j])) for j in np.argsort(np.where(Q[-1], R[-1], 999))[:8]])
    S = señales(R, todo)
    for h in HS: medir(nom + "_TODOS", C, cal, fs, R, todo, S, h, h == 60, h == 60)
    return v


def main():
    import probar_permutacion as PP
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    cal = list(bajar_adj("SPY").index)
    if len(cal) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    ced = PP.universo("cedears"); a = grupo("CEDEARS", panel(ced, cal), cal)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    b = grupo("SP_FUERA", panel(otras, cal), cal); print("@@ VARA RSI SEMANAL", {"cedears": a, "sp": b, "pasa": a and b}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    grupo("ARGENTINAS", limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa), fa, False)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
