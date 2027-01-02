"""02/01/2027 (Clau, por un tweet con 10 agentes para armar una mesa): «loma o pico» y «reglas repetidas» sobre las reglas que pueden originar una compra.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, ArgentinaDatos, SEC, lista del S&P 500): sin IOL, IA, base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados. Ventaja = ganancia de la compra menos el promedio del grupo en las mismas ruedas. Comisión 1,2% ida y vuelta.
A. LOMA O PICO. Cada valor de la regla se mueve un paso (10 a 20%) para cada lado. Vecinos = todas las combinaciones a un paso o menos del valor de hoy.
   LOMA: el valor de hoy tiene ventaja, al menos 80% de los vecinos también, y el promedio de los vecinos es al menos 80% de la de hoy.
   PICO: el valor de hoy tiene ventaja y el promedio de los vecinos es menos de la mitad. INTERMEDIA: entre medio. SIN VENTAJA: hoy no le gana al grupo.
   Se mira con comisión (la que decide) y sin comisión (informa). Calibración: señales repartidas a otros papeles al azar.
A2. ¿SIRVE ELEGIR LA LOMA? La historia en 3 partes: se eligen los valores con dos y se miran en la tercera (las tres rutas). Cuatro formas:
   HOY (los valores de la mesa), PICO (la mejor combinación), LOMA (el bloque de vecinos con mejor promedio, usado entero), TODOS (la grilla entera).
   Juntando reglas y rutas, LOMA sirve si le gana a HOY con el rango de 95% (remuestreo por trimestres) arriba de cero en CEDEARs, y en el S&P con el mismo signo.
B. REGLAS REPETIDAS, con los valores de hoy. Cartera de cada regla (partes iguales, diaria, contra el grupo), correlación semanal entre pares, y de las compras de
   una, cuántas tienen señal de la otra en el mismo papel a 5 ruedas o menos. MISMA APUESTA: correlación 0,7 o más, o 50% o más de
   coincidencia siendo al menos el doble de la que daría el azar. DISTINTAS: correlación menor a 0,3 y coincidencia menor a 20% o al doble del azar.
B2. ¿QUE COINCIDAN SUMA? Cada señal con una sola regla prendida en las últimas 5 ruedas contra las que tienen dos o más, y contra las que tienen dos familias
   distintas (fuerza: las cuatro del Cazador y Wall Street; caída: pánico, rebote, retroceso; parecidos: la historia). Sirve si la diferencia es positiva con t de 2 o más
   (por trimestres) en CEDEARs, a 20 o a 60 ruedas, y del mismo signo en el S&P.
Control: cruce de medias exponenciales 8/20 (el 8/21 ya no pasó el 28/12). No es regla de la mesa: no entra en A2 ni en B.
INDICIO POSITIVO (se amplía con S&P 400 y 600, sin tocar reglas ni vara): que A2 o B2 cumplan su condición.
Límites: solo papeles que hoy existen; sin dividendos, alarmas, filtros ni Comité; los años ya fueron mirados por la mesa. Anticipador ARG no entra en B.
"""
import csv, io, itertools, sys, time
from types import SimpleNamespace

import numpy as np
import pandas as pd

import probar_ida_vuelta as IV
import probar_cuatro_controles as CC
import probar_permutacion as PP
from probar_ida_vuelta import COSTO, INI, atras, partes, r2, rol, sale, t_trim, ubicar, unicas

pl = lambda h: (h - 20, h - 10, h, h + 10, h + 20)
GR = {  # cinco valores por eje; el del medio es el de hoy
    "cazador_gap": {"salto": (.03, .035, .04, .045, .05), "volumen": (2, 2.25, 2.5, 2.75, 3), "ruedas": pl(60)},
    "cazador_maximo52": {"ventana": (200, 225, 252, 280, 310), "volumen": (1.1, 1.3, 1.5, 1.7, 1.9), "ruedas": (12, 16, 20, 24, 28)},
    "cazador_tendencia": {"fuerza": (.6, .65, .7, .75, .8), "cerca_max": (.65, .7, .75, .8, .85), "ruedas": (12, 16, 20, 24, 28)},
    "cazador_contraccion": {"apriete": (.25, .3, .35, .4, .45), "cerca_max": (.86, .88, .9, .92, .94), "ruedas": (12, 16, 20, 24, 28)},
    "wallstreet": {"media": (140, 170, 200, 230, 260), "momentum": (.6, .65, .7, .75, .8), "ruedas": pl(60)},
    "historia_acompana": {"suben": (.55, .6, .65, .7, .75), "promedio": (2, 2.5, 3, 3.5, 4), "ruedas": (24, 32, 40, 48, 56)},
    "panico_gana": {"caida": (-.08, -.09, -.10, -.11, -.12), "volumen": (1.25, 1.375, 1.5, 1.625, 1.75), "ruedas": (43, 53, 63, 73, 83)},
    "panico": {"caida": (-.08, -.09, -.10, -.11, -.12), "volumen": (1.25, 1.375, 1.5, 1.625, 1.75), "ruedas": (43, 53, 63, 73, 83)},
    "rebote": {"desde_max": (-.25, -.275, -.30, -.325, -.35), "mes": (-.11, -.13, -.15, -.17, -.19), "ruedas": (43, 53, 63, 73, 83)},
    "retroceso": {"rsi": (26, 28, 30, 32, 34), "ruedas": (43, 53, 63, 73, 83)},
    "anticipador_arg": {"meta": (.10, .12, .14), "ruedas": (16, 20, 24)},
    "control_cruce_8_20": {"rapida": (6, 7, 8, 9, 10), "lenta": (16, 18, 20, 22, 24), "ruedas": (12, 16, 20, 24, 28)},
}
FAM = {"panico_gana": "caida", "panico": "caida", "rebote": "caida", "retroceso": "caida", "historia_acompana": "parecidos"}
RNG = np.random.default_rng(20270102)


def centro(k): return tuple(v[len(v) // 2] for v in GR[k].values())


def senales(P, lados, gana=None):
    S = IV.fabrica(P, lados, gana); O, H, L, C, V = (P[k] for k in "OHLCV"); T = len(C)
    with np.errstate(all="ignore"):
        v20 = atras(rol(V, 20, "mean"), 1); rv = np.where(v20 > 0, V / v20, np.nan)
        mx = {n: atras(rol(C, n, "max"), 1) for n in GR["cazador_maximo52"]["ventana"]}
        S["cazador_maximo52"] = lambda n, v: (C >= mx[n]) & (rv >= v)
        em = {n: pd.DataFrame(C).ewm(span=n, adjust=False, ignore_na=True).mean().to_numpy() for n in (*GR["control_cruce_8_20"]["rapida"], *GR["control_cruce_8_20"]["lenta"])}
        S["control_cruce_8_20"] = lambda a, b: (em[a] > em[b]) & (atras(em[a], 1) <= atras(em[b], 1))
        if lados:
            spy, vix, tnx = lados; clima = np.where(spy > pd.Series(spy).rolling(200).mean().to_numpy(), .5, -.5) + np.where(vix >= 30, -.3, np.where(vix <= 16, .2, 0))
            clima = clima - np.where(tnx - np.r_[np.full(20, np.nan), tnx[:-20]] >= .25, .2, 0); mom = atras(C, 21) / atras(C, 252) - 1
            momf = np.where(np.isfinite(mom).any(1)[:, None], mom, 0); cor = {p: np.nanquantile(momf, p, axis=1)[:, None] for p in GR["wallstreet"]["momentum"]}
            me = {n: rol(C, n, "mean") for n in GR["wallstreet"]["media"]}
            S["wallstreet"] = lambda n, p: (C > me[n]) & (mom >= cor[p]) & (clima > -.4)[:, None]
    return S


def clase(ce, ve):
    if not np.isfinite(ce) or ce <= 0: return "SIN VENTAJA"
    ve = ve[np.isfinite(ve)]
    if (ve > 0).mean() >= .8 and ve.mean() >= .8 * ce: return "LOMA"
    return "PICO" if ve.mean() < .5 * ce else "INTERMEDIA"


def vecinos(ejes, c):
    i = [v.index(x) for v, x in zip(ejes.values(), c)]
    return [z for z in itertools.product(*ejes.values()) if all(abs(v.index(x) - a) <= 1 for v, x, a in zip(ejes.values(), z, i))]


def parte_a(nom, k, casos, Fs, G, ps, tri, Q, arg):
    """casos {valores: (d, j)} -> guarda sumas por parte y trimestre de la ventaja neta, para A2."""
    ejes = GR[k]; hoy = centro(k); med, su, det = {}, {}, {}
    for c, (d, j) in casos.items():
        h = c[-1]; x = Fs[h][d, j] - G[h][d]; kk = ubicar(d, h, ps); s, n = np.zeros((3, Q)), np.zeros((3, Q)); b = kk >= 0
        np.add.at(s, (kk[b], tri[d[b]]), x[b] - COSTO); np.add.at(n, (kk[b], tri[d[b]]), 1); su[c] = (s, n); med[c] = float(x.mean()) if len(x) else np.nan
    ve = [c for c in vecinos(ejes, hoy) if c != hoy]; V = np.array([med[c] for c in ve]); todo = np.array(list(med.values())); d, j = casos[hoy]; h = hoy[-1]
    f = {"regla": k, "hoy": dict(zip(ejes, hoy)), "compras": len(d), "t": t_trim(Fs[h][d, j] - G[h][d] - COSTO, d, FE)}
    for et, co in (("con_comision", COSTO), ("sin_comision", 0)):
        v = V - co; f[et] = {"clase": clase(med[hoy] - co, v), "hoy": r2(med[hoy] - co), "vecinos": r2(np.nanmean(v)), "vecinos_positivos_pct": r2(np.nanmean(v > 0) * 100, 0), "peor_vecino": r2(np.nanmin(v)),
                             "mejor_vecino": r2(np.nanmax(v)), "puesto_de_hoy": f"{int((todo > med[hoy]).sum()) + 1}/{len(todo)}"}
    f["por_eje_sin_comision"] = {e: [r2(med[hoy[:i] + (v,) + hoy[i + 1:]]) for v in vs] for i, (e, vs) in enumerate(ejes.items())}
    # calibración: sin ventaja, ¿cuántas veces saldría cada clase? (sin comisión)
    cu = {}; todos = [hoy] + ve; nt = Fs[h].shape[1]
    for _ in range(100):
        pe = RNG.permutation(nt); z = []
        for c in todos:
            d, j = casos[c]; g = Fs[c[-1]][d, pe[j]] - G[c[-1]][d]; z.append(np.nanmean(g) if np.isfinite(g).any() else np.nan)
        q = clase(z[0], np.array(z[1:])); cu[q] = cu.get(q, 0) + 1
    f["azar_sin_comision_pct"] = cu; sale(nom, "A", f); return su


def parte_a2(nom, SU, Q, arg):
    """SU {regla: {valores: (sumas, cantidades)}}"""
    me = 30 if arg else 60; rut = {"IDA": ((0, 1), 2), "VUELTA": ((1, 2), 0), "MEDIO": ((0, 2), 1)}; filas = []
    def val(su, cs, parte, peso=None):
        x = []
        for c in cs:
            s, n = su[c][0][list(parte)].sum(0), su[c][1][list(parte)].sum(0)
            if peso is not None: s, n = s @ peso.T, n @ peso.T
            else: s, n = s.sum(), n.sum()
            x.append(s / np.where(n > 0, n, np.nan))
        return np.nanmean(x, axis=0)
    W = np.array([np.bincount(RNG.integers(0, Q, Q), minlength=Q) for _ in range(2000)], float)
    for k, su in SU.items():
        ejes = GR[k]; hoy = centro(k); cf = list(su); bl = [c for c in cf if all(0 < v.index(x) < len(v) - 1 for v, x in zip(ejes.values(), c))]
        for r, (aj, es) in rut.items():
            m = {c: (su[c][0][list(aj)].sum() / max(su[c][1][list(aj)].sum(), 1), su[c][1][list(aj)].sum()) for c in cf}; v = [c for c in cf if m[c][1] >= me]
            if not v or su[hoy][1][es].sum() < 20: continue
            pico = max(v, key=lambda c: m[c][0]); vb = [c for c in bl if all(m[z][1] >= me for z in vecinos(ejes, c))]
            if not vb: continue
            loma = max(vb, key=lambda c: np.mean([m[z][0] for z in vecinos(ejes, c)])); el = {"HOY": [hoy], "PICO": [pico], "LOMA": vecinos(ejes, loma), "TODOS": cf}
            filas.append((k, r, {z: float(val(su, cs, (es,))) for z, cs in el.items()}, {z: val(su, cs, (es,), W) for z, cs in el.items()}, pico, loma))
            sale(nom, "A2", {"regla": k, "ruta": r, "pico": pico, "centro_loma": loma, "ajuste_pico": r2(m[pico][0]), "escondida": {z: r2(x) for z, x in filas[-1][2].items()}})
    if not filas: return
    out = {"casos": len(filas), "promedio": {z: r2(np.mean([f[2][z] for f in filas])) for z in ("HOY", "PICO", "LOMA", "TODOS")}}
    for a, b in (("LOMA", "HOY"), ("LOMA", "PICO"), ("TODOS", "HOY"), ("PICO", "HOY"), ("TODOS", "PICO")):
        x = [f[2][a] - f[2][b] for f in filas]; w = np.nanmean([f[3][a] - f[3][b] for f in filas], axis=0)
        out[f"{a}-{b}"] = {"dif": r2(np.mean(x)), "rango95": [r2(np.nanpercentile(w, q)) for q in (2.5, 97.5)], "gana_en": f"{sum(z > 0 for z in x)}/{len(x)}"}
    sale(nom, "A2_JUNTO", out)


def parte_b(nom, P, S, reglas, Fs, G, en):
    C = P["C"]; T, n = C.shape
    with np.errstate(all="ignore"): R = np.clip(C / atras(C, 1) - 1, -.6, .6); act = np.where(P["V"] > 0, R, np.nan); g = np.nan_to_num(np.nanmean(act, axis=1)); R = np.nan_to_num(R)
    cart, se, co = {}, {}, {}
    for k in reglas:
        c = centro(k); h = c[-1]; M = S[k](*c[:-1]).copy(); M[:INI] = False; d, j = unicas(M, Fs[h], h); s, m = np.zeros(T), np.zeros(T)
        for x, y in zip(d, j): s[x + 2:x + h + 1] += R[x + 2:x + h + 1, y] - g[x + 2:x + h + 1]; m[x + 2:x + h + 1] += 1  # desde el cierre de la compra
        cart[k] = np.where(m > 0, s / np.maximum(m, 1), np.nan); se[k] = M; co[k] = (d, j)
    X = pd.DataFrame(cart)[INI:]; ab = X.notna(); w = X.fillna(0).groupby(np.arange(len(X)) // 5).sum().where(ab.groupby(np.arange(len(X)) // 5).sum() >= 3); cor = w.corr(min_periods=50)
    cerca = {k: pd.DataFrame(M.astype(float)).rolling(11, min_periods=1, center=True).max().to_numpy() > 0 for k, M in se.items()}; pares = []
    for a, b in itertools.combinations(reglas, 2):
        u = [float(cerca[y][co[x]].mean() * 100) if len(co[x][0]) else 0 for x, y in ((a, b), (b, a))]; r = cor.loc[a, b]
        az = [float(np.nanmean([cerca[y][i][np.isfinite(Fs[20][i])].mean() for i in np.unique(co[x][0]) if np.isfinite(Fs[20][i]).any()]) * 100) if len(co[x][0]) else 0 for x, y in ((a, b), (b, a))]
        alto = any(v >= 50 and v >= 2 * w_ for v, w_ in zip(u, az)); bajo = all(v < 20 or v < 2 * w_ for v, w_ in zip(u, az))
        pares.append({"par": [a, b], "correlacion": r2(r), "coinciden_pct": [r2(z, 0) for z in u], "por_azar_pct": [r2(z, 0) for z in az], "es": "MISMA APUESTA" if r >= .7 or alto else "DISTINTAS" if r < .3 and bajo else "INTERMEDIA"})
        sale(nom, "B", pares[-1])
    sh = {k: r2(X[k].mean() / X[k].std() * 252 ** .5) for k in reglas}; eq = X.mean(axis=1); rho = float(np.nanmean(cor.to_numpy()[np.triu_indices(len(reglas), 1)])); N = len(reglas)
    sale(nom, "B_JUNTO", {"reglas": N, "correlacion_media": r2(rho), "equivalen_a_reglas_distintas": r2(N / (1 + (N - 1) * rho)), "sharpe_sobre_el_grupo_sin_comision": sh, "todas_juntas": r2(eq.mean() / eq.std() * 252 ** .5)})
    # B2
    ult = {k: pd.DataFrame(M.astype(float)).rolling(5, min_periods=1).max().to_numpy() > 0 for k, M in se.items()}; cuantas = sum(u.astype(int) for u in ult.values()); al = np.any(list(se.values()), axis=0)
    fa = {}; [fa.setdefault(FAM.get(k, "fuerza"), []).append(ult[k]) for k in reglas]; nf = sum(np.any(x, axis=0).astype(int) for x in fa.values())
    for h in (20, 60):
        F = Fs[h]; f = {"plazo": h}; gr = {"una": al & (cuantas == 1), "dos_o_mas": al & (cuantas >= 2), "tres_o_mas": al & (cuantas >= 3), "dos_familias": al & (nf >= 2), "una_familia": al & (nf == 1)}; z = {}
        for q, M in gr.items(): d, j = unicas(M, F, h); z[q] = (d, F[d, j] - G[h][d] - COSTO); f[q] = {"n": len(d), "ventaja": r2(z[q][1].mean()) if len(d) else None, "t": t_trim(z[q][1], d, FE)}
        for a, b in (("dos_o_mas", "una"), ("tres_o_mas", "una"), ("dos_familias", "una_familia")):
            f[f"{a}-{b}"] = dif_t(z[a], z[b])
        sale(nom, "B2", f)


def dif_t(a, b):
    """Diferencia de promedios con error por trimestres (los dos grupos comparten trimestre)."""
    if min(len(a[0]), len(b[0])) < 20: return None
    q = lambda d, x: pd.Series((x - x.mean()) / len(x)).groupby([tri_de(FE[i]) for i in d]).sum()
    e = q(*a).sub(q(*b), fill_value=0); d = a[1].mean() - b[1].mean(); G = len(e); s = np.sqrt((e ** 2).sum() * G / max(G - 1, 1)); return {"dif": r2(d), "t": r2(d / s)}


tri_de = lambda f: f"{f[:4]}-{(int(f[5:7]) - 1) // 3}"
FE = []


def correr(nom, P, fe, S, reglas, en, monto, lo=INI, extra=None):
    global FE
    FE = fe; T = len(fe); ps = partes(T, lo); arg = nom == "ARGENTINAS"; hs = sorted({h for k in [*reglas, "control_cruce_8_20"] for h in GR[k]["ruedas"]} | {20, 60}); Fs, G = IV.preparar(P, hs, en, monto)
    et = [tri_de(f) for f in fe]; u = {x: i for i, x in enumerate(sorted(set(et)))}; tri = np.array([u[x] for x in et]); Q = len(u); SU = {}
    sale(nom, {"papeles": P["C"].shape[1], "ruedas": T, "partes": [[fe[a], fe[b - 1]] for a, b in ps]})
    for k in [*reglas, "control_cruce_8_20"]:
        t0 = time.time(); ejes = GR[k]; casos = {}
        for c in itertools.product(*list(ejes.values())[:-1]):
            M = np.asarray(S[k](*c), bool).copy(); M[:lo] = False
            for h in ejes["ruedas"]: casos[(*c, h)] = unicas(M, Fs[h], h)
        su = parte_a(nom, k, casos, Fs, G, ps, tri, Q, arg)
        if k in reglas: SU[k] = su
        print("segundos", k, round(time.time() - t0), flush=True)
    if extra:
        h3 = GR["anticipador_arg"]["ruedas"]; F3, G3 = IV.preparar(P, h3, en, monto); parte_a(nom, "anticipador_arg", extra(F3), F3, G3, ps, tri, Q, arg)
    parte_a2(nom, SU, Q, arg); parte_b(nom, P, S, reglas, Fs, G, en)


def main(cual):
    from concurrent.futures import ThreadPoolExecutor
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    lado = lambda fe, r: [pd.Series(dict(gratis.yahoo(x, r)), dtype=float).reindex(fe).ffill().to_numpy() for x in ("SPY", "^VIX", "^TNX")]
    com = ["cazador_gap", "cazador_maximo52", "cazador_tendencia", "cazador_contraccion", "wallstreet", "historia_acompana"]
    if cual == "cedears":
        import esceptico as E
        fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(bajar(PP.universo("cedears"), "10y"), fe); L = lado(fe, "10y"); S = senales(P, L); verificar(P, S, L)
        am = S["panico"](-.08, 1.25).copy(); am[:INI] = False; g = E.con_ganancia(pd.DataFrame(am, fe, tks), SimpleNamespace(cal=fe, tks=tks)).to_numpy(bool); S["panico_gana"] = lambda c, v: S["panico"](c, v) & g
        correr("CEDEARS", P, fe, S, com + ["panico_gana"], "O", 0.0)
    elif cual in ("sp500", "sp400", "sp600"):
        ced = set(PP.universo("cedears"))
        if cual == "sp500": tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; xs = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))}
        else:
            tx = gratis._S.get(f"https://en.wikipedia.org/wiki/List_of_S%26P_{cual[2:]}_companies", timeout=30, headers={"User-Agent": "MesaDeDinero research (uso personal)"}).text
            xs = set(next(t for t in pd.read_html(io.StringIO(tx)) if "Symbol" in t.columns)["Symbol"].astype(str))
        otras = sorted(xs - ced - {"BRK.B", "GOOG"}); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
        if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
        P, _ = PP.panel({t: w for t, v in bajar(otras, "max").items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe); L = lado(fe, "max"); S = senales(P, L); verificar(P, S, L)
        correr(cual.upper(), P, fe, S, com, "O", 0.0)
    else:
        import esceptico as E
        from mesa.agentes import anticipadores as AA
        acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10); cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
        fe = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fe); S = senales(P, None); verificar(P, S, None)
        D = {t: pd.DataFrame([[x.get("o") or x["c"], x.get("h") or x["c"], x.get("l") or x["c"], x["c"], x.get("v") or 0] for x in f], [x["fecha"] for x in f], ["open", "high", "low", "close", "volume"]).astype(float) for t, f in acc.items()}
        def anti(F3):
            o = {}
            for m, h in itertools.product(*GR["anticipador_arg"].values()): o[(m, h)] = unicas(E.sig_anticipador(D, merv, rp, ccl, fe, h, m).reindex(index=fe, columns=tks).fillna(False).to_numpy(bool), F3[h], h)
            return o
        correr("ARGENTINAS", P, fe, S, ["rebote", "panico", "retroceso"], "C", 1e5, extra=anti)


def verificar(P, S, lados):
    """Con los valores de hoy, las mismas señales que las pruebas anteriores (0 distintas)."""
    a = {k: v for k, (v, _) in CC.reglas_cazador(P).items()}; a.update(panico=PP.s_panico(P), rebote=PP.s_rebote(P), retroceso=PP.s_retroceso(P))
    if lados: a["wallstreet"] = CC.regla_wallstreet(P, *lados)
    sale("VERIFICA", {k: [int(v[INI:].sum()), int((v[INI:] != S[k](*centro(k)[:-1])[INI:]).sum())] for k, v in a.items()})


if __name__ == "__main__":
    t0 = time.time(); main(sys.argv[1]); print("segundos", round(time.time() - t0))
