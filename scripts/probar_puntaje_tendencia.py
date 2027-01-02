"""30/12/2026 (pedido de Clau, por un tweet sobre pysystemtrade, de Robert Carver): tendencia con puntaje, en lugar de sí o no.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500, base de Ken French): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Precios en dólares con dividendos. Se decide con un cierre y se opera al cierre de la rueda siguiente.
Costo 0,6% por lado (1,2% ida y vuelta) sobre lo que se mueve de verdad; "doble" = 1,2% por lado.
PUNTAJE (números publicados por Carver, sin tocar): 6 pares de medias exponenciales (2/8, 4/16, 8/32, 16/64, 32/128, 64/256); cada diferencia se divide
  por lo que el papel se mueve en un día (desvío exponencial de 35 ruedas), se lleva a escala 10 (10,6 7,5 5,3 3,75 2,65 1,87), con tope 20; se promedian y se
  multiplica por 1,26. Hace falta un año de historia.
A) CUÁNTO TENER: cada papel tiene un lugar igual; se ocupa puntaje/10, entre 0 y 1 (sin vender en corto ni apalancarse). Lo que falta, en letras de EE.UU.
   Se revisa por semana y no se toca si la diferencia es menor a 10% del lugar ("zona de no tocar"). Contra MANTENER: lugares llenos, mismas revisiones y costos.
   GANA si con costo doble rinde más por año que mantener, en CEDEARs Y en S&P 500 fuera de CEDEARs. CUIDA si, con costo normal, la peor caída baja al menos
   un cuarto y cuesta 1 punto por año o menos, en los dos.
B) CUÁL COMPRAR: cada mes, los 20 de mayor puntaje, en partes iguales. Misma vara que el momentum del 28/12: (a) neto contra el grupo entero, rango 99% por
   semestres sobre cero; (b) en el 30% final, con costo doble, le gana por año al SPY y al grupo. En los DOS grupos.
Informan, no deciden: la misma regla con sí o no (puntaje > 0); cada par de medias solo; sin zona de no tocar; mantener siempre la misma proporción promedio;
mercado de EE.UU. de French 1927-2001 y 2002 a hoy; argentinas en dólares.
Testigos: puntajes corridos en el tiempo (60 corrimientos al azar); tramposa (mira la semana o el mes siguiente) tiene que pasar.
Límite: solo papeles que hoy existen y hoy son CEDEAR.
"""
import csv, io, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_momentum_tendencia as MT
from probar_momentum_tendencia import LADO, dice, ficha, r2, rango, simular

PARES = {2: 10.6, 4: 7.5, 8: 5.3, 16: 3.75, 32: 2.65, 64: 1.87}
FDM, BANDA = 1.26, .10


def puntajes(X):
    """Puntaje de cada par (con tope 20) y el combinado. Cada fila usa solo cierres hasta ese día."""
    listo = X.notna().cumsum() >= 256
    s = X.pct_change(fill_method=None).ewm(span=35, min_periods=35).std() * X
    u = {n: ((X.ewm(span=n).mean() - X.ewm(span=4 * n).mean()) / s.where(s > 0) * k).clip(-20, 20).where(listo & X.notna()) for n, k in PARES.items()}
    return u, sum(u.values()) / len(u) * FDM


def semanas(cal):
    k = np.array([f"{a}-{b:02d}" for a, b, _ in (pd.Timestamp(f).isocalendar() for f in cal)]); return np.flatnonzero(k[1:] != k[:-1])


def lugares(P, el, banda=BANDA):
    """P: parte del lugar que se ocupa (0 a 1). El lugar es 1 / papeles elegibles de ese día."""
    def f(m, w):
        e = el[m]; q = 1 / e.sum(); t = np.where(e, P[m], 0) * q; n = np.where(np.abs(t - w) > banda * q, t, w); n = np.where(e, n, 0); s = n.sum(); return n / s if s > 1 else n
    return f


def cuanto(nom, X, cal, caja, desde="2002-01", hasta="9", minimo=50, azar=60):
    C = X.to_numpy(float); u, F = puntajes(X); F = F.to_numpy(); el = np.isfinite(F); fe = np.array(cal); ms = semanas(cal)
    ms = ms[(fe[ms] >= desde) & (fe[ms] < hasta) & (ms + 1 < len(C))]; ms = ms[el[ms].sum(1) >= minimo]; cj = caja[ms[0] + 2:ms[-1] + 2]; T = len(ms) - 1; corte = int(T * .7); dc = ms[corte] - ms[0]
    sem = np.array([int(cal[m + 1][:4]) * 2 + (int(cal[m + 1][5:7]) > 6) for m in ms[:-1]]); an = 52.18; R = np.random.default_rng(20261230)
    p = lambda z: np.nan_to_num(np.clip(z / 10, 0, 1)); uno = np.ones(C.shape); P = p(F); q = np.array([P[m][el[m]].mean() for m in ms[:-1]]).mean()
    V = {"mantener": (uno, BANDA), "puntaje": (P, BANDA), "si_o_no": ((np.nan_to_num(F) > 0).astype(float), BANDA), "puntaje_sin_zona": (P, 0), "proporcion_fija": (uno * q, BANDA), **{f"solo_{n}_{4 * n}": (p(u[n].to_numpy()), BANDA) for n in PARES}}
    dice(nom, papeles=C.shape[1], elegibles=[int(el[ms].sum(1).min()), int(el[ms].sum(1).max())], desde=cal[ms[0] + 2], hasta=cal[ms[-1] + 1], final_desde=cal[ms[corte] + 2], semanas=T, ocupado_promedio_pct=r2(q * 100))
    O, A = {}, {}
    for k, (z, b) in V.items():
        for l, t in ((LADO, "normal"), (2 * LADO, "doble"), (0, "sin_costo")):
            o = O[k, t] = simular(C, lugares(z, el, b), caja, l, ms); A[k, t] = ficha(o[0], cj)
            dice(nom, regla=k, costo=t, todo=A[k, t], final=ficha(o[0][dc:], cj[dc:]), mueve_por_anio_pct=r2(o[2][1:].mean() * an * 100))
    for a, b in (("puntaje", "mantener"), ("puntaje", "si_o_no"), ("puntaje", "proporcion_fija"), ("puntaje", "puntaje_sin_zona")):
        for t in ("normal", "sin_costo"): x = (O[a, t][1] - O[b, t][1]) * 100 * an; dice(nom, compara=f"{a} contra {b}", costo=t, puntos_por_anio=r2(x.mean()), rango99=rango(x, sem, R))
    if azar:
        az = []
        for _ in range(azar):  # solo se corren las ruedas medidas; donde no había puntaje va la proporción promedio
            k = int(R.integers(60, len(C) - ms[0] - 60)); Q = np.where(el, P, q); Q[ms[0]:] = np.roll(Q[ms[0]:], k, 0); az.append(ficha(simular(C, lugares(Q, el), caja, 0, ms)[0], cj)["anual"])
        dice(nom, testigo="puntaje corrido, sin costo", anual=[r2(v) for v in np.percentile(az, [5, 50, 95])], puntaje=A["puntaje", "sin_costo"]["anual"], azar_igual_o_mejor_pct=r2((np.array(az) >= A["puntaje", "sin_costo"]["anual"]).mean() * 100))
    Z = np.zeros(C.shape)
    for k in range(T): Z[ms[k]] = np.nan_to_num(C[ms[k + 1] + 1] / C[ms[k] + 1]) > 1
    dice(nom, testigo="tramposa, costo normal", todo=ficha(simular(C, lugares(Z, el), caja, LADO, ms)[0], cj))
    h, f = A["mantener", "normal"], A["puntaje", "normal"]; g = A["puntaje", "doble"]["anual"] > A["mantener", "doble"]["anual"]; c = f["peor_caida"] >= .75 * h["peor_caida"] and h["anual"] - f["anual"] <= 1
    dice(nom, VARA_A={"gana": bool(g), "cuida": bool(c)}); return bool(g), bool(c)


def cual(nom, X, cal, spy, caja, n=20, desde="2002-01"):
    C = X.to_numpy(float); u, _ = puntajes(X); F = (sum(u.values()) / len(u)).to_numpy(); el = np.isfinite(F); ms = MT.finmes(cal); ms = ms[(np.array(cal)[ms] >= desde) & (ms + 1 < len(C))]; ms = ms[el[ms].sum(1) >= n * 2.5]
    cj = caja[ms[0] + 2:ms[-1] + 2]; sem = np.array([int(cal[m + 1][:4]) * 2 + (int(cal[m + 1][5:7]) > 6) for m in ms[:-1]]); corte = int((len(ms) - 1) * .7); dc = ms[corte] - ms[0]; R = np.random.default_rng(20261230)
    def top(M):
        def f(m, w): x = np.where(el[m] & np.isfinite(M[m]), M[m], -np.inf); p = np.zeros(C.shape[1]); s = np.argsort(-x, kind="stable")[:n]; p[s[np.isfinite(x[s])]] = 1 / n; return p
        return f
    G = simular(C, lambda m, w: el[m] / el[m].sum(), caja, 0, ms); S = simular(spy[:, None], lambda m, w: np.ones(1), caja, 0, ms)
    dice(nom, cual=True, meses=len(ms) - 1, desde=cal[ms[0] + 2], final_desde=cal[ms[corte] + 2]); fin = {}
    for k, o in (("grupo", G), ("SPY", S)): fin[k] = ficha(o[0][dc:], cj[dc:]); dice(nom, cartera=k, todo=ficha(o[0], cj), final=fin[k])
    out = {}
    for l, t in ((LADO, "normal"), (2 * LADO, "doble"), (0, "sin_costo")):
        o = simular(C, top(F), caja, l, ms); x = (o[1] - G[1]) * 100; out[t] = {"todo": ficha(o[0], cj), "final": ficha(o[0][dc:], cj[dc:]), "contra_grupo_por_mes": r2(x.mean()), "rango99": rango(x, sem, R), "rota_por_mes_pct": r2(o[2][1:].mean() * 100)}; dice(nom, cartera="20 de mayor puntaje", costo=t, **out[t])
    Z = np.full(C.shape, np.nan)
    for k in range(len(ms) - 1): Z[ms[k]] = C[ms[k + 1] + 1] / C[ms[k] + 1]
    x = (simular(C, top(Z), caja, LADO, ms)[1] - G[1]) * 100; dice(nom, testigo="tramposa", por_mes=r2(x.mean()), rango99=rango(x, sem, R))
    a = out["normal"]["rango99"][0] > 0; b = all(out["doble"]["final"]["anual"] > v["anual"] for v in fin.values()); dice(nom, VARA_B={"a_contra_grupo": bool(a), "b_final_costo_doble": bool(b), "pasa": bool(a and b)}); return bool(a and b)


def main():
    import probar_permutacion as PP
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    S = MT.bajar_adj("SPY"); cal = list(S.index)
    if len(cal) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    irx = MT.bajar_adj("^IRX").reindex(cal).ffill().fillna(0).to_numpy() / 100; caja = np.concatenate([[0], np.maximum(irx[:-1], 0) / 252]); spy = S.to_numpy()
    ced = PP.universo("cedears"); X = MT.panel(ced, cal)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; Y = MT.panel(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), cal)
    a1, a2 = cuanto("CEDEARS", X, cal, caja), cuanto("SP_FUERA", Y, cal, caja); b1, b2 = cual("CEDEARS", X, cal, spy, caja), cual("SP_FUERA", Y, cal, spy, caja)
    print("@@ VARA A", {"gana": a1[0] and a2[0], "cuida": a1[1] and a2[1]}, "VARA B", {"pasa": b1 and b2}, flush=True)
    print("@@ INFORMAN", flush=True)
    D = MT.filas(MT.french("F-F_Research_Data_Factors_daily"), 8); fe = [f"{x[:4]}-{x[4:6]}-{x[6:]}" for x in D.index]; I = pd.DataFrame({"mercado": np.cumprod(1 + (D[0] + D[3]).to_numpy() / 100)}, index=fe); rf = D[3].to_numpy() / 100
    cuanto("FRENCH_1927_2001", I, fe, rf, desde="1927", hasta="2002", minimo=1); cuanto("FRENCH_2002_hoy", I, fe, rf, desde="2001-12-20", minimo=1)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    B = MT.limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa); cuanto("ARGENTINAS", B, fa, pd.Series(caja, cal).reindex(fa).fillna(0).to_numpy(), desde="0", minimo=20)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
