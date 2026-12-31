"""30/12/2026 (pedido de Clau: "buscá nuevas medidas en los gráficos que aún nadie evaluó, algún patrón para predecir"). MEDIDAS DABUL. SOLO PRUEBA. NO mezclar en main.
Fuentes públicas e IOL solo para las argentinas (una consulta por papel). Sin IA ni cartera.

Definido ANTES de mirar; no se ajusta. No se puede asegurar que nadie las haya mirado: las marcadas con * se parecen a ideas ya publicadas; las otras son armadas acá.
20 MEDIDAS, todas del gráfico de cada papel, conocidas al cierre del día:
  plata ganando*        qué parte de lo operado en 250 ruedas se compró más barato que hoy (gente ganando) | peso de arriba*: cuánto pierden, en promedio, los que compraron más caro
  rebote propio         cuánto suele recuperar ESE papel en 3 ruedas tras una caída fuerte (120 ruedas) | devolución propia: cuánto suele devolver tras una suba fuerte
  forma de subir        tamaño típico de sus días de baja contra los de suba (60) | días de suba: proporción (60)
  noche*, día*          lo que ganó entre cierre y apertura, y entre apertura y cierre (60)
  esfuerzo              volumen que necesita para subir 1% contra el que necesita para bajar 1% (60)
  colas                 mechas de abajo menos mechas de arriba (20) | silencio: ruedas desde su último movimiento fuerte
  absorción             días de mucho volumen y poco movimiento (20) | pisadas: veces que tocó su mínimo de 60 sin romperlo
  calendario*           cómo le fue en las mismas fechas de hasta 10 años anteriores
  vecinos adelantados   cuánto subieron en 20 ruedas los 10 papeles que más se le parecen, menos lo que subió él | vecinos en máximos: cuántos de esos 10 están en máximos de 60 (10 ruedas)
  ritmo                 si sus movimientos se encadenan o se deshacen (120) | salto mayor*: su mejor día de las últimas 20 | asimetría*: de sus variaciones (60)
  huecos que aguantan   qué parte de sus aperturas con salto para arriba terminaron arriba de la apertura (60)
Y LA FORMA: el dibujo de las últimas 60 ruedas (12 puntos de precio y 12 de volumen) entra entero al modelo: aprende figuras sin que nadie le ponga nombre.
ESCUELA: la misma mitad de CEDEARs, 2003 a 2018. EXÁMENES: 1 otros CEDEARs desde 4/2019 | 2 S&P 500 fuera de CEDEARs desde 4/2019 | 3 CEDEARs hasta 9/2002 | 4 S&P hasta 9/2002 | ARG argentinas 2001-2026.
COMPARACIÓN JUSTA: contra papeles IGUAL DE NERVIOSOS el mismo día (5 grupos por desvío de 250 ruedas). Así no se premia comprar papeles volátiles que justo sobrevivieron.
A) CADA MEDIDA SOLA: 20% más alto y 20% más bajo, a 60 ruedas (40 pruebas). Pasa la escuela con t de 3 o más (por semestres). VALE si en los exámenes 1 a 4 tiene el mismo signo y, los cuatro juntos, el rango 99% no toca cero.
B) MODELOS con las 26 pistas de la v1, las 20 medidas y la forma: M60 y M120 = aprenden el puesto del papel, entre los igual de nerviosos, a 60 y 120 ruedas; SUBA = aprende la suba fuerte.  BASE = igual que M60 pero solo con las 26 pistas: ¿suman las medidas nuevas?
   Aviso = 5% más alto del día. PASA si, con 1,2% de comisión, gana en los cuatro exámenes y juntos el rango 99% queda arriba de cero. Informa: contra todo el grupo, 10% más alto, y ARG (20% más alto).
Testigo: la misma escuela con los resultados mezclados entre papeles del mismo día no tiene que encontrar nada. Límite: solo papeles que hoy existen.
"""
import csv, gc, io, json, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=False)
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
import teoria_dabul as TD
from probar_permutacion import atras, rol
from teoria_dabul import dice, r2

SOLO_ARG = False  # la primera corrida no pudo leer Yahoo de Buenos Aires: el tramo argentino se corrió después, sin cambiar nada
PARECIDAS = {"plata ganando", "peso de arriba", "noche", "día", "calendario", "salto mayor", "asimetría"}


def vecinos(r, C, H, s1):
    T, N = r.shape; ade, maxi = np.full((T, N), np.nan), np.full((T, N), np.nan); z = np.clip(r / s1, -4, 4); lc = np.log(C); s20 = (lc - atras(lc, 20)) / (s1 * 20 ** .5); arr = rol((H >= rol(H, 60, "max")).astype(float), 10, "sum") > 0; hay = np.isfinite(C)
    for a in range(300, T, 60):
        w = z[a - 250:a]; ok = np.isfinite(w).sum(0) >= 200; j = np.flatnonzero(ok)
        if len(j) < 25: continue
        x = np.nan_to_num(w[:, j]); x = (x - x.mean(0)) / (x.std(0) + 1e-9); k = x.T @ x / len(x); np.fill_diagonal(k, -9); v = np.argpartition(-k, 10, axis=1)[:, :10]; b = slice(a, min(T, a + 60)); S, M, V = s20[b][:, j], arr[b][:, j].astype(float), hay[b][:, j]
        with np.errstate(all="ignore"): ade[np.ix_(np.arange(b.start, b.stop), j)] = np.nanmean(np.where(V[:, v], S[:, v], np.nan), axis=2) - S; maxi[np.ix_(np.arange(b.start, b.stop), j)] = np.nanmean(np.where(V[:, v], M[:, v], np.nan), axis=2)
    return ade, maxi


def medidas(P):
    O, H, L, C, V = (P[k] for k in "OHLCV"); lc = np.log(C); r = lc - atras(lc, 1); s1 = rol(r, 250, "std"); s1 = np.where(s1 > 0, s1, np.nan); D = C * V; m = lambda x, n: pd.DataFrame(x).rolling(n, min_periods=n).sum().to_numpy(); F = {}
    with np.errstate(all="ignore"):
        bajo, tot, per = (np.zeros_like(C) for _ in range(3)); d5, p5 = m(D, 5), rol(lc, 5, "mean")
        for k in range(5, 250, 5): w, q = np.nan_to_num(atras(d5, k)), atras(p5, k); q = np.where(np.isfinite(q), q, lc); tot += w; bajo += w * (q < lc); per += w * np.maximum(q - lc, 0)
        tot = np.where(tot > 0, tot, np.nan); F["plata ganando"] = bajo / tot; F["peso de arriba"] = per / tot / (s1 * 250 ** .5)
        z = r / atras(s1, 1); sig = lc; rec = (sig - atras(sig, 3)) / s1; cae, sub = atras((z < -1.5).astype(float), 3), atras((z > 1.5).astype(float), 3); F["rebote propio"] = m(np.nan_to_num(rec * cae), 120) / (m(np.nan_to_num(cae), 120) + 3); F["devolución propia"] = -m(np.nan_to_num(rec * sub), 120) / (m(np.nan_to_num(sub), 120) + 3)
        up, dn = r > 0, r < 0; ru, rd = m(np.where(up, r, 0), 60), -m(np.where(dn, r, 0), 60); nu, nd = m(up.astype(float), 60), m(dn.astype(float), 60); F["forma de subir"] = (rd / nd) / (ru / nu); F["días de suba"] = nu / 60
        no = np.clip(np.log(O / atras(C, 1)), -.5, .5); F["noche"] = m(no, 60) / (s1 * 60 ** .5); F["día"] = m(np.clip(np.log(C / O), -.5, .5), 60) / (s1 * 60 ** .5); F["esfuerzo"] = np.log((m(np.where(up, V, 0), 60) / ru) / (m(np.where(dn, V, 0), 60) / rd))
        ran = np.where(H > L, H - L, np.nan); F["colas"] = rol(np.nan_to_num(((np.minimum(O, C) - L) - (H - np.maximum(O, C))) / ran), 20, "mean"); i = np.arange(len(C))[:, None]; ult = np.maximum.accumulate(np.where(np.abs(z) > 2.5, i, -1), 0); F["silencio"] = np.where(ult >= 0, np.minimum(i - ult, 250), np.nan).astype(float)
        va = V / atras(rol(V, 60, "mean"), 1); F["absorción"] = m(((va > 1.5) & (np.abs(z) < .5)).astype(float), 20); mn = atras(rol(L, 60, "min"), 1); F["pisadas"] = m(((L <= mn * np.exp(s1)) & (C > mn)).astype(float), 60)
        cal, n = np.zeros_like(C), np.zeros_like(C); f60 = lc - atras(lc, 60); rel = f60 - np.nanmean(f60, axis=1)[:, None]
        for k in range(1, 11): x = atras(rel, 252 * k - 60) / (s1 * 60 ** .5); h = np.isfinite(x); cal += np.where(h, np.clip(x, -3, 3), 0); n += h
        F["calendario"] = np.where(n >= 4, cal / np.maximum(n, 1), np.nan); F["vecinos adelantados"], F["vecinos en máximos"] = vecinos(r, C, H, s1)
        F["ritmo"] = rol(lc - atras(lc, 5), 120, "var") / (5 * rol(r, 120, "var")); F["salto mayor"] = rol(z, 20, "max"); F["asimetría"] = pd.DataFrame(np.clip(z, -6, 6)).rolling(60, min_periods=60).skew().to_numpy(); g = no > .5 * s1; F["huecos que aguantan"] = m((g & (C >= O)).astype(float), 60) / (m(g.astype(float), 60) + 2)
        for k in range(12): F[f"forma precio {k}"] = (lc - atras(lc, 5 * (k + 1))) / (s1 * (5 * (k + 1)) ** .5); F[f"forma volumen {k}"] = np.log(((atras(rol(V, 5, "mean"), 5 * k) if k else rol(V, 5, "mean")) + 1) / (rol(V, 60, "mean") + 1))
    return {k: np.where(np.isfinite(v), v, np.nan).astype(np.float32) for k, v in F.items()}, s1


def grupos(s1, ok, n=5): return np.where(ok, np.ceil(pd.DataFrame(np.where(ok, s1, np.nan)).rank(axis=1, pct=True).to_numpy() * n), 0)


def contra_nervios(Y, g, n=5, puesto=False):
    out = np.full(Y.shape, np.nan)
    for q in range(1, n + 1):
        Z = np.where((g == q) & np.isfinite(Y), Y, np.nan); k = np.isfinite(Z).sum(1)[:, None]
        with np.errstate(all="ignore"): v = pd.DataFrame(Z).rank(axis=1, pct=True).to_numpy() if puesto else Z - np.nanmean(Z, axis=1)[:, None]
        out = np.where((g == q) & (k >= 5), v, out)
    return out


def armar(P, fe, spy, n=5, desde="0", hasta="9", cols=None, base=True):
    """Todo lo que hace falta para una mesa de examen, solo con los días y papeles pedidos."""
    F1 = {k: v.astype(np.float32) for k, v in TD.pistas(P, spy).items()}; F2, s1 = medidas(P); fe = np.array(fe); E = TD.etapas(P["C"])["suba"]; R60, R120 = PP.futuro(P, 60), PP.futuro(P, 120); ok = np.logical_and.reduce([np.isfinite(v) for v in F1.values()]) & ((fe >= desde) & (fe < hasta))[:, None]
    if cols is not None: ok &= cols[None]
    D = dict(fe=fe, sem=TD.semestres(fe), F1=F1, F2=F2, E=E, R={60: R60, 120: R120}, ok={h: ok & np.isfinite(v) for h, v in ((60, R60), (120, R120))}); D["g"] = {h: grupos(s1, D["ok"][h], n) for h in (60, 120)}; D["U"] = {h: contra_nervios(D["R"][h], D["g"][h], n) for h in (60, 120)}; D["T"] = {h: TD.contra_dia(D["R"][h], D["ok"][h]) for h in (60, 120)}; return D


def tabla(D, d, j, todas=True): return np.column_stack([v[d, j] for v in (*D["F1"].values(), *(D["F2"].values() if todas else ()))])


def solas(D):
    """Para cada medida, punta alta y baja: casos (semestre, ventaja contra igual de nerviosos)."""
    ok = D["ok"][60] & np.isfinite(D["U"][60]); out = {}
    for k, v in D["F2"].items():
        if k.startswith("forma "  ) and k != "forma de subir": continue
        p = pd.DataFrame(np.where(ok, v, np.nan)).rank(axis=1, pct=True).to_numpy()
        for n, S in (("alto", p > .8), ("bajo", p <= .2)): d, j = PP.unicas(S & ok, D["R"][60], 20); out[k, n] = (D["sem"][d], D["U"][60][d, j])
    return out


def tt(s, x):
    u, i = np.unique(s, return_inverse=True); a, n = np.bincount(i, x), np.bincount(i); m = x.mean(); return m / (np.sqrt(((a - m * n) ** 2).sum()) / len(x))


def medir(nom, quien, D, S, h, R):
    d, j = PP.unicas(S & np.isfinite(D["U"][h]), D["R"][h], h); 
    if len(d) < 40: dice(nom, {"quien": quien, "pocos": len(d)}); return None
    u, t, s = D["U"][h][d, j], D["T"][h][d, j], D["sem"][d]; dice(nom, {"quien": quien, "ruedas": h, "casos": len(d), "rindio": r2(D["R"][h][d, j].mean()), "contra_igual_de_nerviosos": [r2(u.mean()), TD.rango99(u, s, R)], "contra_todos": [r2(t.mean()), TD.rango99(t, s, R)], "le_gana_pct": r2((u > 0).mean() * 100)}); return s, u


def argentinas(mod, spy, cal, examen, ind, vale, pas, R):
    from mesa.datos import gratis
    # argentinas
    import teoria_dabul_arg as TA
    viv = [t for t in PP.universo("acciones") if "." not in t]; t_ = sorted(set(viv) | {"TS", "PSUR", "INDU", "CAPU", "IRCP"}); I = TA.bajar_iol(t_); Y = {t: gratis.yahoo_ohlcv(t + ".BA", "max") for t in viv}; adr = {a: gratis.yahoo_ohlcv(a, "max") for a in TA.PAR.values()}; ccl = TA.ccl_largo(Y, adr, pd.Series(gratis.series_macro(40)["ccl"]).sort_index())
    S = {t: v for t in t_ if len(v := TA.unir(I.get(t) or [], Y.get(t) or [], ccl)) > 400}; cu = pd.Series([x["fecha"] for v in S.values() for x in v]).value_counts(); fa = sorted(cu[cu >= 15].index); fin = {t: v[-1]["fecha"] for t, v in S.items()}; P, ta = PP.panel(S, fa); P = {k: v.copy() for k, v in P.items()}; PP.OPC.update(entrada="C", monto=2e4)
    for j, t in enumerate(ta):
        for k in "OHLCV": P[k][np.array(fa) > fin[t], j] = np.nan
    D = armar(P, fa, pd.Series(spy, cal).reindex(sorted(set(cal) | set(fa))).ffill().bfill().reindex(fa).to_numpy(), n=2); examen("ARGENTINAS", D, cortes=(.8,), cuenta=False)
    dice("SOLAS_ARGENTINAS", [[f"{k[0]} ({k[1]})", r2(ind[k]["ARGENTINAS"][1].mean()), TD.rango99(ind[k]["ARGENTINAS"][1], ind[k]["ARGENTINAS"][0], R)] for k in (vale or pas[:8]) if "ARGENTINAS" in ind[k]])



def main():
    from mesa.datos import gratis
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=-252460800&period2={int(time.time())}" if r == "max" else viejo(r); R = np.random.default_rng(20261236)
    PP.OPC.update(entrada="O", monto=0.0); ced = PP.universo("cedears"); todo = A.bajar(ced, "max"); corta = lambda s, a: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= a]) > 400}
    sx = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sx]; spy = np.array([x["c"] for x in sx], float); gs = [x for x in gratis.yahoo_ohlcv("^GSPC", "max") if x["fecha"] >= "1968"]; cl = [x["fecha"] for x in gs]; idx = np.array([x["c"] for x in gs], float); iv = int(np.searchsorted(cl, "2003-06"))
    P, tk = PP.panel(corta(todo, "2002"), cal); N = len(tk); esc = np.zeros(N, bool); esc[np.random.default_rng(20261230).permutation(N)[: N // 2]] = True
    D = armar(P, cal, spy, desde="2003", hasta="2018-10", cols=esc); dice("ESCUELA", {"papeles": int(D["ok"][60].any(0).sum())}); so = solas(D); az = []
    for (k, n), (s, x) in so.items(): az.append(((k, n), tt(s, x), x.mean(), len(x)))
    az.sort(key=lambda x: -abs(x[1])); pas = [x[0] for x in az if abs(x[1]) >= 3]; sg = {x[0]: np.sign(x[2]) for x in az}; dice("SOLAS_ESCUELA", {"pasan": len(pas), "de": len(az), "todas": [[f"{k} ({n})" + ("*" if k in PARECIDAS else ""), r2(t), r2(m), c] for (k, n), t, m, c in az]})
    mod = {}; cinco = (np.arange(len(cal)) % 5 == 0)[:, None]; rg = dict(max_iter=200, learning_rate=.04, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, early_stopping=False, random_state=1)
    for nom_, h, todas in (("BASE", 60, False), ("M60", 60, True), ("M120", 120, True)):
        Y = contra_nervios(D["R"][h], D["g"][h], puesto=True); d, j = np.nonzero(D["ok"][h] & cinco & np.isfinite(Y)); Z = tabla(D, d, j, todas); mod[nom_] = (h, todas, HistGradientBoostingRegressor(**rg).fit(Z, Y[d, j]))
        if nom_ == "M60":
            y = Y[d, j].copy(); o = np.lexsort((R.random(len(d)), d)); q = np.empty_like(y); q[np.lexsort((np.arange(len(d)), d))] = y[o]; mod["TESTIGO"] = (60, True, HistGradientBoostingRegressor(**rg).fit(Z, q)); d, j = np.nonzero(D["ok"][60] & cinco & np.isfinite(D["E"])); mod["SUBA"] = (60, True, HistGradientBoostingClassifier(**rg).fit(tabla(D, d, j), D["E"][d, j]))
    dice("MODELOS", {"casos": len(d)}); del D, so; gc.collect(); acum = {}; ind = {}

    def examen(nom, D, cortes=(.95, .9), cuenta=True):
        ok = D["ok"][60]; d, j = np.nonzero(ok); dice(nom, {"desde": D["fe"][d.min()], "hasta": D["fe"][d.max()], "papeles": int(ok.any(0).sum())})
        for k, (s, x) in solas(D).items(): ind.setdefault(k, {})[nom] = (s, x)
        for q, (h, todas, m) in mod.items():
            d, j = np.nonzero(D["ok"][h]); p = np.full(D["ok"][h].shape, np.nan); Z = tabla(D, d, j, todas); p[d, j] = m.predict_proba(Z)[:, 1] if q == "SUBA" else m.predict(Z); rk = pd.DataFrame(p).rank(axis=1, pct=True).to_numpy()
            y = pd.DataFrame(np.where(D["ok"][h], D["U"][h], np.nan)); c = pd.DataFrame(rk).iloc[::20].corrwith(y.iloc[::20], axis=1, method="spearman").dropna(); dice(nom, {"quien": q, "orden_acertado": r2(c.mean() * 100), "t": r2(c.mean() / (c.std() / len(c) ** .5) if len(c) > 5 else 0)})
            for co in cortes:
                x = medir(nom, f"{q} {round((1 - co) * 100)}%", D, rk > co, h, R)
                if x and cuenta: acum.setdefault((q, co), {})[nom] = x
    if SOLO_ARG: return argentinas(mod, spy, cal, examen, ind, vale=[], pas=pas, R=R)
    D = armar(P, cal, spy, desde="2019-04", cols=~esc); examen("EX1_CEDEARS_2019", D); del D, P; gc.collect()
    vieja = lambda s: PP.panel({t: [x for x in v if x["fecha"] < "2003-06"] for t, v in corta(s, "1968").items() if sum(x["fecha"] < "2002-06" for x in v) > 400}, cl[:iv])[0]
    D = armar(vieja(todo), cl[:iv], idx[:iv], desde="1975", hasta="2002-10"); examen("EX3_CEDEARS_VIEJOS", D); del D, todo; gc.collect()
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; ot = A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")
    D = armar(PP.panel(corta(ot, "2002"), cal)[0], cal, spy, desde="2019-04"); examen("EX2_SP_2019", D); del D; gc.collect()
    D = armar(vieja(ot), cl[:iv], idx[:iv], desde="1975", hasta="2002-10"); examen("EX4_SP_VIEJOS", D); del D, ot; gc.collect()
    ex = ["EX1_CEDEARS_2019", "EX2_SP_2019", "EX3_CEDEARS_VIEJOS", "EX4_SP_VIEJOS"]; vale = []
    for k, t, m, c in az:
        q = [ind[k][e] for e in ex if e in ind.get(k, {})]; s = np.concatenate([a for a, _ in q]); x = np.concatenate([b for _, b in q]); l = TD.rango99(x, s, R); pr = [r2(b.mean()) for _, b in q]; si = abs(t) >= 3 and all(np.sign(b) == sg[k] for b in pr) and (l[0] > 0 or l[1] < 0); vale += [k] if si else []
        if abs(t) >= 2 or l[0] * l[1] > 0: dice("SOLA_EXAMEN", {"medida": f"{k[0]} ({k[1]})", "parecida_a_algo_publicado": k[0] in PARECIDAS, "escuela": [r2(m), r2(t)], "exámenes_1_2_3_4": pr, "juntos": [r2(x.mean()), l], "VALE": bool(si)})
    for (q, co), v in acum.items():
        s, x = (np.concatenate([v[e][i] for e in ex if e in v]) for i in (0, 1)); l = TD.rango99(x - 1.2, s, R); pr = [r2(v[e][1].mean() - 1.2) for e in ex if e in v]; dice("VARA_MODELO", {"quien": q, "corte": f"{round((1 - co) * 100)}%", "neto_1_2_3_4": pr, "juntos_neto": [r2(x.mean() - 1.2), l], "PASA": bool(min(pr) > 0 and l[0] > 0)})
    argentinas(mod, spy, cal, examen, ind, vale, pas, R)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
