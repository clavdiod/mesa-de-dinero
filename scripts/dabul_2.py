"""Dabul 2 (01/01/2027): complementa a la Teoría Dabul v1 en el DESEMPATE entre CEDEARs que la mesa ya propone. Informa: no propone, no vota ni frena.

Prueba: rama claude/teoria-dabul-2 (scripts/resorte_dabul.py, desempate_dabul2.py, resultados/dabul_2.md). Solo, no paga la comisión. Junto con la v1 elige mejor que la v1 sola: con 1.137 empresas
que la teoría no conocía (2003-2026), el 1º de 3 rindió 0,5 puntos más que el promedio de los candidatos en 3 meses (v1 sola 0,4) y el 1º de 5, 0,8 (v1 sola 0,6).

Qué mira, además de las 26 pistas de la v1: lo que el papel se movió DESCONTANDO el mercado y sus pares (resorte de 20 y 60 ruedas, impulso de 250 sin las últimas 20, empuje con volumen)
y el momento (diferencia entre papeles y nervios del promedio). Aprende con los mismos 176 CEDEARs de la v1, 2003 a 2018: el puesto de cada papel a 60 ruedas entre los igual de nerviosos.
Orden final = promedio del puesto de la v1 y del puesto de Dabul 2. Está congelado igual que la v1: si se cambia algo, se sube VERSION_2.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from scripts.aprendiz_sombra import atras, futuro, puesto, rol

VERSION_2, H = "1", 60


def _puesto(X, ok): return puesto(np.where(ok, X, np.nan))


def sobra(C):
    """Lo que se movió cada papel descontando los movimientos comunes, en desvíos propios. Cada 20 ruedas se recalcula, solo con las 250 anteriores."""
    with np.errstate(all="ignore"): r = np.clip(np.log(C / atras(C, 1)), -.4, .4)
    T, N = r.shape; out, prop = np.full((T, N), np.nan), np.full((T, N), np.nan)
    for a in range(251, T, 20):
        w = r[a - 250:a]; j = np.flatnonzero((np.isfinite(w).sum(0) >= 245) & ((w != 0).sum(0) >= 150)); j = j[np.nanstd(w[:, j], axis=0) > 1e-4]
        if len(j) < 15: continue
        w = np.nan_to_num(w[:, j]); m, s = w.mean(0), w.std(0); Z = (w - m) / s; k = 5 if len(j) >= 100 else 1
        V = np.linalg.svd(np.clip(Z, -5, 5), full_matrices=False)[2][:k].T; F = Z @ V; B = np.linalg.lstsq(F, Z, rcond=None)[0]; e = Z - F @ B; se = np.maximum(e.std(0), .1)
        b = slice(a, min(T, a + 20)); x = r[b][:, j]; z = (np.nan_to_num(x) - m * np.isfinite(x)) / s; g = (z - (z @ V) @ B) / se; donde = np.ix_(np.arange(b.start, b.stop), j)
        out[donde] = np.clip(np.where(np.isfinite(x), g, 0), -8, 8); prop[donde] = e.var(0)
    return out, prop


def extras(P):
    """Las 8 pistas que suma Dabul 2."""
    C, V = P["C"], P["V"]; e, prop = sobra(C); s = lambda x, n: rol(x, n, "sum"); col = lambda x: np.repeat(np.asarray(x)[:, None], C.shape[1], 1)
    with np.errstate(all="ignore"):
        rel = np.clip(np.log((V + 1) / (atras(rol(V, 60, "mean"), 1) + 1)), -2, 2); a20, imp = s(e, 20), atras(s(e, 230), 20); ok = np.isfinite(a20) & np.isfinite(imp)
        f20 = np.log(C / atras(C, 20)); n = np.isfinite(f20).sum(1); dis = pd.Series(np.where(n >= 15, np.nanstd(np.clip(f20, -1, 1), axis=1), np.nan)); med = lambda x: x.rolling(1000, min_periods=500).median()
        vi = pd.Series(np.nanmean(np.clip(np.log(C / atras(C, 1)), -.4, .4), axis=1)).rolling(20).std()
        return {"resorte de 20": -a20, "resorte de 60": -s(e, 60), "impulso": imp, "combo": _puesto(imp, ok) + _puesto(-a20, ok), "empuje": s(e * np.maximum(rel, 0), 60),
                "diferencia entre papeles": col(dis / med(dis)), "nervios del promedio": col(vi / med(vi)), "parte propia": prop}


def entre_parecidos(R, C, ok):
    """Puesto del rendimiento entre los papeles igual de nerviosos ese día (5 grupos)."""
    with np.errstate(all="ignore"): s1 = rol(np.log(C / atras(C, 1)), 250, "std")
    ok = ok & np.isfinite(R) & np.isfinite(s1); g = np.where(ok, np.ceil(_puesto(s1, ok) * 5), 0); U = np.full(R.shape, np.nan)
    for q in range(1, 6): m = g == q; U = np.where(m & (m.sum(1)[:, None] >= 5), puesto(np.where(m, R, np.nan)), U)
    return U


def tabla(P, spy, pistas):
    """(datos, filas completas) de todo el panel: 26 pistas de la v1 + 8."""
    X = np.stack([*pistas(P, spy).values(), *extras(P).values()], 2).astype(np.float32); return X, np.isfinite(X).all(2)


def aprender(P, tks, fechas, spy, escuela, pistas):
    """Siempre con la misma escuela, y solo con ella: los movimientos comunes también se sacan entre esos papeles."""
    j = np.flatnonzero(np.isin(tks, escuela)); P = {k: v[:, j] for k, v in P.items()}; X, ok = tabla(P, spy, pistas); fe = np.array(fechas); ok &= ((fe >= "2003") & (fe < "2019"))[:, None]; Y = entre_parecidos(futuro(P, {"entrada": "O"}), P["C"], ok)
    m = ok & np.isfinite(Y) & (np.arange(len(fe)) % 5 == 0)[:, None]
    if m.sum() < 50000: raise RuntimeError(f"pocos casos para Dabul 2: {int(m.sum())}")
    return HistGradientBoostingRegressor(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, early_stopping=False, random_state=1).fit(X[m], Y[m])


def juntar(chance, nota):
    """Promedio de los dos puestos (más alto = mejor). Solo papeles que tienen los dos."""
    a, b = np.asarray(chance, float), np.asarray(nota, float); ok = np.isfinite(a) & np.isfinite(b); f = lambda x: pd.Series(np.where(ok, x, np.nan)).rank(pct=True).to_numpy(); return f(a) + f(b)


def orden(P, tks, fechas, spy, escuela, pistas, chance):
    """Tickers del mejor al peor en la última rueda. chance = {ticker: chance de suba según la v1}."""
    mod = aprender(P, tks, fechas, spy, escuela, pistas); X, ok = tabla(P, spy, pistas); nota = np.full(len(tks), np.nan); j = np.array([i for i, t in enumerate(tks) if ok[-1, i] and t in chance], int)
    if len(j) < 100: raise RuntimeError(f"pocos papeles para Dabul 2: {len(j)}")
    nota[j] = mod.predict(X[-1, j]); z = juntar([chance.get(t, np.nan) for t in tks], nota); return [tks[i] for i in np.argsort(-np.where(np.isfinite(z), z, -9), kind="stable") if np.isfinite(z[i])]
