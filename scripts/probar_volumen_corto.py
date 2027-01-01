"""1/1/2027 (Clau): ¿hay algo en la historia, con el volumen, que prediga subas Y caídas de acciones argentinas a 1, 3, 5 y 10 ruedas? SOLO PRUEBA. NO mezclar en main.
Fuentes públicas (Yahoo, data912 para la lista). Sin IOL, sin IA, sin la base de la mesa.

Definido ANTES de mirar resultados; no se ajusta.
GRUPO: cada día, las 30 acciones de Buenos Aires con más monto (mediana de 60 ruedas) que operaron 55 de 60. Todo se mide CONTRA EL PROMEDIO DEL GRUPO en pesos (saca inflación y dólar).
ESCUELA hasta 31/12/2018. EXAMEN 1: 2019-2026. EXAMEN 2: los ADR argentinos en Nueva York, 2001-2026, con la misma cuenta (las pistas que se pueden calcular ahí).
PISTAS (26): de volumen solo, de precio solo, de precio según el volumen, de volumen sin precio, de atraso contra los líderes y de Nueva York. Están en pistas(). Plazos 1, 3, 5 y 10.
MEDIDA: cada día se compra lo que la pista pone arriba y se vende lo que pone abajo, contra el grupo; puntos por operación, con t de Newey-West. Dos entradas: al cierre de la señal
  (¿PREDICE?) y al cierre siguiente (¿SE PUEDE COBRAR?: nadie conoce el volumen final antes del cierre).
VARA. Son 104 pruebas: en la escuela |t| de 3,5 o más (cierre de la señal). Las que pasan van al examen y PREDICEN si repiten el signo con t de 2,5 o más en el examen 1.
  SE COBRAN si además, entrando al cierre siguiente, el lado comprado le gana al grupo por más de 1,2 puntos (ida y vuelta) con t de 2 o más. Para caídas: que el lado vendido rinda menos que el grupo
  con t de 2 o más (sirve para no comprar o para vender, sin costo extra si ya se iba a operar).
MODELO: árboles con todas las pistas juntas, reentrenado cada año solo con el pasado, examinado 2019-2026 a 1 y 5 ruedas; con los blancos mezclados como testigo.
MOVIMIENTOS FUERTES: ¿el volumen avisa que viene un movimiento fuerte (2 desvíos en 5 ruedas)? ¿Y para qué lado? Se mide con AUC (0,50 = moneda).
MERCADO ENTERO: ¿volumen, amplitud y Nueva York avisan si sube o baja el conjunto (índice de ADR, dólares)? Mismas épocas; 8 pistas x 3 plazos, vara 3.
TESTIGOS: --inventado: precios al azar (no tiene que pasar nada) y con un efecto plantado (tiene que encontrarlo). Límites: solo papeles que hoy existen; volumen de Yahoo."""
import json, os, sys, warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HS, CORTE, COM = (1, 3, 5, 10), "2019", 1.2
ADR = {"GGAL": "GGAL", "YPFD": "YPF", "PAMP": "PAM", "BMA": "BMA", "CEPU": "CEPU", "TGSU2": "TGS", "SUPV": "SUPV", "LOMA": "LOMA", "TECO2": "TEO", "CRES": "CRESY", "EDN": "EDN", "IRSA": "IRS", "BBAR": "BBAR"}
r2 = lambda x: None if x is None or not np.isfinite(x) else round(float(x), 2)
dice = lambda *a: print("@@", *[json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else x for x in a], flush=True)


def panel(s, fe):
    P = {k: pd.DataFrame({t: pd.Series({x["fecha"]: x[k] for x in v}, dtype=float) for t, v in s.items()}).reindex(fe) for k in "ohlcv"}
    P["v"] = P["v"].where(P["c"].notna()).fillna(0); hay = P["c"].notna(); P["c"] = P["c"].ffill(limit=10)
    for k in "ohl": P[k] = P[k].where(hay, P["c"])
    return P


def preparar(P, n, minimo=55):
    c, M = P["c"], P["c"] * P["v"]; r = np.log(c / c.shift()); M = M.where(M > 0)
    med = M.fillna(0).rolling(60).median().shift(); op = (M.notna()).rolling(60).sum().shift()
    ok = (op >= minimo) & (med.where(op >= minimo).rank(axis=1, ascending=False) <= n); g = r.where(ok).clip(-.3, .3).mean(axis=1)
    e = r.sub(g, axis=0); roto = e.abs() > .45; e = e.mask(roto).clip(-.35, .35); ok &= ~roto
    return {"r": r, "e": e, "g": g, "M": M, "ok": ok, "med": med, **P}


def pistas(D, N=None):
    e, M, ok, c, h, l = (D[k] for k in ("e", "M", "ok", "c", "h", "l")); lv = np.log(M); s = e.rolling(60, min_periods=50).std().shift(); m60 = lv.rolling(60, min_periods=45).mean().shift()
    S = lambda k: e.rolling(k, min_periods=k).sum(); v1 = lv - m60; v5 = lv.rolling(5, min_periods=4).mean() - m60.shift(4); e1, e5 = e / s, S(5) / s / 5 ** .5; F = {}
    F["vol dia"] = v1; F["vol semana"] = v5; F["vol acelera"] = lv.rolling(3).mean() - lv.rolling(10, min_periods=8).mean(); F["vol puesto en 50"] = lv.rolling(50, min_periods=40).rank(pct=True)
    F["subio 1"] = e1; F["subio 5"] = e5; F["subio 20"] = S(20) / s
    d = lambda x, k: x.where(k).clip(-3, 3)  # con signo: +, subió
    F["subio 1 con vol x2 *"] = d(e1, v1 > np.log(2)); F["subio 1 sin vol *"] = d(e1, v1 < -np.log(1.5)); F["subio 5 con vol *"] = d(e5, v5 > np.log(1.5)); F["subio 5 sin vol *"] = d(e5, v5 < -np.log(1.3))
    uno = lambda k: k.astype(float).where(k)
    F["vol x2.5 sin moverse *"] = uno((v1 > np.log(2.5)) & (e1.abs() < .5)); F["vol seco y quieto *"] = uno((v5 < -np.log(1.5)) & (e.rolling(10).std() / s < .7))
    F["maximo de 20 con vol x2 *"] = uno((c >= c.rolling(20).max()) & (v1 > np.log(2))); F["minimo de 20 con vol x2 *"] = uno((c <= c.rolling(20).min()) & (v1 > np.log(2)))
    rg = (h - l).where(h > l); clv = ((2 * c - h - l) / rg).clip(-1, 1); mf = M.fillna(0)
    F["cierre en el rango"] = clv; F["cierre en el rango x vol"] = clv * np.exp(v1.clip(-2, 2)); F["flujo 5"] = (clv.fillna(0) * mf).rolling(5).sum() / mf.rolling(5).sum()
    sg = np.sign(e).fillna(0); ob = (sg * mf).rolling(20).sum() / mf.rolling(20).sum(); F["plata neta 20"] = ob; F["plata neta contra precio"] = ob.where(ok).rank(axis=1, pct=True) - S(20).where(ok).rank(axis=1, pct=True)
    am = np.log((D["r"].abs() + 1e-4) / M); F["mueve facil"] = am.rolling(5, min_periods=4).mean() - am.rolling(60, min_periods=45).mean()
    pu = D["med"].where(ok).rank(axis=1, ascending=False); lid = D["r"].where(pu <= 10).mean(axis=1)
    for k in (1, 5): F[f"atraso {k} contra lideres"] = (-(D["r"].rolling(k).sum().sub(lid.rolling(k).sum(), axis=0))).where(pu > 10)
    if N is not None:
        ra = np.log(N["c"] / N["c"].shift()); ra = ra.where(N["v"] > 0); nl = np.log((N["c"] * N["v"]).where(N["v"] > 0)); nv = nl - nl.rolling(60, min_periods=45).mean().shift(); rl = D["r"][ra.columns]; j = ra.notna() & rl.notna()
        q = lambda x: x.where(j).sub(x.where(j).mean(axis=1), axis=0); F["NY subio mas que aca"] = (q(ra) - q(rl)).where(j.sum(axis=1) >= 5).reindex(columns=e.columns); F["vol NY contra vol aca"] = (nv - v1[ra.columns]).reindex(columns=e.columns)
        F["NY subio con vol x1.5 *"] = (q(ra) / s[ra.columns]).clip(-3, 3).where(nv > np.log(1.5)).reindex(columns=e.columns)
    return {k: x.where(ok) for k, x in F.items()}


def pesos(x, k):
    if k.endswith("*"): return x
    n = x.notna().sum(axis=1); w = x.rank(axis=1).sub((n + 1) / 2, axis=0).where(n >= 8); return w


def nw(x, h):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x)
    if n < 60: return None, None, n
    u = x - x.mean(); L = max(h, 1) + 3; v = u @ u / n + 2 * sum((1 - k / (L + 1)) * (u[k:] @ u[:-k]) / n for k in range(1, L + 1)); return x.mean(), x.mean() / max(v / n, 1e-18) ** .5, n


def futuro(D, h, tarde=0):
    f = D["e"].fillna(0).rolling(h).sum().shift(-h - tarde) * 100; malo = D["e"].isna().rolling(h).sum().shift(-h - tarde); return f.where(malo <= h * .4)


def cuenta(w, f, m, h):
    """puntos por operación contra el grupo: los dos lados juntos, el comprado y el vendido (negativo = cayó)"""
    w = w.where(f.notna())[m]; f = f[m]; a, b = w.clip(lower=0), (-w).clip(lower=0); W = lambda y: (y * f).sum(axis=1) / y.sum(axis=1).replace(0, np.nan)
    t = (w * f).sum(axis=1) / w.abs().sum(axis=1).replace(0, np.nan); o = {}
    for k, x in (("junto", t), ("compra", W(a)), ("vende", W(b))):
        g, q, n = nw(x, h); o[k] = [r2(g), r2(q)]; o["dias"] = max(o.get("dias", 0), n)
    hi = w.rank(axis=1, pct=True) if False else None; z = w.stack().dropna(); y = f.stack().reindex(z.index); arr, aba = z > z.quantile(.8), z < z.quantile(.2)
    o["acierto_arriba"] = r2((y[arr] > 0).mean() * 100) if arr.sum() > 50 else None; o["acierto_abajo"] = r2((y[aba] < 0).mean() * 100) if aba.sum() > 50 else None; o["casos"] = int((z != 0).sum()); return o


def examinar(nom, D, F, D2=None, F2=None):
    fe = D["c"].index; esc, exa = (fe < CORTE) & (fe >= "2001"), fe >= CORTE; pasan = []
    FU = {(h, t): futuro(D, h, t) for h in HS for t in (0, 1)}; W = {k: pesos(x, k) for k, x in F.items()}; tab = []
    for k, w in W.items():
        fila = {"pista": k}
        for h in HS:
            a = cuenta(w, FU[h, 0], esc, h); fila[f"{h}"] = a["junto"]; fila["dias"] = a["dias"]
            if a["junto"][1] is not None and abs(a["junto"][1]) >= 3.5: pasan.append((k, h, np.sign(a["junto"][0])))
        tab.append(fila); dice(nom, "ESCUELA [puntos, t]", fila)
    dice(nom, "PASAN LA ESCUELA", [[k, h, int(s)] for k, h, s in pasan]); ok = []
    for k, h, s in pasan:
        w = W[k] * s; A, B = cuenta(w, FU[h, 0], exa, h), cuenta(w, FU[h, 1], exa, h); E = cuenta(w, FU[h, 1], esc, h)
        pred = bool(A["junto"][1] and A["junto"][1] >= 2.5); co = bool(pred and B["compra"][0] and B["compra"][0] > COM and B["compra"][1] >= 2); ca = bool(pred and B["vende"][1] and B["vende"][1] <= -2)
        o = {"pista": k, "plazo": h, "signo": int(s), "PREDICE": pred, "COBRA_SUBAS": co, "AVISA_CAIDAS": ca, "examen_al_cierre": A, "examen_cierre_siguiente": B, "escuela_cierre_siguiente": {x: E[x] for x in ("junto", "compra", "vende")}}
        o["por_anio_cierre_siguiente"] = {y: cuenta(w, FU[h, 1], fe.str[:4] == y, h)["junto"][0] for y in sorted(set(fe[exa].str[:4]))}
        if F2 is not None and k in F2: o["EXAMEN_ADR"] = {("cierre", "siguiente")[t]: {x: v for x, v in cuenta(pesos(F2[k], k) * s, futuro(D2, h, t), D2["c"].index >= "2001", h).items() if x in ("junto", "compra", "vende", "dias")} for t in (0, 1)}
        dice(nom, "EXAMEN", o); ok.append(o)
    return ok


def auc(y, p):
    y, p = np.asarray(y, bool), np.asarray(p, float); n, m = y.sum(), (~y).sum()
    return None if min(n, m) < 30 else r2((pd.Series(p).rank().to_numpy()[y].sum() - n * (n + 1) / 2) / n / m)


def modelo(nom, D, F):
    from sklearn.ensemble import HistGradientBoostingClassifier as HC, HistGradientBoostingRegressor as HR
    X = pd.DataFrame({k: (x if k.endswith("*") else x.rank(axis=1, pct=True)).stack(future_stack=True) for k, x in F.items()}); X = X[D["ok"].stack(future_stack=True).reindex(X.index)]; dia = X.index.get_level_values(0); an = dia.str[:4].astype(int)
    pos = {f: i for i, f in enumerate(D["c"].index)}; di = np.array([pos[f] for f in dia]); R = np.random.default_rng(7); kw = dict(max_iter=150, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=5., random_state=1)
    def camina(Y, hace, h):
        p = np.full(len(X), np.nan)
        for y in range(2019, 2027):
            te = an == y
            if not te.any(): continue
            tr = (di < di[te].min() - h - 2) & np.isfinite(Y); m = hace().fit(X[tr], Y[tr]); p[te] = m.predict_proba(X[te])[:, 1] if hasattr(m, "predict_proba") else m.predict(X[te])
        return p
    saca = lambda p: pd.Series(p, index=X.index).unstack().reindex(index=D["c"].index, columns=D["c"].columns); exa = D["c"].index >= CORTE
    for h in (1, 5):
        f0, f1 = futuro(D, h), futuro(D, h, 1); blanco = f0.where(D["ok"]).rank(axis=1, pct=True).stack(future_stack=True).reindex(X.index).to_numpy()
        for q, Y in (("verdadero", blanco), ("mezclado", None)):
            if Y is None: Y = blanco.copy(); z = np.isfinite(Y); Y[z] = R.permutation(Y[z])
            s = saca(camina(Y, lambda: HR(**kw), h)); w = pesos(s, "m"); pu = s.rank(axis=1, pct=True); ext = (pu > .8).astype(float) - (pu <= .2).astype(float)
            dice(nom, "MODELO", q, h, {"todas_cierre": cuenta(w, f0, exa, h), "todas_siguiente": cuenta(w, f1, exa, h), "quintos_siguiente": cuenta(ext.where(ext != 0), f1, exa, h)})
            if q == "verdadero": dice(nom, "MODELO por año, quintos, cierre siguiente", h, {y: cuenta(ext.where(ext != 0), f1, D["c"].index.str[:4] == y, h)["junto"][0] for y in map(str, range(2019, 2027))})
    s5 = D["e"].rolling(60, min_periods=50).std().shift() * 5 ** .5 * 100; f = futuro(D, 5); z = (f / s5).stack(future_stack=True).reindex(X.index).to_numpy(); hay = np.isfinite(z); fu = np.where(hay, (np.abs(z) >= 2).astype(float), np.nan)
    p = camina(fu, lambda: HC(**kw), 5); m = hay & np.isfinite(p); al = p[m] >= np.quantile(p[m], .9); dice(nom, "MOVIMIENTO FUERTE ¿viene?", {"AUC": auc(fu[m] == 1, p[m]), "base_pct": r2(fu[m].mean() * 100), "con_aviso_10pct_pct": r2(fu[m][al].mean() * 100), "casos": int(m.sum())})
    la = np.where(hay & (np.abs(z) >= 2), (z > 0).astype(float), np.nan); p2 = camina(la, lambda: HC(**{**kw, "min_samples_leaf": 60}), 5); m2 = np.isfinite(la) & np.isfinite(p2)
    dice(nom, "MOVIMIENTO FUERTE ¿para qué lado?", {"AUC": auc(la[m2] == 1, p2[m2]), "suben_pct": r2(la[m2].mean() * 100), "casos": int(m2.sum())})
    for k in ("vol dia", "vol semana"): x = X[k].to_numpy(); mm = hay & np.isfinite(x) & (an >= 2019); dice(nom, "solo", k, {"AUC viene": auc(fu[mm] == 1, x[mm]), "AUC lado": auc(z[mm & (np.abs(z) >= 2)] > 0, x[mm & (np.abs(z) >= 2)])})


def mercado(D, A, ex):
    g = A["g"]; lv = np.log(A["M"].where(A["ok"]).sum(axis=1).replace(0, np.nan)); lvl = np.log(D["M"].where(D["ok"]).sum(axis=1).replace(0, np.nan)).reindex(g.index, method="ffill", limit=3)
    z = lambda x: (x - x.rolling(60).mean().shift()) / x.rolling(60).std().shift(); sb = (A["r"] > 0).where(A["ok"]).astype(float); vs = (A["M"] * (A["r"] > 0)).where(A["ok"]).sum(axis=1) / A["M"].where(A["ok"]).sum(axis=1)
    X = {"volumen NY": z(lv), "volumen aca": z(lvl), "plata en las que suben, 1": vs, "plata en las que suben, 5": vs.rolling(5).mean(), "subio el mercado 1": z(g), "subio el mercado 5": z(g.rolling(5).sum()), "S&P 1": z(ex["SPY"].reindex(g.index)), "VIX 1": z(ex["^VIX"].reindex(g.index))}
    X["subio con volumen"] = (z(g) * (z(lv) > 1)).where(z(lv) > 1); fe = g.index
    for k, x in X.items():
        for h in (1, 5, 10):
            f = g.rolling(h).sum().shift(-h) * 100; o = {}
            for nom, m in (("escuela", fe < CORTE), ("examen", fe >= CORTE)):
                q = pd.DataFrame({"x": x, "f": f})[m].dropna(); w = np.sign(q.x - q.x.median()) if k != "subio con volumen" else np.sign(q.x); b, t, n = nw(w * (q.f - q.f.mean()), h); o[nom] = [r2(b), r2(t), n]
            o["pasa"] = bool(o["escuela"][1] and abs(o["escuela"][1]) >= 3 and o["examen"][1] and np.sign(o["examen"][0]) == np.sign(o["escuela"][0]) and abs(o["examen"][1]) >= 2); dice("MERCADO", k, h, o)


def inventado():
    R = np.random.default_rng(3); fe = [str(x)[:10] for x in pd.bdate_range("2003-01-01", "2026-12-30")]; T, n = len(fe), 40; tk = [f"A{i}" for i in range(n)]
    for plan in (0, 1):
        a = R.normal(0, .022, (T, n)); v = np.exp(R.normal(0, .5, (T, n)) + 12 - np.arange(n) * .05 + 12 * np.abs(a)); z = np.log(v) - np.log(v).mean(0)
        if plan: a[1:] += .003 * np.sign(a[:-1]) * (z[:-1] > .7)
        c = 100 * np.exp((a + R.normal(.001, .018, (T, 1))).cumsum(0)); d = np.abs(R.normal(0, .008, (2, T, n))); f = lambda x: pd.DataFrame(x, fe, tk); o = np.vstack([c[:1], c[:-1]])
        D = preparar({"o": f(o), "c": f(c), "h": f(np.maximum(o, c) * (1 + d[0])), "l": f(np.minimum(o, c) * (1 - d[1])), "v": f(v)}, 30); F = pistas(D); nom = ("AZAR", "PLANTADO")[plan]; examinar(nom, D, F); modelo(nom, D, F)


def main():
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from mesa.datos import gratis as G
    xs = {str(x["symbol"]).upper() for x in G._S.get("https://data912.com/live/arg_stocks", timeout=30).json()}; xs = sorted({t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"})
    def baja(t): return [x for x in G.yahoo_ohlcv(t, "max") if x["c"] > 0]
    with ThreadPoolExecutor(6) as e: loc = {t: v for t, v in zip(xs, e.map(lambda t: baja(t + ".BA"), xs)) if len(v) > 400}; ny = {t: v for t, v in zip(ADR, e.map(lambda t: baja(ADR[t]), ADR)) if len(v) > 400}; ex = {t: {x["fecha"]: x["c"] for x in baja(t)} for t in ("SPY", "^VIX")}
    cu = pd.Series([x["fecha"] for v in loc.values() for x in v if x["v"] > 0]).value_counts(); fe = sorted(cu[cu >= 8].index); D = preparar(panel(loc, fe), 30)
    fn = sorted(x["fecha"] for x in ny["GGAL"]); PN = panel(ny, fn); A = preparar(PN, 13); na = D["ok"].sum(axis=1).groupby(pd.Index(fe).str[:4]).median(); nb = A["ok"].sum(axis=1).groupby(pd.Index(fn).str[:4]).median()
    dice("DATOS", {"locales": len(loc), "desde": fe[0], "hasta": fe[-1], "en_el_grupo_por_anio": {k: int(v) for k, v in na.items()}, "adr_por_anio": {k: int(v) for k, v in nb.items()}})
    N = panel({t: v for t, v in ny.items() if t in loc}, fe); F, FA = pistas(D, N), pistas(A); examinar("LOCAL", D, F, A, FA); modelo("LOCAL", D, F)
    mercado(D, A, {k: np.log(pd.Series(v).sort_index()).diff() for k, v in ex.items()})


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
