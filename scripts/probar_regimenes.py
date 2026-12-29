"""29/12/2026 (pedido de Clau, por un tweet de @Dan1ro0): Hidden Markov de 3 estados (calma, tendencia, pánico) para saber cuándo comprar y cuándo esperar.
SOLO PRUEBA, fuentes públicas (Ken French, Yahoo, data912): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. El modelo mira el rendimiento diario del mercado de EE.UU. (French desde 1926; SPY donde French
todavía no publicó). Cada enero se reentrena con los últimos 20 años (mínimo 10) y durante el año solo FILTRA: en cada fecha usa lo sabido ese día.
Estados por movimiento: pánico = el que más se mueve, calma = el que menos, tendencia = el del medio. Hay pánico si su probabilidad pasa 50%.
Se opera al cierre de la rueda siguiente. Costo 0,6% por lado; "doble" = 1,2%.
1) ESPERAR (principal, es la pregunta de Clau): lo que rinde a 60 ruedas comprar sin pánico menos comprar con pánico.
   VARA: rango 99% por años sobre cero en CEDEARs (grupo en partes iguales) Y en el mercado 1937-2001; y mayor que cero en el 30% final de CEDEARs.
   Informan: 20 y 120 ruedas; cada estado; y si esperar a que se vaya el pánico consiguió mejor precio que comprar al empezar.
2) SALIR a letras de EE.UU. mientras hay pánico, contra mantener. Exámenes: mercado 1937-2001 y 2002 a hoy; informa: CEDEARs.
   GANA si con costo doble rinde más por año en los dos. CUIDA si con costo normal la peor caída baja un cuarto o más y cuesta 1 punto por año o menos en los dos.
Informan: estados como en el tweet (pánico = el de peor promedio); regla simple (movimiento de 20 ruedas en el 20% más alto de los últimos 10 años); argentinas.
Testigos: azar (los mismos estados corridos en el tiempo); tramposa (entrenada con toda la historia y sabiendo lo que vino después) tiene que verse mejor.
Límite: CEDEARs = solo papeles que hoy existen; infla el nivel de los dos lados, y sobre todo el rebote de comprar en pánico.
"""
import os, sys, time

import numpy as np
import pandas as pd
from numba import njit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import LADO, bajar_adj, dice, ficha, filas, french, limpiar, panel, r2

K = 3


@njit(cache=False)
def adelante(x, pi, A, mu, s2):
    """Filtro: la fila t usa solo x[0..t]."""
    T = len(x); a = np.zeros((T, K)); ll = 0.0; p = pi.copy()
    for t in range(T):
        m = -1e300; l = np.zeros(K)
        for k in range(K):
            l[k] = -0.5 * (np.log(6.283185307 * s2[k]) + (x[t] - mu[k]) ** 2 / s2[k]); m = max(m, l[k])
        c = 0.0
        for k in range(K): a[t, k] = p[k] * np.exp(l[k] - m); c += a[t, k]
        if c <= 0: a[t] = p; c = 1.0
        a[t] /= c; ll += np.log(c) + m
        for k in range(K):
            p[k] = 0.0
            for i in range(K): p[k] += a[t, i] * A[i, k]
    return a, ll


@njit(cache=False)
def suavizar(a, A):
    """Mira también el futuro: solo para entrenar y para la tramposa."""
    T = len(a); g = a.copy(); X = np.zeros((K, K))
    for t in range(T - 2, -1, -1):
        for j in range(K):
            q = 0.0
            for i in range(K): q += a[t, i] * A[i, j]
            for i in range(K):
                X[i, j] += a[t, i] * A[i, j] * g[t + 1, j] / max(q, 1e-300)
        for i in range(K):
            v = 0.0
            for j in range(K):
                q = 0.0
                for m in range(K): q += a[t, m] * A[m, j]
                v += A[i, j] * g[t + 1, j] / max(q, 1e-300)
            g[t, i] = a[t, i] * v
        g[t] /= g[t].sum()
    return g, X


def entrenar(x, vueltas=300):
    mejor = None; v = x.var()
    for esc in ((.25, .8, 4.), (.4, 1., 2.5), (.15, .5, 6.)):
        pi, A, mu, s2 = np.ones(K) / K, np.full((K, K), .01) + np.eye(K) * .97, np.full(K, x.mean()), v * np.array(esc); ant = -1e300
        for _ in range(vueltas):
            a, ll = adelante(x, pi, A, mu, s2); g, X = suavizar(a, A); n = g.sum(0) + 1e-9
            pi, A = g[0] / g[0].sum(), (X + 1e-6) / (X + 1e-6).sum(1, keepdims=True); mu = (g * x[:, None]).sum(0) / n; s2 = np.maximum((g * (x[:, None] - mu) ** 2).sum(0) / n, v * .01)
            if ll - ant < 1e-3: break
            ant = ll
        if mejor is None or ll > mejor[0]: mejor = (ll, pi, A, mu, s2)
    return mejor[1:]


def estados(x, anios, minimo=10, largo=20):
    """Probabilidades filtradas [calma, tendencia, pánico] por movimiento, y la de pánico según el tweet. Cada año usa solo años anteriores."""
    P = np.full((len(x), K), np.nan); W = np.full(len(x), np.nan); y0 = anios[0]; fichas = {}
    for y in range(y0 + minimo, anios[-1] + 1):
        i = np.flatnonzero((anios >= y - largo) & (anios < y)); h = np.flatnonzero(anios == y)
        if not len(h): continue
        th = entrenar(x[i]); a, _ = adelante(x[i[0]:h[-1] + 1], *th); a = a[-len(h):]; P[h] = a[:, np.argsort(th[3])]; W[h] = a[:, np.argmin(th[2])]
        o = np.argsort(th[3]); fichas[y] = [[r2(th[2][k] * 100), r2(th[3][k] ** .5 * 100), r2(1 / (1 - th[1][k, k]))] for k in o]
    return P, W, fichas


def tramposa(x):
    th = entrenar(x); a, _ = adelante(x, *th); return suavizar(a, th[1])[0][:, np.argmax(th[3])]


def simple(x):
    m = pd.Series(x).rolling(20).std(); return (m > m.rolling(2520, min_periods=1260).quantile(.8)).astype(float).where(m.rolling(2520, min_periods=1260).count() >= 1260).to_numpy()


def dif_rango(f, p, an, G, a=99):
    """Promedio sin pánico menos con pánico, sorteando años enteros."""
    u, i = np.unique(an, return_inverse=True); b = lambda m: (np.bincount(i, f * m), np.bincount(i, m.astype(float))); s0, c0 = b(~p); s1, c1 = b(p); k = G.integers(0, len(u), (10000, len(u)))
    with np.errstate(all="ignore"): z = s0[k].sum(1) / c0[k].sum(1) - s1[k].sum(1) / c1[k].sum(1)
    return [r2(v) for v in np.nanpercentile(z, [(100 - a) / 2, 100 - (100 - a) / 2])]


def futuros(V, h):
    F = np.full(len(V), np.nan); F[:-h - 1] = (V[h + 1:] / V[1:-h] - 1) * 100; return F  # señal al cierre t, compra al cierre t+1


def esperar(nom, V, p, an, azar=False, **ex):
    """p = probabilidad de pánico; V = valor del grupo."""
    out = {}; G = np.random.default_rng(20261229)
    for h in (20, 60, 120):
        F = futuros(V, h); ok = np.isfinite(F) & np.isfinite(p); f, q, a = F[ok], p[ok] > .5, an[ok]; c = int(len(f) * .7)
        if q.sum() < 60 or len(set(a[q])) < 3: dice(nom, h=h, pocos=True, **ex); continue
        d = f[~q].mean() - f[q].mean(); e = f[c:][~q[c:]].mean() - f[c:][q[c:]].mean() if q[c:].any() else np.nan; out[h] = (d, dif_rango(f, q, a, G), e)
        o = dict(dias=len(f), dias_panico_pct=r2(q.mean() * 100), anios_con_panico=len(set(a[q])), sin_panico=r2(f[~q].mean()), con_panico=r2(f[q].mean()), diferencia=r2(d), rango99=out[h][1], final=r2(e), final_desde=int(a[c]),
                 termina_ganando=[r2((f[~q] > 0).mean() * 100), r2((f[q] > 0).mean() * 100)], peor_5pct=[r2(np.percentile(f[~q], 5)), r2(np.percentile(f[q], 5))])
        if azar and h == 60:
            n = len(f); z = [(lambda s: f[~s].mean() - f[s].mean())(np.roll(q, k)) for k in G.integers(120, n - 120, 1000)]; o["azar_corrido"] = [r2(v) for v in np.percentile(z, [2.5, 50, 97.5])]
        dice(nom, h=h, **ex, **o)
    return out


def episodios(nom, V, p, cal, **ex):
    """¿Esperar consiguió mejor precio? Compra al empezar el pánico contra compra al terminar (separados 5 ruedas o menos = uno solo)."""
    q = np.where(np.isfinite(p), p > .5, False); k = np.flatnonzero(q); g = []
    for i in k:
        if g and i - g[-1][1] <= 5: g[-1][1] = i
        else: g.append([i, i])
    r = [(cal[a], b - a + 1, (V[b + 2] / V[a + 1] - 1) * 100) for a, b in g if b + 2 < len(V) and np.isfinite(V[a + 1])]
    if not r: return
    x = np.array([z[2] for z in r]); l = [z for z in r if z[1] >= 10]
    dice(nom, episodios=len(r), **ex, duracion_mediana=r2(np.median([z[1] for z in r])), esperar_salio_mas_barato_pct=r2((x < 0).mean() * 100), precio_al_salir_contra_entrar_promedio=r2(x.mean()), mediana=r2(np.median(x)), largos=len(l), largos_mas_barato_pct=r2(np.mean([z[2] < 0 for z in l]) * 100) if l else None, ultimos=[(z[0], int(z[1]), r2(z[2])) for z in l[-14:]])


def salir(nom, V, p, caja, cal, desde="0", hasta="9", **ex):
    f = np.array(cal); ok = np.flatnonzero(np.isfinite(p) & np.isfinite(V) & (f >= desde) & (f < hasta)); a, z = ok[0], ok[-1]
    r = np.concatenate([[0], V[1:] / V[:-1] - 1]); pos = np.concatenate([[1., 1.], (~(p > .5)).astype(float)[:-2]])  # señal en t, opera al cierre t+1, rinde desde t+2
    s = slice(a + 2, z + 1); r, c, w = r[s], caja[s], pos[s]; mv = np.abs(np.diff(w, prepend=1.)); neto = lambda l: (1 + np.where(w > 0, r, c)) * (1 - mv * l) - 1
    H, N, D, S = ficha(r, c), ficha(neto(LADO), c), ficha(neto(2 * LADO), c), ficha(neto(0), c); g = D["anual"] > H["anual"]; cu = N["peor_caida"] >= .75 * H["peor_caida"] and H["anual"] - N["anual"] <= 1
    dice(nom, SALIR=True, **ex, desde=cal[a + 2], hasta=cal[z], mantener=H, con_modelo=N, sin_costo_anual=S["anual"], doble_anual=D["anual"], movidas_por_anio=r2(mv.sum() / len(r) * 252), afuera_pct=r2((w == 0).mean() * 100), gana=bool(g), cuida=bool(cu)); return bool(g), bool(cu)


def main():
    import probar_permutacion as PP
    from mesa.agentes import anticipadores as AA
    D = filas(french("F-F_Research_Data_Factors_daily"), 8); fe = [f"{x[:4]}-{x[4:6]}-{x[6:]}" for x in D.index]; mk = pd.Series((D[0] + D[3]).to_numpy() / 100, fe); rf = pd.Series(D[3].to_numpy() / 100, fe)
    S = bajar_adj("SPY")
    if len(S) < 6000 or len(mk) < 20000: raise SystemExit(f"Faltan datos: SPY {len(S)}, French {len(mk)}")
    irx = bajar_adj("^IRX"); cola = S.pct_change()[S.index > fe[-1]]; x = pd.concat([mk, cola]); cal = list(x.index); an = np.array([int(f[:4]) for f in cal]); rc = pd.concat([rf, (irx.reindex(S.index).ffill() / 100 / 252)[S.index > fe[-1]]]).fillna(0).clip(lower=0).to_numpy()
    lx = np.log1p(x.to_numpy()); V = np.cumprod(1 + x.to_numpy()); P, W, fi = estados(lx, an); sm = simple(lx); tr = tramposa(lx); p = P[:, 2]
    dice("DATOS", desde=cal[0], french_hasta=fe[-1], hasta=cal[-1], leyenda="[promedio diario %, movimiento diario %, ruedas que dura] de calma, tendencia y pánico", modelos={y: fi[y] for y in (1937, 1960, 1980, 2000, 2008, 2015, 2020, 2026) if y in fi})
    dice("HOY", fecha=cal[-1], calma_tendencia_panico=[r2(v * 100) for v in P[-1]], reparto_pct={n: r2((np.nanargmax(P[np.isfinite(p)], 1) == k).mean() * 100) for k, n in enumerate(("calma", "tendencia", "panico"))})
    T = np.array(cal); corte = lambda q, a, b: np.where((T >= a) & (T < b), q, np.nan)
    # CEDEARs, sobre las mismas fechas
    cs = [f for f in cal if f >= "2000-01-03"]; X = panel(PP.universo("cedears"), cs); R = X.pct_change(fill_method=None); R = R.where(X.shift().notna()); n = R.notna().sum(1); gr = R.mean(1).where(n >= 30).fillna(0); ini = next(f for f in cs if n[f] >= 30)
    VC = pd.Series(np.where(np.array(cs) >= ini, np.cumprod(1 + gr.to_numpy()), np.nan), cs).reindex(cal).to_numpy(); dice("CEDEARS", papeles=X.shape[1], desde=ini)
    e2 = esperar("MERCADO_1937_2001", V, corte(p, "0", "2002"), an, True); esperar("MERCADO_2002_hoy", V, corte(p, "2002", "9"), an, True); e1 = esperar("CEDEARS", VC, np.where(np.isfinite(VC), p, np.nan), an, True)
    for nom, v, m in (("MERCADO", V, np.isfinite(p)), ("CEDEARS", VC, np.isfinite(p) & np.isfinite(VC))):
        for h in (20, 60, 120): F = futuros(v, h); q = np.nanargmax(np.where(np.isfinite(P), P, -1), 1); dice(nom, por_estado=True, h=h, calma_tendencia_panico=[r2(np.nanmean(F[m & (q == k)])) for k in range(3)])
        episodios(nom, v, np.where(m, p, np.nan), cal)
        for k, z in (("como_el_tweet", W), ("regla_simple", sm), ("TRAMPOSA", tr)): esperar(nom, v, np.where(m, z, np.nan), an, modelo=k)
    A, B = salir("MERCADO_1937_2001", V, p, rc, cal, hasta="2002"), salir("MERCADO_2002_hoy", V, p, rc, cal, desde="2002"); salir("CEDEARS", VC, p, rc, cal)
    for k, z in (("como_el_tweet", W), ("regla_simple", sm), ("TRAMPOSA", tr)): salir("MERCADO_1937_2001", V, np.where(np.isfinite(p), z, np.nan), rc, cal, hasta="2002", modelo=k); salir("MERCADO_2002_hoy", V, z, rc, cal, desde="2002", modelo=k); salir("CEDEARS", VC, z, rc, cal, modelo=k)
    v = {"a_cedears": e1[60][1][0] > 0, "a_mercado_1937_2001": e2[60][1][0] > 0, "b_final_cedears": bool(e1[60][2] > 0)}
    print("@@ VARA ESPERAR", {**v, "pasa": all(v.values())}, flush=True); print("@@ VARA SALIR", {"gana": A[0] and B[0], "cuida": A[1] and B[1]}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    Y = limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa); ra = Y.pct_change(fill_method=None).mean(1).fillna(0).to_numpy(); aa = np.array([int(f[:4]) for f in fa]); PA, _, fz = estados(np.log1p(ra), aa, 3, 20); VA = np.cumprod(1 + ra)
    dice("ARGENTINAS", informa=True, papeles=Y.shape[1], desde=fa[0], hoy=[r2(v * 100) for v in PA[-1]], modelo=list(fz.items())[-1]); esperar("ARGENTINAS", VA, PA[:, 2], aa); episodios("ARGENTINAS", VA, PA[:, 2], fa); salir("ARGENTINAS", VA, PA[:, 2], pd.Series(rc, cal).reindex(fa).fillna(0).to_numpy(), fa)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
