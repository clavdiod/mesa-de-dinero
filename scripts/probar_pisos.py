"""2/1/2027 (Clau, tweet de @_zheergen "5 indicadores para comprar el piso"). SOLO PRUEBA. NO mezclar en main. Yahoo, data912, listas de Wikipedia: sin IOL, sin IA, sin la base de la mesa.
Smart Money Concepts ya se probó (alblanz, 28/12) y los quiebres de soporte también: no se repiten. Faltaban Vix Fix, WaveTrend y UT Bot.

Definido ANTES de mirar resultados; no se ajusta. Fórmulas y números de fábrica de los indicadores de TradingView; entre corchetes, lo que se completó. Velas diarias.
  VIXFIX: (máximo cierre de 22 ruedas - mínimo de hoy) / ese máximo. Pánico = arriba de su media de 20 más 2 desvíos (el código publicado; el gráfico de la página usa 1,8), o del 85% de su máximo de 50 ruedas. Compra el primer día de pánico.
  VIXFIX_FIN: compra el primer día en que el pánico se apaga [no se compra la caída en curso].
  WAVETREND (10, 21): la línea rápida cruza arriba de la lenta viniendo de sobrevendido (-53).
  WT_DIVERGENCIA: ese cruce, con precio más bajo que en el cruce sobrevendido anterior [hasta 60 ruedas antes] y el indicador más alto.
  UTBOT (1 ATR de 10): compra cuando el cierre cruza arriba de su línea y vende cuando la cruza para abajo (se mide con su propia salida).
  JUNTOS: compra de UTBOT con pánico del Vix Fix y cruce del WaveTrend en las últimas [10] ruedas, como sugiere el tweet.
Compra en la apertura siguiente (argentinas, al cierre siguiente). 1,2% ida y vuelta. Un caso por papel cada 20 ruedas (UTBOT: una compra por vez).
VARA, por regla: neto, a 20 ruedas (UTBOT con su salida), contra el grupo en las mismas ruedas, rango 99% (son seis) por semestres sobre cero y positivo en el 30% final, en los DOS exámenes:
  CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002. Con menos de 100 casos no se decide.
Lo que el indicador agrega: contra papeles que cayeron parecido (mismo décimo de suba o baja de 20 ruedas ese día), sin comisión.
¿AGARRA EL PISO?: de cada 100 compras, cuántas después cerraron 10% o más abajo en 60 ruedas, contra los que cayeron parecido.
Informan: 5 y 60 ruedas; papel arriba o abajo de su media de 200; con el SPY en pánico; S&P 400, CEDEARs 2002-2016, argentinas; el Vix Fix sobre el propio SPY desde 1993.
Testigos: "tramposa" (mira el futuro) tiene que pasar; el mercado inventado no. Límite: solo papeles que hoy existen, lo que favorece a comprar caídas (las que quebraron no están)."""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from probar_retroceso_sano import lista

COM, r2 = 1.2, A.r2
REG = ("VIXFIX", "VIXFIX_FIN", "WAVETREND", "WT_DIVERGENCIA", "UTBOT", "JUNTOS")
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
ema = lambda X, n: pd.DataFrame(X).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def vixfix(L, C):
    m = rol(C, 22, "max"); w = (m - L) / m * 100
    sd = pd.DataFrame(w).rolling(20, min_periods=20).std(ddof=0).to_numpy()
    p = (w >= rol(w, 20, "mean") + 2.0 * sd) | (w >= .85 * rol(w, 50, "max"))
    return p & np.isfinite(rol(w, 50, "max"))


def utbot(H, L, C, a=1.0, n=10):
    pc = atras(C, 1); tr = np.fmax(H, pc) - np.fmin(L, pc); at = pd.DataFrame(tr).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().to_numpy() * a
    s = np.full(C.shape, np.nan); buy, sell = np.zeros(C.shape, bool), np.zeros(C.shape, bool)
    for t in range(1, len(C)):
        c, c1, p, k = C[t], C[t - 1], s[t - 1], at[t]
        q = np.where((c > p) & (c1 > p), np.fmax(p, c - k), np.where((c < p) & (c1 < p), np.fmin(p, c + k), np.where(c > p, c - k, c + k)))
        s[t] = np.where(np.isfinite(k), np.where(np.isfinite(p), q, c - k), np.nan)
        buy[t], sell[t] = (c > s[t]) & (c1 <= p), (c < s[t]) & (c1 >= p)
    return buy, sell


def senales(P):
    H, L, C = P["H"], P["L"], P["C"]
    with np.errstate(all="ignore"):
        p = vixfix(L, C); pv = np.vstack([np.zeros((1, C.shape[1]), bool), p[:-1]])
        ap = (H + L + C) / 3; e = ema(ap, 10); d = pd.DataFrame(np.abs(ap - e)).ewm(span=10, adjust=False).mean().to_numpy(); ci = np.where(d > 0, (ap - e) / (.015 * d), 0.); ci[~np.isfinite(e)] = np.nan
        w1 = ema(ci, 21); w2 = rol(w1, 4, "mean"); x = (w1 > w2) & (atras(w1, 1) <= atras(w2, 1)) & (atras(w1, 1) <= -53); mn, wm = rol(L, 5, "min"), rol(w1, 5, "min"); dv = np.zeros(C.shape, bool)
        for j in range(C.shape[1]):
            u = None
            for t in np.flatnonzero(x[:, j]):
                if u is not None and 5 <= t - u <= 60: dv[t, j] = mn[t, j] < mn[u, j] and wm[t, j] > wm[u, j]
                u = t
        b, s = utbot(H, L, C); hace = lambda m: rol(m.astype(float), 10, "max") > 0
    return {"VIXFIX": p & ~pv, "VIXFIX_FIN": pv & ~p, "WAVETREND": x, "WT_DIVERGENCIA": dv, "UTBOT": b, "JUNTOS": b & hace(p) & hace(x)}, s, p


def rango(x, sem, R, p=99, n=4000):
    u, inv = np.unique(sem, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (n, len(u))); q = (100 - p) / 2
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [q, 100 - q])]


def por_grupo(X, q, n):
    """Promedio de X entre los papeles del mismo grupo q ese día."""
    Y = np.full(X.shape, np.nan)
    for g in range(1, n + 1):
        m = q == g; v = np.nanmean(np.where(m, X, np.nan), axis=1); Y = np.where(m, v[:, None], Y)
    return Y


def medir(nom, P, fe, desde="0", hasta="9", panico=None):
    S, sell, _ = senales(P); C = P["C"]; T, N = C.shape; X = P[PP.OPC["entrada"]]; R = np.random.default_rng(20270102); a, z = max(260, int(np.searchsorted(fe, desde))), min(T - 2, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}
    F = {h: PP.futuro(P, h) for h in (20, 5, 60)}; op = np.isfinite(PP.futuro(P, 2))
    with np.errstate(all="ignore"):
        I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum(); G = {h: np.nanmean(F[h], axis=1) for h in F}; r20 = C / atras(C, 20) - 1; q = np.ceil(pd.DataFrame(np.where(op, r20, np.nan)).rank(axis=1, pct=True).to_numpy() * 10); GP = {h: por_grupo(F[h], q, 10) for h in F}
        mn = np.full((T, N), np.nan); mn[:T - 61] = np.lib.stride_tricks.sliding_window_view(C, 60, axis=0)[1:T - 60].min(-1) / X[1:T - 60] - 1; cae = np.where(np.isfinite(mn) & op, (mn <= -.10).astype(float), np.nan); caeg = por_grupo(cae, q, 10); arriba = C > rol(C, 200, "mean")
    S["tramposa"] = (F[20] > G[20][:, None]) & (np.arange(T)[:, None] % 5 == 0); dice(nom, {"papeles": N, "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z], "normal_20": r2(np.nanmean(F[20][a:z]))})
    var = [(k, S[k]) for k in S] + [(k + cual, S[k] & m) for k in ("VIXFIX", "VIXFIX_FIN", "WAVETREND") for cual, m in ((" arriba de la media de 200", arriba), (" abajo de la media de 200", ~arriba), (" con el SPY en pánico", None if panico is None else panico[:, None])) if m is not None]
    for k, s0 in var:
        s = s0.copy(); s[:a] = False; s[z:] = False; f = {"regla": k}
        for h in F:
            d, j = PP.unicas(s, F[h], 20)
            if len(d) < 20: f[h] = {"pocos": len(d)}; continue
            y = F[h][d, j]; g = y - G[h][d] - COM; v = y - GP[h][d, j]; ok = np.isfinite(v); fi = d >= corte
            f[h] = {"n": len(d), "neto": r2(y.mean() - COM), "ganan": r2((y > COM).mean() * 100), "contra_grupo": r2(g.mean()), "rango99": rango(g, sem[d], R), "final": [int(fi.sum()), r2(g[fi].mean()) if fi.any() else None], "contra_los_que_cayeron_igual_sin_comision": [r2(v[ok].mean()), rango(v[ok], sem[d][ok], R)], "sin_5pct_mejores": r2(np.sort(g)[: -max(1, len(g) // 20)].mean())}
        d, j = PP.unicas(s, F[20], 20); ok = np.isfinite(cae[d, j]) & np.isfinite(caeg[d, j]); d, j = d[ok], j[ok]
        if len(d) >= 20: f["cae_10_mas_en_60"] = [r2(cae[d, j].mean() * 100), r2(caeg[d, j].mean() * 100)]; f["dif_cae"] = rango((cae - caeg)[d, j] * 100, sem[d], R)
        pr = f[20]
        if k == "UTBOT":
            o = []
            for j in range(N):
                v, lib = np.flatnonzero(sell[:, j]), -1
                for t in np.flatnonzero(s[:, j]):
                    i = np.searchsorted(v, t + 1)
                    if t < lib or not op[t, j] or i >= len(v) or v[i] >= T - 1: continue
                    e = v[i]; lib = e; o.append((t, (X[e + 1, j] / X[t + 1, j] - 1) * 100, (np.exp(I[e] - I[t]) - 1) * 100, e - t))
            o = np.array(o, float)
            if len(o) >= 20:
                t = o[:, 0].astype(int); g = o[:, 1] - o[:, 2] - COM; fi = t >= corte
                pr = f["con_su_salida"] = {"n": len(o), "neto": r2(o[:, 1].mean() - COM), "sin_comision": r2(o[:, 1].mean()), "ganan": r2((o[:, 1] > COM).mean() * 100), "ruedas": r2(o[:, 3].mean()), "compras_por_papel_por_anio": r2(len(o) / (np.isfinite(C[a:z]).sum() / 252)), "contra_grupo": r2(g.mean()), "rango99": rango(g, sem[t], R), "final": [int(fi.sum()), r2(g[fi].mean()) if fi.any() else None]}
        f["pasa"] = bool(pr.get("n", 0) >= 100 and pr["rango99"][0] > 0 and (pr["final"][1] or 0) > 0); res[k] = f; dice(nom, f)
    return res


def indice(v):
    """El Vix Fix sobre el propio SPY: lo que viene contra un día cualquiera (sin comisión)."""
    P = {k: np.array([[x[c]] for x in v], float) for k, c in zip("OHLC", "ohlc")}; p = vixfix(P["L"], P["C"])[:, 0]; c, o = P["C"][:, 0], P["O"][:, 0]; pv = np.r_[False, p[:-1]]; T = len(c)
    for k, s in (("primer día de pánico", p & ~pv), ("se apaga", pv & ~p)):
        out = {"caso": k, "desde": v[0]["fecha"]}
        for h in (5, 20, 60):
            f = np.full(T, np.nan); f[:-h] = (c[h:] / o[1:T - h + 1] - 1) * 100; t = [x for x in np.flatnonzero(s) if np.isfinite(f[x])]; u = []
            for x in t:
                if not u or x - u[-1] >= h: u.append(x)
            nulo = np.array([np.nanmean(f[(np.array(u) + q) % (T - h)]) for q in range(h, T - 2 * h, 3)]); out[h] = {"n": len(u), "promedio": r2(f[u].mean()), "un_dia_cualquiera": r2(np.nanmean(f)), "azar_igual_o_mejor_pct": r2((nulo >= f[u].mean()).mean() * 100)}
        dice("SPY", out)
    return p


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    v = [x for x in gratis.yahoo_ohlcv("SPY", "max") if all(x.get(k) for k in "ohlc")]; ps = {x["fecha"]: bool(b) for x, b in zip(v, indice(v))}; spy = [x["fecha"] for x in v if x["fecha"] >= "2001"]; pan_spy = np.array([ps[f] for f in spy])
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2001"]) > 320}, spy)[0]
    P = pan(ced); medir("CEDEARS_2002_2016", P, spy, hasta="2016-11", panico=pan_spy); c = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27", panico=pan_spy)
    s = medir("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"}), spy, panico=pan_spy); m = medir("SP400", pan(set(g4) - set(g5) - set(ced)), spy, panico=pan_spy)
    print("@@ VARA [CEDEARs, S&P 500, S&P 400 informa]", {k: [x[k]["pasa"] for x in (c, s, m)] for k in (*REG, "tramposa")}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


def inventado():
    R = np.random.default_rng(3); T, N = 5500, 150; m = R.normal(.0004, .011, (T, 1)); r = m + R.normal(0, 1, (T, N)) * np.linspace(.01, .03, N); C = 50 * np.exp(r.cumsum(0)); O = np.vstack([C[:1], C[:-1]]); f = lambda: np.exp(np.abs(R.normal(0, .006, (T, N))))
    P = {"O": O, "H": np.maximum(O, C) * f(), "L": np.minimum(O, C) / f(), "C": C, "V": np.ones((T, N))}; S, sell, p = senales(P)
    print({k: int(v.sum()) for k, v in S.items()}, "pánico % de los días", r2(p.mean() * 100)); k = 3000; Q = {a: v.copy() for a, v in P.items()}
    for a in Q: Q[a][k + 1:] *= 3
    S2, s2, _ = senales(Q); assert all((S[x][:k + 1] == S2[x][:k + 1]).all() for x in S) and (sell[:k + 1] == s2[:k + 1]).all(); print("no mira el futuro: ok")
    b, v = S["UTBOT"][:, 0], sell[:, 0]; o = [x for x in np.where(b, 1, np.where(v, -1, 0)) if x]; assert all(x != y for x, y in zip(o, o[1:])); print("UT Bot alterna compra y venta: ok")
    medir("INVENTADO", P, [str(x)[:10] for x in pd.bdate_range("2003-01-01", periods=T)], panico=p[:, 0])


if __name__ == "__main__":
    t0 = time.time(); inventado() if "--inventado" in sys.argv else main(); print("segundos", round(time.time() - t0))
