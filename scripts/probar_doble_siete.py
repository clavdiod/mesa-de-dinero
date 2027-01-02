"""29/12/2026 (pedido de Clau, por un tweet de @QuantifiedStrat): "Doble siete" de Connors.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Precios con dividendos (Yahoo ajustado), en dólares.
REGLA: el cierre es el más bajo de las últimas 7 ruedas y está arriba de su media de 200 -> comprar. El cierre es el más alto de 7 ruedas -> vender.
Sin alarma de pérdida ni plazo máximo, como el tweet. Una sola posición por papel a la vez.
La mesa decide con el cierre, así que en papeles se opera al cierre de la rueda SIGUIENTE (principal). Informa: al mismo cierre, como el tweet.
CONTRA: (1) grupo = promedio de todos los papeles que el día de la señal estaban arriba de su media de 200, en las mismas fechas, sin costo;
(2) el mismo papel comprado cualquier día arriba de su media de 200 y tenido la misma cantidad de ruedas, sin costo. Costo de la compra: 1,2% ida y vuelta.
VARA, en CEDEARs Y en S&P 500 fuera de CEDEARs: (a) neto contra el grupo, rango 99% por semestres sobre cero; (b) en el 30% final, con costo doble, sobre cero.
Informan (no deciden): sin costo; mismo cierre; salir a las 10 ruedas como máximo; alarma de cierre a -8%; desde 2020; argentinas;
SPY desde 1993 y S&P 500 1950-1992 (sin dividendos) como estrategia completa contra mantener.
Testigos: azar (otro papel del grupo, mismas fechas) tiene que dar cerca de -1,2; tramposa (el mejor del grupo) tiene que pasar.
Límite: solo papeles que hoy existen. Infla el resultado de comprar caídas.
"""
import csv, io, os, sys, time
from urllib.parse import quote

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import bajar_adj, limpiar, panel, rango, r2, dice

COSTO = 1.2


def señales(C):
    X = pd.DataFrame(C); m = X.rolling(200).mean(); arriba = (X > m).to_numpy()
    return (X <= X.rolling(7).min()).to_numpy() & arriba, (X >= X.rolling(7).max()).to_numpy(), arriba


def operaciones(C, baja, alta, demora=1, maximo=None, alarma=None):
    """[(señal, compra, venta, papel)]. Las que siguen abiertas al final se cierran al último precio."""
    T, N = C.shape; O = []
    for j in range(N):
        t, c = 0, C[:, j]; dias = np.flatnonzero(baja[:, j]); k = 0
        while k < len(dias):
            t = dias[k]; a = t + demora
            if a >= T - 1 or not np.isfinite(c[a]): k += 1; continue
            v = None
            for u in range(a + 1, T):
                if not np.isfinite(c[u]): v = u - 1; break
                if alta[u, j] or (maximo and u - a >= maximo) or (alarma and c[u] <= c[a] * (1 - alarma)): v = min(u + demora, T - 1); break
            v = T - 1 if v is None else v
            if not np.isfinite(c[v]): v -= 1
            if v > a: O.append((t, a, v, j))
            k = np.searchsorted(dias, max(v, t + 1))
    return sorted(O)


def resumen(x, sem, G):
    return {"neto": r2(x.mean()), "rango99": rango(x, sem, G)}


def medir(nom, C, cal, arriba, O, detalle=False, **extra):
    G = np.random.default_rng(20261229); mismo = {}; F = []
    def propio(j, h):
        if (j, h) not in mismo:
            e = np.flatnonzero(arriba[:len(C) - h, j]); r = C[e + h, j] / C[e, j] - 1; r = r[np.isfinite(r)]; mismo[j, h] = r.mean() * 100 if len(r) else np.nan
        return mismo[j, h]
    for t, a, v, j in O:
        el = arriba[t] & np.isfinite(C[a]) & np.isfinite(C[v])
        if not el[j] or el.sum() < 10: continue
        r = (C[v] / C[a] - 1) * 100; f = cal[a]; p = C[a:v + 1, j] / C[a, j] - 1
        F.append((r[j], r[el].mean(), propio(j, v - a), v - a, np.nanmin(p) * 100, int(f[:4]) * 2 + (int(f[5:7]) > 6), int(f[:4]), r[G.choice(np.flatnonzero(el))], r[el].max()))
    if len(F) < 20: dice(nom, casos=len(F), pocos=True, **extra); return False
    r, g, pr, h, dd, sem, an, az, tr = np.array(F, float).T; sem, an = sem.astype(int), an.astype(int); ne, x = r - COSTO, r - g - COSTO; c = int(len(r) * .7); fin = x[c:] - COSTO
    a = rango(x, sem, G); pasa = a[0] > 0 and fin.mean() > 0; ok = np.isfinite(pr)
    dice(nom, **extra, casos=len(r), contra_grupo_neto=r2(x.mean()), rango99=a, final_costo_doble=r2(fin.mean()), final_rango95=rango(fin, sem[c:], G, 95), final_desde_anio=int(an[c]),
         contra_grupo_sin_costo=r2((r - g).mean()), rango99_sin_costo=rango(r - g, sem, G), contra_mismo_papel_sin_costo=r2((r - pr)[ok].mean()), rango99_mismo_papel=rango((r - pr)[ok], sem[ok], G),
         gana_sin_costo=r2(r.mean()), gana_neto=r2(ne.mean()), mediana_neta=r2(np.median(ne)), termina_ganando_neto_pct=r2((ne > 0).mean() * 100), termina_ganando_sin_costo_pct=r2((r > 0).mean() * 100),
         ruedas_mediana=r2(np.median(h)), ruedas_p90=r2(np.percentile(h, 90)), ganancia_media_de_las_que_ganan=r2(ne[ne > 0].mean()), perdida_media_de_las_que_pierden=r2(ne[ne <= 0].mean()),
         peor_operacion=r2(ne.min()), peor_1pct=r2(np.percentile(ne, 1)), peor_5pct=r2(np.percentile(ne, 5)), mejor_5pct=r2(np.percentile(ne, 95)), bajon_peor_10pct=r2(np.percentile(dd, 10)), pasa=bool(pasa))
    if detalle:
        d = an >= 2020; dice(nom, desde_2020={"casos": int(d.sum()), "contra_grupo_neto": resumen(x[d], sem[d], G), "contra_grupo_sin_costo": resumen((r - g)[d], sem[d], G), "gana_neto": r2(ne[d].mean()), "peor_operacion": r2(ne[d].min())} if d.sum() > 20 else None)
        dice(nom, por_anio={int(y): [int((an == y).sum()), r2(x[an == y].mean()), r2(ne[an == y].mean())] for y in sorted(set(an))}, leyenda="casos, contra grupo neto, gana neto")
        dice(nom, testigo_azar=resumen(az - g - COSTO, sem, G), testigo_tramposa=resumen(tr - g - COSTO, sem, G))
    return bool(pasa)


def grupo(nom, X, cal):
    C = X.to_numpy(float); baja, alta, arriba = señales(C); dice(nom, papeles=C.shape[1], desde=cal[0], hasta=cal[-1])
    p = medir(nom, C, cal, arriba, operaciones(C, baja, alta), True, version="principal")
    for n, k in (("mismo_cierre", {"demora": 0}), ("maximo_10_ruedas", {"maximo": 10}), ("alarma_8", {"alarma": .08})): medir(nom, C, cal, arriba, operaciones(C, baja, alta, **k), version=n)
    return p


def larga(s):
    from mesa.datos import gratis
    for k in range(4):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=-631152000&period2={int(time.time())}&interval=1d&events=div%2Csplit", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
            i = x["indicators"]; a = (i.get("adjclose") or [{}])[0].get("adjclose") or i["quote"][0]["close"]
            z = pd.Series(a, index=(pd.Timestamp("1970-01-01") + pd.to_timedelta(x["timestamp"], unit="s")).strftime("%Y-%m-%d"), dtype=float).dropna(); return z[~z.index.duplicated(keep="last")]
        except Exception as e: print("reintento", s, type(e).__name__, flush=True); time.sleep(2 + k)
    return pd.Series(dtype=float)


def estrategia(nom, s, caja, desde, hasta="9999"):
    """Todo a la señal, el resto del tiempo en letras. Contra mantener."""
    G = np.random.default_rng(20261229); cal = np.array(s.index); C = s.to_numpy()[:, None]; baja, alta, arriba = señales(C); cj = caja.reindex(s.index).ffill().fillna(0).to_numpy() / 25200
    d = np.concatenate([[0], C[1:, 0] / C[:-1, 0] - 1]); per = (cal >= desde) & (cal <= hasta); per[:200] = False
    def ficha(x): v = np.concatenate([[1], np.cumprod(1 + x)]); return {"anual": r2((v[-1] ** (252 / len(x)) - 1) * 100), "peor_caida": r2((v / np.maximum.accumulate(v) - 1).min() * 100)}
    dice(nom, desde=str(cal[per][0]), hasta=str(cal[per][-1]), mantener=ficha(d[per]))
    for dem in (0, 1):
        O = [o for o in operaciones(C, baja, alta, dem) if per[o[1]] and per[o[2]]]; dentro = np.zeros(len(C), bool); lados = np.zeros(len(C))
        for t, a, v, _ in O: dentro[a + 1:v + 1] = True; lados[a + 1] += 1; lados[v] += 1
        base = np.where(dentro, d, cj); r = np.array([(C[v, 0] / C[a, 0] - 1) * 100 for _, a, v, _ in O]); h = np.array([v - a for _, a, v, _ in O])
        ref = {x: np.mean([C[e + x, 0] / C[e, 0] - 1 for e in np.flatnonzero(arriba[:len(C) - x, 0] & per[:len(C) - x])]) * 100 for x in set(h)}; x = r - np.array([ref[k] for k in h]); sem = np.array([int(cal[a][:4]) * 2 + (int(cal[a][5:7]) > 6) for _, a, _, _ in O])
        dice(nom, opera="mismo_cierre" if dem == 0 else "rueda_siguiente", casos=len(r), adentro_pct=r2(dentro[per].mean() * 100), gana_por_operacion_sin_costo=r2(r.mean()), acierta_pct=r2((r > 0).mean() * 100), contra_cualquier_dia_arriba_de_la_media=resumen(x, sem, G) if len(set(sem)) > 5 else r2(x.mean()),
             peor_operacion=r2(r.min()), ruedas_mediana=r2(np.median(h)), sin_costo=ficha(base[per]), costo_total_01=ficha(((1 + base) * (1 - lados * .0005) - 1)[per]), costo_total_12=ficha(((1 + base) * (1 - lados * .006) - 1)[per]))


def main():
    import probar_permutacion as PP
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    spy, irx, gs = larga("SPY"), larga("^IRX"), larga("^GSPC")
    if len(spy) > 8000 and len(irx) > 5000:
        for d, h in (("1993", "9999"), ("1993", "2009-12-31"), ("2010", "2019-12-31"), ("2020", "9999")): estrategia("SPY", spy, irx, d, h)
    else: print("@@ falta SPY o letras", len(spy), len(irx))
    if len(gs) > 15000: estrategia("SP500_VIEJO_sin_dividendos_ni_letras", gs, gs * 0, "1950", "1992-12-31")
    else: print("@@ falta GSPC", len(gs))
    cal = list(bajar_adj("SPY").index)
    if len(cal) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    ced = PP.universo("cedears"); a = grupo("CEDEARS", panel(ced, cal), cal)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    b = grupo("SP_FUERA", panel(otras, cal), cal); print("@@ VARA DOBLE SIETE", {"cedears": a, "sp": b, "pasa": a and b}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    grupo("ARGENTINAS", limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa), fa)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
