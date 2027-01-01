"""1/1/2027 (pedido de Clau, por un tweet de @Triforcetrader): Fisher Transform de Ehlers para comprar caídas dentro de una suba.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Precios con dividendos (Yahoo ajustado), en dólares.
FISHER: p = (máximo + mínimo) / 2; lugar de p en su rango de 14 ruedas, suavizado como Ehlers (0,33 y 0,67), F = 0,5 ln((1+x)/(1-x)) + 0,5 F anterior.
REGLA: al cierre F < -1,5 y cierre arriba de la media de 200 -> comprar en la apertura siguiente. Alarma: compra - 2,5 ATR de 14 (si abre abajo, sale en la
apertura; manda sobre la otra salida). Salida: apertura siguiente al primer cierre arriba del máximo de la rueda anterior, o a las 10 ruedas.
CONTRA: (1) grupo = promedio de todos los papeles arriba de su media de 200 el día de la señal, en las mismas fechas, sin costo (si salta la alarma, el grupo va
hasta el cierre de ese día); (2) el mismo papel comprado cualquier día arriba de la media, misma cantidad de ruedas. Costo: 1,2% ida y vuelta.
VARA, en CEDEARs Y en S&P 500 fuera de CEDEARs: (a) neto contra el grupo, rango 99% por semestres sobre cero; (b) 30% final, costo doble, sobre cero.
Informan (no deciden): estocástico común (14, 3) debajo de 20 con las mismas salidas; Fisher sin el último suavizado; -2 sin media de 200 (la regla del oro);
argentinas; SPY y GLD solos, hasta 2016 y desde 2017, con costo de 0,02% y 1,2%; las 12 combinaciones del tweet en SPY.
No se prueban ventas en corto: la mesa no las hace.
Testigos: azar (otro del grupo, mismas fechas) cerca de -1,2; tramposa (el mejor del grupo) tiene que pasar.
Límite: solo papeles que hoy existen (infla comprar caídas). SPY y GLD no son los futuros del tweet.
"""
import csv, io, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import rango, r2, dice

COSTO = 1.2


def bajar(s):
    from mesa.datos import gratis
    for k in range(4):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=631152000&period2={int(time.time())}&interval=1d&events=div%2Csplit", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
            q = x["indicators"]["quote"][0]; d = pd.DataFrame({b: q[a] for a, b in (("open", "o"), ("high", "h"), ("low", "l"), ("close", "c"))}, index=pd.to_datetime(x["timestamp"], unit="s").strftime("%Y-%m-%d"), dtype=float)
            f = pd.Series(x["indicators"]["adjclose"][0]["adjclose"], index=d.index, dtype=float) / d.c; d = d.mul(f, axis=0).dropna(); return d[~d.index.duplicated(keep="last")]
        except Exception: time.sleep(1 + k)
    return pd.DataFrame(columns=list("ohlc"), dtype=float)


def cubo(d, cal):
    """{papel: velas} -> {'o','h','l','c'} de ruedas x papeles. Huecos de hasta 9 ruedas: se repite el último cierre. Saltos de más de 3 veces: se corta lo anterior."""
    R = {k: {} for k in "ohlc"}
    for t, v in d.items():
        v = v[(v > 0).all(axis=1)]; v = v.reindex(cal)
        c = v.c.ffill(limit=9); v = v.apply(lambda s: s.fillna(c)); s = np.flatnonzero((np.log(c / c.shift()).abs() > 1.1).to_numpy())
        if len(s): v.iloc[:s[-1] + 1] = np.nan
        v["h"] = v[["o", "h", "c"]].max(axis=1, skipna=False); v["l"] = v[["o", "l", "c"]].min(axis=1, skipna=False)
        if v.c.notna().sum() > 320:
            for k in R: R[k][t] = v[k]
    return {k: pd.DataFrame(x).to_numpy(float) for k, x in R.items()}


def fisher(D, n=14, final=True):
    p = pd.DataFrame((D["h"] + D["l"]) / 2); a, b = p.rolling(n).min(), p.rolling(n).max(); k = ((p - a) / (b - a)).where(b > a, .5).where(b.notna()).to_numpy() - .5
    F = np.full(k.shape, np.nan); x = np.zeros(k.shape[1]); f = np.zeros(k.shape[1])
    for t in range(len(k)):
        ok = np.isfinite(k[t]); x = np.where(ok, np.clip(.66 * k[t] + .67 * x, -.999, .999), 0); f = np.where(ok, np.arctanh(x) + (.5 * f if final else 0), 0); F[t] = np.where(ok, f, np.nan)
    return F


def media(D, n): return pd.DataFrame(D["c"]).rolling(n).mean().to_numpy()


def atr(D):
    c0 = np.vstack([np.full(D["c"].shape[1], np.nan), D["c"][:-1]]); tr = np.maximum(D["h"], c0) - np.minimum(D["l"], c0); return pd.DataFrame(tr).rolling(14).mean().to_numpy()


def operaciones(D, entra, sale, plazo=10):
    """[(señal, compra, venta, papel, rinde, saltó)]. Una posición por papel. Las abiertas al final no cuentan."""
    o, l, A = D["o"], D["l"], atr(D); T, N = o.shape; O = []
    for j in range(N):
        k = 0; dias = np.flatnonzero(entra[:, j] & np.isfinite(A[:, j]))
        while k < len(dias):
            t = dias[k]; a = t + 1; k += 1
            if a >= T or not np.isfinite(o[a, j]): continue
            e = o[a, j]; al = e - 2.5 * A[t, j]; fin = None
            for u in range(a, T):
                if not np.isfinite(o[u, j]): fin = (u, None, False); break
                if u > a and (sale[u - 1, j] or u - a >= plazo) and o[u, j] > al: fin = (u, o[u, j], False); break
                if u > a and o[u, j] <= al: fin = (u, o[u, j], True); break
                if l[u, j] <= al: fin = (u, al, True); break
            if fin is None: break
            if fin[1] is not None: O.append((t, a, fin[0], j, (fin[1] / e - 1) * 100, fin[2]))
            k = np.searchsorted(dias, fin[0])
    return sorted(O)


def semestre(f): return int(f[:4]) * 2 + (int(f[5:7]) > 6)


def medir(nom, D, cal, arriba, O, detalle=False, **extra):
    G = np.random.default_rng(20270101); o, c = D["o"], D["c"]; F = []; mismo = {}
    def propio(j, h):
        if (j, h) not in mismo:
            e = np.flatnonzero(arriba[:len(o) - h - 1, j]) + 1; r = o[e + h, j] / o[e, j] - 1; r = r[np.isfinite(r)]; mismo[j, h] = r.mean() * 100 if len(r) else np.nan
        return mismo[j, h]
    for t, a, v, j, r, salto in O:
        with np.errstate(all="ignore"): g = ((c if salto else o)[v] / o[a] - 1) * 100
        el = np.flatnonzero(arriba[t] & np.isfinite(g))
        if len(el) < 10: continue
        F.append((r, g[el].mean(), propio(j, max(v - a, 1)), v - a, salto, semestre(cal[a]), int(cal[a][:4]), g[G.choice(el)], g[el].max()))
    if len(F) < 20: dice(nom, **extra, casos=len(F), pocos=True); return False
    r, g, pr, h, sa, sem, an, az, tr = np.array(F, float).T; sem, an = sem.astype(int), an.astype(int); ne, x = r - COSTO, r - g - COSTO; k = int(len(r) * .7); fin = x[k:] - COSTO; a = rango(x, sem, G); pasa = bool(a[0] > 0 and fin.mean() > 0); ok = np.isfinite(pr)
    dice(nom, **extra, casos=len(r), contra_grupo_neto=r2(x.mean()), rango99=a, final_costo_doble=r2(fin.mean()), final_desde=int(an[k]), contra_grupo_sin_costo=r2((r - g).mean()), rango99_sin_costo=rango(r - g, sem, G),
         contra_mismo_papel_sin_costo=r2((r - pr)[ok].mean()), rango99_mismo_papel=rango((r - pr)[ok], sem[ok], G), gana_sin_costo=r2(r.mean()), gana_neto=r2(ne.mean()), acierta_sin_costo=r2((r > 0).mean() * 100), acierta_neto=r2((ne > 0).mean() * 100),
         media_ganadoras=r2(ne[ne > 0].mean()), media_perdedoras=r2(ne[ne <= 0].mean()), peor=r2(ne.min()), ruedas_media=r2(h.mean()), salta_alarma_pct=r2(sa.mean() * 100), pasa=pasa)
    if detalle:
        for d, q in ((an >= 2017, "desde_2017"), (an < 2017, "hasta_2016")):
            if d.sum() > 20: dice(nom, tramo=q, casos=int(d.sum()), contra_grupo_neto=r2(x[d].mean()), contra_grupo_sin_costo=r2((r - g)[d].mean()), rango99_sin_costo=rango((r - g)[d], sem[d], G), gana_neto=r2(ne[d].mean()))
        dice(nom, testigo_azar=r2((az - g - COSTO).mean()), testigo_tramposa=r2((tr - g - COSTO).mean()))
    return pasa


def señales(D):
    c = D["c"]; arriba = c > media(D, 200); sube = np.zeros(c.shape, bool); sube[1:] = c[1:] > D["h"][:-1]
    return arriba, sube


def estocastico(D):
    a, b = pd.DataFrame(D["l"]).rolling(14).min(), pd.DataFrame(D["h"]).rolling(14).max(); return ((pd.DataFrame(D["c"]) - a) / (b - a) * 100).rolling(3).mean().to_numpy()


def grupo(nom, D, cal):
    arriba, sube = señales(D); F = fisher(D); dice(nom, papeles=D["c"].shape[1], desde=cal[0], hasta=cal[-1])
    p = medir(nom, D, cal, arriba, operaciones(D, (F < -1.5) & arriba, sube), True, version="principal")
    todos = np.isfinite(media(D, 200))
    medir(nom, D, cal, arriba, operaciones(D, (estocastico(D) < 20) & arriba, sube), version="estocastico_comun")
    medir(nom, D, cal, arriba, operaciones(D, (fisher(D, final=False) < -1.5) & arriba, sube), version="fisher_sin_ultimo_suavizado")
    medir(nom, D, cal, todos, operaciones(D, (F < -2) & todos, sube), version="regla_del_oro_sin_media (grupo = todos)")
    return p


def solo(nom, d):
    """Un fondo solo: por operación, contra cualquier día, y la plata completa contra mantener (afuera: sin interés)."""
    cal = list(d.index); D = {k: d[k].to_numpy(float)[:, None] for k in "ohlc"}; o, c = D["o"][:, 0], D["c"][:, 0]; arriba, sube = señales(D); todos = np.isfinite(media(D, 200)); F = fisher(D); c5 = c[:, None] > media(D, 5); G = np.random.default_rng(1)
    def ver(O, base, q, **ex):
        for de, ha in (("1990", "2016-12-31"), ("2017", "9999")):
            P = [x for x in O if de <= cal[x[1]] <= ha]
            if len(P) < 5: dice(nom, regla=q, tramo=de, casos=len(P)); continue
            r = np.array([x[4] for x in P]); ok = np.array([de <= f <= ha for f in cal]); ref = []
            for x in P:
                h = max(x[2] - x[1], 1); e = np.flatnonzero(base[:len(o) - h - 1, 0] & ok[:len(o) - h - 1]) + 1; ref.append((o[e + h] / o[e] - 1).mean() * 100)
            w = r - np.array(ref); i = np.flatnonzero(ok & todos[:, 0]); n = (i[-1] - i[0]) / 252; an = lambda k: r2((np.prod(1 + (r - k) / 100) ** (1 / n) - 1) * 100); g, p = r[r > 0].sum(), -r[r <= 0].sum()
            dice(nom, regla=q, tramo=de, casos=len(r), acierta=r2((r > 0).mean() * 100), gana_sin_costo=r2(r.mean()), gana_neto_12=r2(r.mean() - COSTO), ganado_sobre_perdido=r2(g / p) if p else None, peor=r2(r.min()), contra_cualquier_dia=r2(w.mean()), rango99=rango(w, np.array([semestre(cal[x[1]]) for x in P]), G),
                 por_anio_costo_002=an(.02), por_anio_costo_12=an(COSTO), mantener_por_anio=r2(((c[i[-1]] / c[i[0]]) ** (1 / n) - 1) * 100), adentro_pct=r2(sum(x[2] - x[1] for x in P) / (i[-1] - i[0]) * 100))
    ver(operaciones(D, (F < -1.5) & arriba, sube), arriba, "-1,5 y media de 200"); ver(operaciones(D, (F < -2) & todos, sube), todos, "-2 sin media de 200"); ver(operaciones(D, (estocastico(D) < 20) & arriba, sube), arriba, "estocástico común")
    if nom == "SPY":
        for n in (10, 14):
            f = fisher(D, n)
            for u in (1, 1.5, 2):
                for q, s in (("máximo anterior", sube), ("media de 5", c5)):
                    r = np.array([x[4] for x in operaciones(D, (f < -u) & arriba, s) if cal[x[1]] >= "2017"]); dice(nom, combinacion=[n, -u, q], desde=2017, casos=len(r), gana_sin_costo=r2(r.mean()), gana_neto_12=r2(r.mean() - COSTO))


def main():
    import probar_permutacion as PP
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    spy, gld = bajar("SPY"), bajar("GLD")
    if len(spy) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    dice("FONDOS", spy=[spy.index[0], spy.index[-1]], gld=[gld.index[0], gld.index[-1]] if len(gld) else None); solo("SPY", spy)
    if len(gld) > 3000: solo("GLD", gld)
    cal = [f for f in spy.index if f >= "2000"]
    def trae(ts):
        with ThreadPoolExecutor(6) as ex: return dict(zip(ts, ex.map(lambda t: bajar(t.replace(".", "-")), ts)))
    ced = PP.universo("cedears"); a = grupo("CEDEARS", cubo(trae(ced), cal), cal)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    b = grupo("SP_FUERA", cubo(trae(otras), cal), cal); print("@@ VARA FISHER", {"cedears": a, "sp": b, "pasa": a and b}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    def velas(v): z = pd.DataFrame([{"f": x["fecha"], **{k: x.get(k) or x["c"] for k in "ohlc"}} for x in v if x.get("c")]).set_index("f").astype(float); return z[~z.index.duplicated(keep="last")]
    print("@@ claves argentinas", sorted(next(iter(acc.values()))[-1]), flush=True); grupo("ARGENTINAS", cubo({t: velas(v) for t, v in acc.items()}, fa), fa)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
