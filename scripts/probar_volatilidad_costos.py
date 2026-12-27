"""26/12/2026 (pedido de Clau, por la guía "Million Dollar AI Trading Agents"): ¿sirven sus dos ideas en ALGÚN activo?
SOLO PRUEBA, solo fuentes públicas: sin IOL, sin IA, sin la base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados. Precios diarios, 10 años; ARG en dólares CCL, CEDEARs con el precio de EE.UU. 0,6% por punta.
Primer tramo = 70% inicial; tramo final = 30%.
A. PAPEL POR PAPEL (el que quedó entero: 1.500 ruedas o más; ARG además US$ 100.000 por día en el último año)
   vol:    tener min(1, volatilidad típica del papel / volatilidad de 30 ruedas); típica = mediana de lo ya visto. Cambia solo si difiere 5 puntos.
   agente: las nueve ideas de la guía en ruedas diarias, votando, por min(1, 30% / volatilidad anual), con la misma espera de 5 puntos.
   Vara: Sharpe neto menos Sharpe de mantener. Tener menos siempre lo mismo NO cambia el Sharpe, así que mide si acierta CUÁNDO tener menos.
   Se decide al cierre y se opera al cierre siguiente.
   Un papel "da" si mejora en los DOS tramos y le gana a 95 de 100 historias corridas en el tiempo (misma exposición, fechas cambiadas).
   Suerte: cuántos "dan" en las historias corridas (todas juntas, así los papeles se siguen moviendo juntos).
   ¿Elegir sirve?: entre los que mejoraron en el primer tramo, cuántos mejoran en el final, contra los que no.
B. EN LAS COMPRAS DE LA MESA: monto igual / como la mesa hoy (aprox.: 1 / ATR de 14) / guía (min(1, típica / vol de 30)).
C. ACIERTO MÍNIMO = 50% + costo / (2 x movimiento típico): por plazo; y si las compras que piden menos acierto rinden más.
Controles: "adivina" (usa la volatilidad FUTURA) tiene que mejorar más que vol; Bitcoin con 0,1% por orden, como la guía.
Límites: solo papeles que hoy existen, sin dividendos, sin diferencia entre puntas; el tramo final no es virgen para las reglas de la mesa.
"""
import json, os, sys, time
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
import probar_cuatro_controles as CC
from probar_permutacion import atras, rol, unicas

PUNTA, NC = 0.006, 300
r2 = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v), n)


def retornos(C):
    with np.errstate(all="ignore"):
        return np.clip(C / atras(C, 1) - 1, -.6, .6)


def banda(W, b=.05):
    """Cambia solo si lo deseado difiere b o más de lo que tiene, o si quiere salir del todo."""
    E = np.zeros_like(W); h = np.zeros(W.shape[1])
    for t in range(len(W)):
        w = np.nan_to_num(W[t]); h = np.where((np.abs(w - h) >= b) | ((w == 0) & (h > 0)), w, h); E[t] = h
    return E


def w_vol(C, futura=False):
    v = rol(retornos(C), 30, "std")
    x = np.full_like(v, np.nan)
    if futura: x[:-31] = v[31:]
    else: x = v
    tip = pd.DataFrame(v).expanding(120).median().to_numpy()
    with np.errstate(all="ignore"):
        return np.minimum(1, tip / x)


def w_agente(C, anual=252):
    m = lambda n: rol(C, n, "mean")
    def quiebre(a, b):
        s = np.full_like(C, np.nan); s[C >= rol(C, a, "max")] = 1; s[C <= rol(C, b, "min")] = 0
        return pd.DataFrame(s).ffill().fillna(0).to_numpy()
    with np.errstate(all="ignore"):
        salto = pd.DataFrame((C / atras(C, 1) > 1.05) * 1.0).rolling(3, min_periods=1).max().to_numpy()
        v = [C > m(50), C > m(100), C > m(7), m(3) > m(14), m(7) > m(30), quiebre(7, 4), quiebre(14, 7), C > atras(C, 60), salto]
        votos = np.mean([np.asarray(x, float) for x in v], axis=0)
        W = votos * np.minimum(1, .30 / (rol(retornos(C), 30, "std") * np.sqrt(anual)))
    W[:100] = np.nan
    return W


def neto(E, R, punta, dem=2):
    """E decidida al cierre de t rinde desde t+dem (dem=2: se compra al cierre siguiente)."""
    H = np.zeros_like(E); H[dem:] = E[:-dem]
    return H * R - np.abs(np.diff(H, axis=0, prepend=0)) * punta


def shp(X, anual=252):
    with np.errstate(all="ignore"):
        return np.nanmean(X, 0) / np.nanstd(X, 0) * np.sqrt(anual)


def caida(x):
    v = np.cumprod(1 + np.nan_to_num(x)); return float((v / np.maximum.accumulate(np.r_[1, v])[1:] - 1).min() * 100)


def papel_por_papel(nombre, W, C, tks, lo, punta, anual=252, dem=2):
    T = len(C); corte = lo + int((T - lo) * .7)
    R = retornos(C); R = np.where(np.isfinite(R), R, 0.0)
    E = banda(W); val = np.isfinite(C[lo - 1]); E, R, tk = E[:, val], R[:, val], [t for t, v in zip(tks, val) if v]
    def dif(E_):
        N = neto(E_, R, punta, dem)
        return N, [shp(N[a:b], anual) - shp(R[a:b], anual) for a, b in ((lo, corte), (corte, T), (lo, T))]
    N, (d1, d2, d) = dif(E)
    rng = np.random.default_rng(20261226); L = T - lo
    ks = rng.integers(60, L - 60, NC); Z1, Z2, Z = [], [], []
    for k in ks:
        Q = E.copy(); Q[lo - dem:] = np.roll(E[lo - dem:], k, axis=0)
        _, (a, b, c) = dif(Q); Z1.append(a); Z2.append(b); Z.append(c)
    Z1, Z2, Z = np.array(Z1), np.array(Z2), np.array(Z)
    p = (1 + (Z >= d).sum(0)) / (1 + NC)
    da = (d1 > 0) & (d2 > 0) & (p <= .05)
    pz = np.array([(Z >= z).mean(0) for z in Z]); naz = ((Z1 > 0) & (Z2 > 0) & (pz <= .05)).sum(1)
    exp = E[lo:].mean(0); fijo = exp * R; an = lambda x: ((1 + x).prod(0) ** (anual / len(x)) - 1) * 100
    g, gm, gf = an(N[lo:]), an(R[lo:]), an(fijo[lo:])
    dd = np.array([caida(N[lo:, j]) for j in range(len(tk))]); ddm = np.array([caida(R[lo:, j]) for j in range(len(tk))]); ddf = np.array([caida(fijo[lo:, j]) for j in range(len(tk))])
    ord_ = np.argsort(p)[:0] if not da.any() else sorted(np.flatnonzero(da), key=lambda j: -min(d1[j], d2[j]))
    con = lambda m: r2(100 * (d2[m] > 0).mean(), 0) if m.any() else None
    md = lambda x: r2(np.median(x))
    out = {"idea": nombre, "papeles": len(tk), "mejora_sharpe_mediana": [md(d1), md(d2)], "mejoran_pct": [r2(100 * (d1 > 0).mean(), 0), r2(100 * (d2 > 0).mean(), 0)],
           "final_si_mejoro_antes_pct": con(d1 > 0), "final_si_no_mejoro_antes_pct": con(d1 <= 0),
           "corr_tramos": r2(pd.Series(d1).rank().corr(pd.Series(d2).rank())) if len(tk) > 5 else None,
           "dan": int(da.sum()), "dan_por_suerte": {"promedio": r2(naz.mean(), 1), "p95": r2(np.percentile(naz, 95), 0)}, "p_conteo": r2((1 + (naz >= da.sum()).sum()) / (1 + NC), 3),
           "p_mejora_mediana": r2((1 + (np.median(Z, 1) >= np.median(d)).sum()) / (1 + NC), 3),
           "exposicion_mediana": md(exp), "anual_mediana": {"idea": md(g), "misma_exposicion_fija": md(gf), "mantener": md(gm)},
           "ganan_mas_que_mantener_pct": r2(100 * (g > gm).mean(), 0), "caida_mediana": {"idea": md(dd), "misma_exposicion_fija": md(ddf), "mantener": md(ddm)},
           "rotacion_anual": md(np.abs(np.diff(E[lo:], axis=0)).sum(0) / (L / anual)),
           "lista": [[tk[j], r2(d1[j]), r2(d2[j]), r2(p[j], 3), r2(g[j], 1), r2(gm[j], 1), r2(dd[j], 0), r2(ddm[j], 0)] for j in ord_][:25]}
    print("@@A", json.dumps(out, ensure_ascii=False), flush=True)
    return out


def compras(cual, nombre, P, S, h, fechas, entrada, monto, lo, ideas):
    T = len(fechas); corte = lo + int((T - lo) * .7); C = P["C"]
    F = CC.futuro(P, h, entrada, monto); S = S.copy(); S[:lo] = False
    d, j = unicas(S, F, h)
    with np.errstate(all="ignore"):
        grupo = np.nanmean(F, axis=1)
    g = F[d, j] - 1.2; x = g - grupo[d]
    atr, vol, tip, mov = (z[d, j] for z in ideas(h))
    ok = np.isfinite(atr) & np.isfinite(vol) & np.isfinite(tip) & np.isfinite(mov) & (atr > 0) & (vol > 0) & (mov > 0)
    d, j, g, x, atr, vol, tip, mov = (z[ok] for z in (d, j, g, x, atr, vol, tip, mov))
    A, B = d + h < corte, d >= corte
    if A.sum() < 20 or B.sum() < 20:
        print("@@B", cual, json.dumps({"regla": nombre, "compras": [int(A.sum()), int(B.sum())], "sin": "pocas"})); return
    pesos = {"igual": np.ones(len(g)), "mesa_atr": 1 / atr, "guia_vol": np.minimum(1, tip / vol)}
    mes = np.array([fechas[k][:7] for k in d]); rng = np.random.default_rng(1)
    def res(w, m, y=g):
        c = w[m] * y[m] / w[m].mean(); q = np.sort(c)[: max(1, len(c) // 20)]
        return c.mean(), c.mean() / c.std(), q.mean()
    def rango(w, m):
        u = np.unique(mes[m]); idx = {k: np.flatnonzero(m & (mes == k)) for k in u}; v = []
        for _ in range(1000):
            i = np.concatenate([idx[k] for k in rng.choice(u, len(u))]); c1 = w[i] * g[i] / w[i].mean(); v.append([c1.mean() - g[i].mean(), c1.mean() / c1.std() - g[i].mean() / g[i].std()])
        return [[r2(a), r2(b)] for a, b in np.percentile(v, [5, 95], axis=0).T]
    out = {"regla": nombre, "plazo": h, "compras": [int(A.sum()), int(B.sum())], "monto": {}}
    for k, w in pesos.items():
        out["monto"][k] = {t: dict(zip(("neto", "neto_sobre_desvio", "peor5"), map(r2, res(w, m)))) for t, m in (("primero", A), ("final", B))}
        if k != "igual": out["monto"][k]["dif_final_rango90_neto_y_ratio"] = rango(w, B)
    out["parecido_mesa_guia"] = r2(pd.Series(1 / atr).rank().corr(pd.Series(pesos["guia_vol"]).rank()))
    pide = 50 + 100 * 1.2 / (2 * mov); q = np.quantile(pide[A], [1 / 3, 2 / 3]); gr = np.digitize(pide, q)
    tab = lambda m: {"n": int(m.sum()), "pide": r2(np.median(pide[m]), 1), "acierta": r2(100 * (g[m] + 1.2 > 0).mean(), 1), "neto": r2(g[m].mean()), "contra_grupo": r2(x[m].mean()), "desvio": r2(g[m].std(), 1)} if m.sum() >= 10 else {"n": int(m.sum())}
    out["acierto_minimo"] = {n: {"primero": tab(A & s), "final": tab(B & s)} for n, s in (("pide_poco", gr == 0), ("medio", gr == 1), ("pide_mucho", gr == 2), ("guia_55_o_menos", pide <= 55))}
    print("@@B", cual, json.dumps(out, ensure_ascii=False), flush=True)


def despues(cual, nombre, P, S, h, fechas, entrada, monto, lo, ideas):
    """Agregado DESPUÉS de la primera corrida: las compras que piden 55% o menos, contra TODOS los papeles que ese día también pedían 55% o menos.
    Si la ventaja desaparece, no la pone la regla: es que los papeles movidos que hoy existen son los que sobrevivieron."""
    T = len(fechas); corte = lo + int((T - lo) * .7); F = CC.futuro(P, h, entrada, monto); S = S.copy(); S[:lo] = False
    mov = ideas(h)[3]
    with np.errstate(all="ignore"):
        F55 = np.where(50 + 60 / mov <= 55, F, np.nan); g_t = np.nanmean(F, axis=1); g_55 = np.nanmean(F55, axis=1)
    d, j = unicas(S, F55, h); g = F[d, j] - 1.2; x = g - g_55[d]; mes = np.array([fechas[k][:7] for k in d]); rng = np.random.default_rng(2)
    out = {"regla": nombre, "plazo": h}
    for t, m, sl in (("primero", d + h < corte, slice(lo, corte - h)), ("final", d >= corte, slice(corte, T))):
        if m.sum() < 20: out[t] = {"n": int(m.sum())}; continue
        idx = [np.flatnonzero(m & (mes == u)) for u in np.unique(mes[m])]
        b = [np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))]) for _ in range(1000)]
        out[t] = {"n": int(m.sum()), "papeles": len(set(j[m])), "neto": r2(g[m].mean()), "mediana": r2(np.median(g[m])), "neto_sin_5_mejores": r2(np.sort(g[m])[:-5].mean()),
                  "contra_movidos": r2(x[m].mean()), "rango90": [r2(v) for v in np.percentile([x[i].mean() for i in b], [5, 95])],
                  "movidos_menos_grupo_cualquier_dia": r2(np.nanmean((g_55 - g_t)[sl]))}
    print("@@D", cual, json.dumps(out, ensure_ascii=False), flush=True)


def ideas_de(P):
    C, H, L = P["C"], P["H"], P["L"]; pc = atras(C, 1)
    with np.errstate(all="ignore"):
        tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))); atr = rol(tr, 14, "mean") / C
        vol = rol(retornos(C), 30, "std"); tip = pd.DataFrame(vol).expanding(120).median().to_numpy()
        return lambda h: (atr, vol, tip, rol(np.abs(C / atras(C, h) - 1) * 100, 252, "mean"))


def analizar(cual, P, tks, fechas, reglas, entrada, monto, lo_regla=None):
    C, V = P["C"], P["V"]; T = len(C); lo = 260
    with np.errstate(all="ignore"):
        liq = np.nanmedian((C * V)[-252:], 0) >= monto
    n = np.isfinite(C).sum(0); sirve = (n >= 1500) & liq & ((V[-252:] > 0).mean(0) > .9)
    # todos en la misma ventana: desde donde existe el 90% de los que sirven
    ini = np.array([np.flatnonzero(np.isfinite(C[:, k]))[0] if n[k] else T for k in range(len(tks))])
    lo = max(lo, int(np.quantile(ini[sirve], .9)) + 160); sirve &= ini + 160 <= lo
    Cs, ts = C[:, sirve], [t for t, s in zip(tks, sirve) if s]
    print("@@", json.dumps({"grupo": cual, "papeles": len(tks), "enteros": len(ts), "ruedas": T, "ventana": [fechas[lo], fechas[lo + int((T - lo) * .7)], fechas[-1]]}), flush=True)
    for nom, W in (("vol", w_vol(Cs)), ("agente", w_agente(Cs)), ("CONTROL adivina", w_vol(Cs, True))):
        papel_por_papel(f"{cual} {nom}", W, Cs, ts, lo, PUNTA)
    for nom, W in (("vol", w_vol(Cs)), ("agente", w_agente(Cs))):
        papel_por_papel(f"{cual} {nom} SIN COSTO", W, Cs, ts, lo, 0.0)
    pl = {}
    for h in (5, 10, 20, 40, 60):
        with np.errstate(all="ignore"):
            m = np.nanmean(np.abs(Cs[h:] / Cs[:-h] - 1)[-1260:] * 100, axis=0)
        p = 50 + 120 / (2 * m); pl[h] = {"movimiento_mediana": r2(np.median(m), 1), "acierto_minimo": [r2(v, 1) for v in np.percentile(p, [10, 50, 90])]}
    print("@@C", cual, json.dumps(pl), flush=True)
    idf = ideas_de(P)
    for k, (S, h) in reglas.items():
        compras(cual, k, P, S, h, fechas, entrada, monto, (lo_regla or {}).get(k, 260), idf)
        despues(cual, k, P, S, h, fechas, entrada, monto, (lo_regla or {}).get(k, 260), idf)


def correr(cual):
    from mesa.datos import gratis
    if cual == "btc":
        x = gratis.yahoo_ohlcv("BTC-USD", "10y"); C = np.array([[y["c"]] for y in x]); print("@@", len(x), x[0]["fecha"], x[-1]["fecha"])
        for nom, W in (("agente", w_agente(C, 365)), ("vol", w_vol(C))):
            for pu, dem in ((.001, 1), (.006, 2)):
                papel_por_papel(f"BTC {nom} {pu*100}%", W, C, ["BTC"], 260, pu, 365, dem)
        return
    if cual == "arg":
        from mesa.agentes import anticipadores as AA
        acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10)
        cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fechas = sorted(cu[cu >= len(acc) * .4].index)
        P, tks = PP.panel(acc, fechas)
        reg = {"rebote": (PP.s_rebote(P), 63), "panico": (PP.s_panico(P), 63), "anticipador_arg": (CC.anticipador_arg(acc, merv, rp, ccl, fechas, tks), 20)}
        reg.update(CC.reglas_comunes(P)); analizar(cual, P, tks, fechas, reg, "C", 1e5, {"anticipador_arg": 750})
    else:
        ser = PP.bajar(PP.universo("cedears")); spy = gratis.yahoo_ohlcv("SPY", "10y"); fechas = [x["fecha"] for x in spy]
        P, tks = PP.panel(ser, fechas); se = lambda s: pd.Series(dict(gratis.yahoo(s, "10y")), dtype=float).reindex(fechas).ffill().to_numpy()
        reg = {**CC.reglas_cazador(P), "wallstreet": (CC.regla_wallstreet(P, se("SPY"), se("^VIX"), se("^TNX")), 60), "panico": (PP.s_panico(P), 63)}
        reg.update(CC.reglas_comunes(P)); analizar(cual, P, tks, fechas, reg, "O", 0.0)


if __name__ == "__main__":
    t0 = time.time(); correr(sys.argv[1]); print("segundos", round(time.time() - t0))
