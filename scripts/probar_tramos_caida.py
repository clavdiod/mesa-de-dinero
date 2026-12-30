"""30/12/2026 (pedido de Clau, por una guía de @Facuzamoraff): comprar una caída en 4 tramos en lugar de todo junto.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500, base de Ken French): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. En dólares, con dividendos (Yahoo ajustado). La plata quieta rinde letras de EE.UU.
EPISODIO: primer cierre 15% o más debajo del máximo histórico, con al menos 252 ruedas de historia. No hay otro hasta un nuevo máximo.
Se opera al cierre de la rueda siguiente. Costo 0,6% por punta (1,2% ida y vuelta); al final del plazo se vende todo. Resultado en % de la plata inicial.
TRAMOS (tabla de la guía): 20% a -15, 25% a -30, 25% a -45, 30% a -60 desde el máximo. Si salta dos niveles juntos, compra los dos.
TODO: todo junto el primer día. CUOTAS: 12 partes iguales, una cada 21 ruedas (informa también 4).
FIJO: el primer día compra la misma parte que TRAMOS tuvo en promedio en el grupo, y el resto en letras. Separa comprar mejor de tener menos comprado.
ALARMA (informa): TODO, pero vende al cierre siguiente si cierra 8% o más debajo de la compra, y queda en letras.
PRINCIPAL: 504 ruedas (2 años). Informan 252 y 1260.
Grupos: INDICES (mercado de EE.UU. de French desde 1926, QQQ y fondos de países), CEDEARS y S&P 500 fuera de CEDEARs desde 1990.
VARA GANA, en los tres grupos: TRAMOS menos TODO con rango 99% sobre cero, y sobre cero en el 30% final con costo doble.
VARA CUIDA, en los tres grupos: el peor 5% mejora al menos un cuarto contra TODO, y TRAMOS menos FIJO con rango 99% sobre cero.
Rangos por bloques de 2 años calendario, porque los resultados a 2 años se pisan.
Informan: esperar la caída con plata nueva contra comprar ya; cuántas caídas se recuperan; qué rindió comprar en cada nivel contra el grupo ese día;
bitcoin y ethereum (el ejemplo de la guía), Japón, y el mercado con los días mezclados al azar.
Límite: solo papeles que hoy existen. Las empresas que desaparecieron no están: infla lo que rinde comprar caídas profundas.
"""
import csv, io, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import limpiar, r2, dice, french, filas

LADO, H, HS = .006, 504, (252, 504, 1260)
NIV, PES = np.array([.85, .70, .55, .40]), np.array([.20, .25, .25, .30])
PAISES = ["EFA", "EEM", "EWZ", "EWJ", "EWG", "EWU", "EWH", "FXI", "EWW", "EWY", "ILF", "EWQ", "EWA", "EWC"]


def bajar(s):
    from mesa.datos import gratis
    for k in range(4):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=-631152000&period2={int(time.time())}&interval=1d&events=div%2Csplit", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
            i = x["indicators"]; a = (i.get("adjclose") or [{}])[0].get("adjclose") or i["quote"][0]["close"]
            z = pd.Series(a, index=(pd.Timestamp("1970-01-01") + pd.to_timedelta(x["timestamp"], unit="s")).strftime("%Y-%m-%d"), dtype=float).dropna(); z = z[z > 0]
            return z[~z.index.duplicated(keep="last")]
        except Exception: time.sleep(1 + k)
    return pd.Series(dtype=float)


def rango(x, g, a=99):
    R = np.random.default_rng(20261230); u, i = np.unique(g, return_inverse=True); s, c = np.bincount(i, x), np.bincount(i); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def episodios(c, minimo=252):
    """[(rueda de la señal, máximo de referencia)]"""
    out, mx, espera = [], c[0], False
    for i in range(1, len(c)):
        if c[i] > mx: mx, espera = c[i], False
        elif not espera and c[i] <= NIV[0] * mx:
            espera = True
            if i >= minimo: out.append((i, mx))
    return out


def compras(c, i, mx, h, movil=False):
    """Rueda (contada desde la entrada) en que se compra cada tramo; h+1 = nunca. Señal al cierre, compra al cierre siguiente."""
    s = c[i:i + h + 1]; m = np.maximum(np.maximum.accumulate(s), mx) if movil else mx; out = []
    for n in NIV: k = np.flatnonzero(s <= n * m); out.append(k[0] if len(k) and k[0] < h else h + 1)
    return np.array(out)


def camino(c, K, a, h, ts, ws, lado):
    """Valor de cada rueda (sin la venta final) y parte de la plata ya puesta. c y K desde la rueda a."""
    p, k = c[a:a + h + 1], K[a:a + h + 1] / K[a]; sh, ca, pu = np.zeros(h + 1), np.ones(h + 1), np.zeros(h + 1)
    for t, w in zip(ts, ws):
        if t <= h: sh[t:] += w * k[t] * (1 - lado) / p[t]; ca[t:] -= w; pu[t:] += w
    return sh * p, ca * k, pu


def final(c, K, a, h, ts, ws, lado):
    x, q, pu = camino(c, K, a, h, ts, ws, lado); return ((x[-1] * (1 - lado) + q[-1]) - 1) * 100, ((x + q).min() - 1) * 100, pu[:-1].mean()


def alarma(c, K, a, h, lado):
    p, k = c[a:a + h + 1], K[a:a + h + 1] / K[a]; b = np.flatnonzero(p <= .92 * p[0]); t = b[0] + 1 if len(b) else h
    return ((1 - lado) ** 2 * p[min(t, h)] / p[0] * k[h] / k[min(t, h)] - 1) * 100


def medir(nom, series, h, detalle=False):
    F = []
    for t, (f, c, K) in series.items():
        for i, mx in episodios(c):
            a = i + 1
            if a + h >= len(c): continue
            ts = compras(c, i, mx, h); y = [f[a], t]
            for l in (LADO, 2 * LADO, 0): y += [*final(c, K, a, h, ts, PES, l), *final(c, K, a, h, [0], [1.], l)[:2], final(c, K, a, h, np.arange(12) * 21, np.ones(12) / 12, l)[0]]
            y += [final(c, K, a, h, np.arange(4) * 21, np.ones(4) / 4, LADO)[0], alarma(c, K, a, h, LADO), (K[a + h] / K[a] - 1) * 100, int((ts <= h).sum()), c[a:a + h + 1].min() / mx * 100 - 100]; F.append(y)
    if len(F) < 8: dice(nom, h=h, casos=len(F), pocos=True); return None
    F.sort(key=lambda y: y[0]); f = [y[0] for y in F]; Z = np.array([y[2:] for y in F], float); T, Tm, pu, A, Am, C12 = Z[:, :6].T; T2, _, _, A2, _, C2 = Z[:, 6:12].T; T0, _, _, A0, _, _ = Z[:, 12:18].T; C4, AL, KK, n, prof = Z[:, 18:].T
    g = np.array([int(x[:4]) // 2 for x in f]); w = pu.mean(); FI = w * A + (1 - w) * KK; q = int(len(f) * .7); p5 = lambda x: r2(np.percentile(x, 5)); d = T - A; a = rango(d, g); b = rango(T - FI, g)
    res = lambda x: {"gana": r2(x.mean()), "mediana": r2(np.median(x)), "termina_perdiendo_pct": r2((x < 0).mean() * 100), "peor_5pct": p5(x), "mejor_5pct": r2(np.percentile(x, 95))}
    gana = a[0] > 0 and (T2 - A2)[q:].mean() > 0; cuida = p5(T) >= .75 * p5(A) and b[0] > 0
    dice(nom, h=h, casos=len(f), activos=len({y[1] for y in F}), desde=f[0], hasta=f[-1], bloques=len(set(g)), TRAMOS=res(T), TODO=res(A), CUOTAS_12=res(C12), CUOTAS_4=res(C4), FIJO=res(FI), ALARMA_8=res(AL), letras=r2(KK.mean()))
    dice(nom, h=h, TRAMOS_menos_TODO=r2(d.mean()), rango99=a, le_gana_pct=r2((d > 0).mean() * 100), sin_costo=r2((T0 - A0).mean()), final_30_costo_doble=r2((T2 - A2)[q:].mean()), final_desde=f[q], contra_CUOTAS_12=[r2((T - C12).mean()), rango(T - C12, g)], contra_FIJO=[r2((T - FI).mean()), b],
         plata_puesta_promedio_pct=r2(w * 100), tramos_comprados_pct={k: r2((n == k).mean() * 100) for k in (1, 2, 3, 4)}, bajon_en_el_camino_mediana={"TRAMOS": r2(np.median(Tm)), "TODO": r2(np.median(Am))}, bajon_peor_5pct={"TRAMOS": p5(Tm), "TODO": p5(Am)}, GANA=bool(gana), CUIDA=bool(cuida))
    if detalle:
        for k, nn in ((1, "solo -15"), (2, "hasta -30"), (3, "hasta -45"), (4, "hasta -60")):
            m = n == k
            if m.sum() >= 5: dice(nom, h=h, caida=nn, casos=int(m.sum()), TRAMOS=r2(T[m].mean()), TODO=r2(A[m].mean()))
        for x, y, z in (("antes de 2008", "0", "2008"), ("2008 en adelante", "2008", "9")):
            m = np.array([y <= v < z for v in f])
            if m.sum() >= 5: dice(nom, h=h, tramo=x, casos=int(m.sum()), TRAMOS=r2(T[m].mean()), TODO=r2(A[m].mean()), CUOTAS_12=r2(C12[m].mean()))
    return bool(gana), bool(cuida)


def esperar(nom, series, h=H, paso=63):
    """Plata nueva: cada 63 ruedas, comprar todo ya contra esperar los 4 tramos desde el máximo (que sigue subiendo si el precio sube)."""
    F = []
    for t, (f, c, K) in series.items():
        M = np.maximum.accumulate(c)
        for i in range(252, len(c) - h - 1, paso):
            ts = compras(c, i, M[i], h, True); F.append((f[i], final(c, K, i + 1, h, ts, PES, LADO)[0], final(c, K, i + 1, h, [0], [1.], LADO)[0], (ts <= h).sum()))
    F.sort(key=lambda y: y[0]); T, A, n = np.array([y[1:] for y in F], float).T; g = np.array([int(y[0][:4]) // 2 for y in F])
    dice(nom, plata_nueva=True, casos=len(F), desde=F[0][0], ESPERAR_TRAMOS=r2(T.mean()), COMPRAR_YA=r2(A.mean()), diferencia=r2((T - A).mean()), rango99=rango(T - A, g), esperar_gana_pct=r2((T > A).mean() * 100), nunca_llega_a_comprar_pct=r2((n == 0).mean() * 100), peor_5pct=[r2(np.percentile(T, 5)), r2(np.percentile(A, 5))])


def vuelven(nom, series):
    """De las caídas que llegaron a cada nivel, cuántas volvieron al máximo anterior en 2, 5 y 10 años desde que tocaron el nivel."""
    for j, n in enumerate(NIV):
        o = {}
        for a in (2, 5, 10):
            v = []
            for f, c, K in series.values():
                for i, mx in episodios(c):
                    s = c[i:]; r = np.flatnonzero(s > mx); fin = r[0] if len(r) else len(s); k = np.flatnonzero(s[:fin] <= n * mx)
                    if len(k) and i + k[0] + a * 252 < len(c): v.append(len(r) > 0 and r[0] <= k[0] + a * 252)
            o[f"{a}_años"] = [len(v), r2(np.mean(v) * 100)] if len(v) >= 5 else [len(v), None]
        dice(nom, cae=f"-{round((1 - n) * 100)}%", vuelve_al_maximo_casos_y_pct=o)


def niveles(nom, X, cal, h=H):
    """Comprar al tocar cada nivel (primera vez de cada episodio) contra el promedio del grupo ese mismo día, sin costo."""
    C = X.to_numpy(float); E = {n: [] for n in NIV}
    for j in range(C.shape[1]):
        k = np.flatnonzero(np.isfinite(C[:, j]))
        if len(k) < 300: continue
        c = C[k, j]
        for i, mx in episodios(c):
            s = c[i:]; r = np.flatnonzero(s > mx); fin = r[0] if len(r) else len(s)
            for n in NIV:
                q = np.flatnonzero(s[:fin] <= n * mx)
                if len(q) and i + q[0] + 1 < len(k):
                    a = k[i + q[0] + 1]
                    if cal[a] >= "1990" and a + h < len(C) and np.isfinite(C[a + h, j]): E[n].append((a, j))
    for n, xs in E.items():
        d, ab, g = [], [], []
        for a, j in xs:
            r = (C[a + h] / C[a] - 1) * 100; ab.append(r[j]); d.append(r[j] - np.nanmean(r)); g.append(int(cal[a][:4]) // 2)
        if len(d) >= 20: d, ab = np.array(d), np.array(ab); dice(nom, compra_en=f"-{round((1 - n) * 100)}%", h=h, casos=len(d), gana=r2(ab.mean()), mediana=r2(np.median(ab)), termina_perdiendo_pct=r2((ab < 0).mean() * 100), contra_grupo=r2(d.mean()), rango99=rango(d, np.array(g)), le_gana_al_grupo_pct=r2((d > 0).mean() * 100))


def main():
    from mesa.datos import gratis
    import probar_permutacion as PP
    D = filas(french("F-F_Research_Data_Factors_daily"), 8); fe = np.array([f"{x[:4]}-{x[4:6]}-{x[6:]}" for x in D.index]); m, rf = (D[0] + D[3]).to_numpy() / 100, D[3].to_numpy() / 100
    irx = bajar("^IRX") / 25200; RF = pd.Series(rf, fe)
    def K(f): x = RF.reindex(f); x = x.where(x.notna(), irx.reindex(f).ffill()); return np.cumprod(1 + np.maximum(x.ffill().fillna(0).to_numpy(), 0))
    arma = lambda s: (np.array(s.index), s.to_numpy(float), K(s.index))
    I = {"EEUU_FRENCH": (fe, np.cumprod(1 + m), K(fe))}; dice("DATOS", french=[fe[0], fe[-1]])
    for t in ["QQQ", *PAISES]:
        s = bajar(t)
        if len(s) > 800: I[t] = arma(s)
    V = {"INDICES": medir("INDICES", I, H, True)}
    for h in (252, 1260): medir("INDICES", I, h)
    spy = bajar("SPY"); medir("SOLO_EEUU_FRENCH_1926", {"x": I["EEUU_FRENCH"]}, H, True); medir("SPY_y_QQQ", {"SPY": arma(spy), "QQQ": I["QQQ"]}, H); esperar("SOLO_EEUU_FRENCH_1926", {"x": I["EEUU_FRENCH"]}, paso=21); esperar("SPY", {"x": arma(spy)}, paso=21); esperar("QQQ", {"x": I["QQQ"]}, paso=21); vuelven("INDICES", I); vuelven("SOLO_EEUU_FRENCH_1926", {"x": I["EEUU_FRENCH"]})
    G = np.random.default_rng(20261230); medir("TESTIGO_mercado_mezclado", {k: (fe, np.cumprod(1 + G.permutation(m)), I["EEUU_FRENCH"][2]) for k in range(60)}, H)
    cr = {t: arma(bajar(t)) for t in ("BTC-USD", "ETH-USD")}; medir("CRIPTO", cr, H); vuelven("CRIPTO", cr); esperar("BITCOIN", {"x": cr["BTC-USD"]}, paso=21)
    jp = bajar("^N225"); x = {"x": (np.array(jp.index), jp.to_numpy(float), np.ones(len(jp)))}; medir("JAPON_sin_dividendos_ni_letras", x, H); vuelven("JAPON_sin_dividendos_ni_letras", x)
    cal = [d for d in bajar("^GSPC").index if d >= "1988"]; ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    for nom, tks in (("CEDEARS", ced), ("SP_FUERA", otras)):
        with ThreadPoolExecutor(6) as ex: d = dict(zip(tks, ex.map(lambda t: bajar(t.replace(".", "-")), tks)))
        X = limpiar({t: s for t, s in d.items() if len(s) > 320}, cal); S = {}
        for t in X:
            s = X[t].dropna(); s = s[s.index >= "1989"]
            if len(s) > 800: S[t] = arma(s)
        dice(nom, papeles=len(S)); V[nom] = medir(nom, S, H, True)
        for h in (252, 1260): medir(nom, S, h)
        esperar(nom, S); vuelven(nom, S); niveles(nom, X, cal)
    print("@@ VARA TRAMOS", {"GANA": {k: v and v[0] for k, v in V.items()}, "CUIDA": {k: v and v[1] for k, v in V.items()}, "pasa_GANA": all(v and v[0] for v in V.values()), "pasa_CUIDA": all(v and v[1] for v in V.values())}, flush=True)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
