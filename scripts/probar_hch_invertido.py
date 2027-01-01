"""1/1/2027 (Clau, tweet de @mzgaangy con combinaciones de figuras): hombro-cabeza-hombro invertido para comprar. SOLO PRUEBA. NO mezclar en main.
Fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa.
De dónde sale: mirando 18 combinaciones en 8 papeles, esta figura sola dio +8,6 puntos a 20 ruedas en GGAL, YPFD, PAMP y BMA (37 casos). Como se eligió mirando esos 4,
  esos 4 NO cuentan para decidir: el examen son TODAS LAS DEMÁS argentinas.

Definido ANTES de mirar resultados; no se ajusta. La misma regla de esa primera mirada, en logaritmos y velas diarias:
  piso = mínimo de las 3 ruedas anteriores y las 3 siguientes (se conoce 3 después; si hay dos a 2 ruedas o menos, vale el primero). Tres pisos seguidos en 80 ruedas o menos;
  la cabeza 0,5 ATR (20) o más debajo de los dos hombros; los hombros a 1,5 ATR o menos entre sí; entre los hombros y la cabeza, tiempos en relación de 1/3 a 3;
  los dos techos del medio a 1,5 ATR o menos entre sí. Señal = cierre que cruza el techo más alto, desde 3 y antes de 30 ruedas del último hombro, sin perforar la cabeza.
  Se compra en la rueda siguiente (argentinas al cierre, EE.UU. en la apertura). Un caso por papel cada 20 ruedas. 1,2% ida y vuelta.
  Gráfico en PESOS (lo que se ve en la pantalla) y en DÓLARES CCL; la ganancia siempre en dólares.
  SENAL = vender a 20 ruedas (10 y 60 informan). PLAN (informa) = alarma dentro del día en la cabeza, nunca a más de 8%, hasta 60 ruedas.
VARA: a 20 ruedas, neto, contra el promedio del grupo en las mismas ruedas, rango 99% por semestres sobre cero, en las argentinas que no son esas 4, con el gráfico en pesos Y en dólares.
  Si además pasa en CEDEARs (desde 12/2016) y S&P 500 fuera de CEDEARs (desde 2003), es general; si no, solo argentina. Con menos de 100 casos no se decide.
Testigo: el mercado inventado (--inventado) no tiene que pasar. Límites: solo papeles que hoy existen; la figura a ojo puede verse distinta."""
import csv, io, json, os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_cuatro_formas as Q
import probar_elliott as E
import probar_permutacion as PP
r2, COM, VISTAS = A.r2, 1.2, {"GGAL", "YPFD", "PAMP", "BMA"}


def buscar(h, l, c):
    """[(rueda de la señal, mínimo de la cabeza)]"""
    H, L, C = np.log(h), np.log(l), np.log(c); n = len(C); pc = np.r_[C[0], C[:-1]]; out = []
    atr = pd.Series(np.maximum(H, pc) - np.minimum(L, pc)).rolling(20, min_periods=5).mean().shift().bfill().to_numpy()
    lo = [i for i in range(3, n - 3) if L[i] == L[i - 3:i + 4].min() and H[i] > L[i]]
    lo = [i for q, i in enumerate(lo) if q == 0 or i - lo[q - 1] > 2]
    for i, m, d in zip(lo, lo[1:], lo[2:]):
        a = atr[d]
        if not (L[m] < min(L[i], L[d]) - .5 * a and abs(L[i] - L[d]) <= 1.5 * a and d - i <= 80 and 1 / 3 <= (m - i) / (d - m) <= 3): continue
        t1, t2 = H[i:m + 1].max(), H[m:d + 1].max(); niv = max(t1, t2)
        if abs(t1 - t2) > 1.5 * a: continue
        for t in range(d + 3, min(n, d + 30)):
            if L[t] < L[m]: break
            if C[t] > niv and C[t - 1] <= niv: out.append((t, m)); break
    return sorted(set(out))


def medir(nom, P, G, tk, fe, usar, desde="0"):
    """P = precios para la ganancia; G = precios del gráfico donde se busca la figura; usar = papeles que cuentan."""
    O, H, L, C = (P[k] for k in "OHLC"); T, N = C.shape; R = np.random.default_rng(20270101); a0 = max(61, int(np.searchsorted(fe, desde)))
    en = P[PP.OPC["entrada"]]; ci = PP.OPC["entrada"] == "C"; F = PP.futuro(P, 20); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); w = []
    with np.errstate(all="ignore"): I = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / PP.atras(C, 1) - 1, -.6, .6), axis=1))).cumsum())
    for j in range(N):
        v = np.flatnonzero(np.isfinite(C[:, j]) & np.isfinite(G["C"][:, j]) & (G["L"][:, j] > 0))
        if tk[j] not in usar or len(v) < 320: continue
        b, u = v[0], -99
        for t, m in buscar(G["H"][b:, j], G["L"][b:, j], G["C"][b:, j]):
            t, m = t + b, m + b
            if t >= a0 and t < T - 63 and t - u >= 20 and np.isfinite(F[t, j]): w.append((t, j, L[m, j])); u = t
    if len(w) < 20: print("@@", nom, {"pocos": len(w)}, flush=True); return None
    d, j = np.array([x[0] for x in w]), np.array([x[1] for x in w])
    def dice(k, g, i, t):
        n = np.array(g, float) - COM; i, t = np.array(i), np.array(t); x = n - (I[t] / I[i] - 1) * 100; an = np.array([int(fe[z][:4]) for z in i])
        o = {"casos": len(n), "papeles": len(set(j)), "ganan_pct": r2((n > 0).mean() * 100), "neto": r2(n.mean()), "mediana": r2(np.median(n)), "contra_grupo": r2(x.mean()), "rango99_grupo": Q.rango(x, sem[i], R),
             "sin_comision_contra_grupo": r2(x.mean() + COM), "peor5": r2(A.peor(n)), "mejor": r2(n.max()), "por_mitad": [r2(x[s].mean()) if s.any() else None for s in (an < 2022, an >= 2022)], "sin_5_mejores": r2(np.sort(x)[:-5].mean())}
        print("@@", nom, k, json.dumps(o), flush=True); return o
    res = {h: dice(f"SENAL {h}", (C[d + h, j] / en[d + 1, j] - 1) * 100, d, d + h) for h in (20, 10, 60)}
    r = [(E.plan(en[t + 1, x], O[:, x], H[:, x], L[:, x], C[:, x], t + 1 + ci, p, np.inf, True, ci), t) for t, x, p in w]; r = [(y, t) for y, t in r if y]
    if r: dice("PLAN", [y[0] for y, _ in r], [t for _, t in r], [y[1] for y, _ in r])
    return res[20]


def inventado():
    R = np.random.default_rng(2); T, N = 5000, 120; m = R.normal(.0003, .009, (T, 1)) + R.normal(0, .016, (T, N)); C = 50 * np.exp(m.cumsum(0)); O = np.vstack([C[:1], C[:-1]]) * np.exp(R.normal(0, .003, (T, N)))
    a = np.abs(R.normal(0, .007, (2, T, N))); P = {"O": O, "H": np.maximum(O, C) * np.exp(a[0]), "L": np.minimum(O, C) * np.exp(-a[1]), "C": C, "V": np.ones((T, N))}; tk = [str(i) for i in range(N)]
    medir("INVENTADO", P, P, tk, [str(x)[:10] for x in pd.bdate_range("2004-01-01", periods=T)], set(tk))


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    P, tk = PP.panel(acc, fa); pes = {}
    for t in tk:
        x = AA.sin_saltos(gratis.yahoo_ohlcv(t + ".BA", "10y")); f = {q["fecha"] for q in acc[t]}; pes[t] = [q for q in x if q["fecha"] in f]
    G, tg = PP.panel(pes, fa); assert tg == tk
    PP.OPC.update(entrada="C", monto=1e5); print("@@ ARGENTINAS papeles", len(tk), fa[0], fa[-1], flush=True); V = {}
    for g, M in (("PESOS", G), ("DOLARES", P)):
        V[g] = medir(f"ARG_OTRAS {g}", P, M, tk, fa, set(tk) - VISTAS); medir(f"ARG_LAS_4_YA_VISTAS {g}", P, M, tk, fa, VISTAS); medir(f"ARG_TODAS {g}", P, M, tk, fa, set(tk))
    PP.OPC.update(entrada="O", monto=0.0); ced = PP.universo("cedears"); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; SE = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))}
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    for nom, u, des in (("CEDEARS", ced, "2016-12-27"), ("SP500", sorted(SE - set(ced) - {"BRK.B", "GOOG"}), "0")):
        P, tk = PP.panel(lim(A.bajar(u, "max")), fe); print("@@", nom, "papeles", len(tk), flush=True); V[nom] = medir(nom, P, P, tk, fe, set(tk), des)
    print("@@ VARA", {k: bool(v and v["casos"] >= 100 and v["rango99_grupo"][0] > 0) for k, v in V.items()}, flush=True)


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
