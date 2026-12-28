"""27/12/2026 (pedido de Clau, por un tweet con 10 modelos matemáticos): el detector de burbujas LPPLS como aviso para vender ganadoras.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
LPPLS: ln(precio) = A + B(tc-t)^m + C1(tc-t)^m cos(w ln(tc-t)) + C2(tc-t)^m sen(w ln(tc-t)): suba que se acelera, con oscilaciones cada vez más rápidas, hasta tc.
  Se busca el mejor ajuste en una grilla (9 tc, 11 m, 31 w) para 7 ventanas de 60 a 240 cierres. Un ajuste es "burbuja" con los filtros habituales:
  B<0, m de 0,1 a 0,9, w de 6 a 13, tc dentro de las próximas 40 ruedas, amortiguación m|B|/(w|C|) de 0,5 o más y 2,5 oscilaciones o más.
Casos: papeles que sumaron 25% o más en 63 ruedas, mirados cada 5 ruedas. AVISO = 2 o más de las 7 ventanas dicen burbuja.
Comparación: hasta 5 ganadoras del MISMO día sin aviso, las de suba más parecida en 63 ruedas (diferencia de hasta 15 puntos).
Principal: 40 ruedas. Sirve para vender si después rinde MENOS que las comparables. Informan: 20 y 60 ruedas; 1 o más y 4 o más ventanas;
  y cuántas veces cae 15% o más desde la compra en ese plazo (cierres).
Operación al día siguiente: EE.UU. en la apertura; ARG al cierre (dólares CCL, US$ 100.000 por día o más). Un caso por papel por plazo.
Vara: rango 99%, sorteando semestres enteros, debajo de cero en los DOS exámenes (CEDEARs desde 12/2016; S&P 500 fuera de CEDEARs desde 2002).
Testigos: azar no pasa; tramposa (mira el futuro) sí. Límite: solo papeles que hoy existen (los que explotaron y desaparecieron no están; eso le juega en contra al aviso).
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

r2, VENT = A.r2, (60, 90, 120, 150, 180, 210, 240)
TC, M, W = (1, 5, 10, 15, 20, 30, 40, 60, 90), (.05, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.2), np.arange(3, 18.1, .5)
NODOS = np.array([(a, b, c) for a in TC for b in M for c in W])


def base(n):
    """Q (nodos x 4 x n) ortonormal y R inversa: depende solo del largo de la ventana, no de los precios."""
    t = np.arange(n); d = NODOS[:, :1] + (n - 1 - t); p = d ** NODOS[:, 1:2]; f = NODOS[:, 2:] * np.log(d)
    X = np.stack([np.ones_like(p), p, p * np.cos(f), p * np.sin(f)], 2); Q, R = np.linalg.qr(X)
    return Q.transpose(0, 2, 1).astype(np.float32).reshape(-1, n), np.linalg.inv(R)


BASES = {}


def burbuja(Y):
    """Y: casos x n (ln precio). ¿El mejor ajuste cumple los filtros?"""
    n = Y.shape[1]
    if n not in BASES: BASES[n] = base(n)
    Q, Ri = BASES[n]; Y = (Y - Y.mean(1, keepdims=True)).astype(np.float32); out = np.zeros(len(Y), bool)
    for s in range(0, len(Y), 512):
        P = (Q @ Y[s:s + 512].T).reshape(len(NODOS), 4, -1); k = (P ** 2).sum(1).argmax(0); c = np.arange(P.shape[2])
        b = np.einsum("cij,cj->ci", Ri[k], P[k, :, c]); tc, m, w = NODOS[k].T; C = np.hypot(b[:, 2], b[:, 3]); osc = w / (2 * np.pi) * np.log((tc + n - 1) / tc)
        out[s:s + 512] = (b[:, 1] < 0) & (m >= .1) & (m <= .9) & (w >= 6) & (w <= 13) & (tc <= 40) & (m * np.abs(b[:, 1]) >= .5 * w * C) & (osc >= 2.5)
    return out


def rango(x, g, R, a=99):
    u, inv = np.unique(g, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def peor_cierre(P, h):
    """Peor cierre dentro de las h ruedas, contra el precio de compra (%)."""
    C, X = P["C"], P[PP.OPC["entrada"]]; mn = pd.DataFrame(C[::-1]).rolling(h, min_periods=h).min().to_numpy()[::-1]; out = np.full_like(C, np.nan); out[:-1] = (mn[1:] / X[1:] - 1) * 100
    return out


def una(S, gan, r63, F, D, h, sem, R):
    d, j = unicas(S, F, h); ok = gan & ~S & np.isfinite(F); x, y, f, cd, cc, dd, jj = [], [], [], [], [], [], []
    for a, b in zip(d, j):
        q = np.flatnonzero(ok[a]); q = q[np.abs(r63[a, q] - r63[a, b]) <= .15]
        if not len(q): continue
        q = q[np.argsort(np.abs(r63[a, q] - r63[a, b]))[:5]]; f.append(F[a, b]); y.append(F[a, q].mean()); cd.append(D[a, b] <= -15); cc.append((D[a, q] <= -15).mean()); dd.append(a); jj.append(b); x.append(np.median(F[a, q]))
    if len(f) < 40: return {"n": len(f), "sin": "pocos"}
    f, y, x = map(np.array, (f, y, x)); g = sem[np.array(dd)]; z = f - y; q = rango(z, g, R); cd, cc = np.array(cd, float) * 100, np.array(cc) * 100
    return {"n": len(f), "sin_comparable": len(d) - len(f), "papeles": len(set(jj)), "semestres": len(set(g)), "aviso": r2(f.mean()), "comparables": r2(y.mean()), "diferencia": r2(z.mean()), "rango99": q, "mediana_aviso": r2(np.median(f)),
            "mediana_dif": r2(np.median(z)), "cae15_pct": [r2(cd.mean()), r2(cc.mean())], "cae15_dif_rango99": rango(cd - cc, g, R), "peor5": r2(A.peor(f)), "pasa": bool(q[1] < 0)}


def medir(nom, P, fe, desde="0", hasta="9"):
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261227); a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); v = {}
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
    with np.errstate(all="ignore"): r63 = C / atras(C, 63) - 1; gan = (r63 >= .25) & (np.arange(T)[:, None] % 5 == 0) & np.isfinite(PP.futuro(P, 1)); L = np.log(C)
    gan &= np.isfinite(atras(C, max(VENT))); gan[:max(a, max(VENT))] = False; gan[z:] = False; d, j = np.nonzero(gan); K = np.zeros((T, N), int); por = {}
    for n in VENT:
        b = np.zeros(len(d), bool)
        for s in range(0, len(d), 4096): i = d[s:s + 4096, None] - np.arange(n - 1, -1, -1); b[s:s + 4096] = burbuja(L[i, j[s:s + 4096, None]])
        K[d, j] += b; por[n] = r2(b.mean() * 100)
    dice(papeles=N, desde=fe[a], hasta=fe[min(z, T) - 1], ganadoras=len(d), burbuja_por_ventana_pct=por, avisos_pct={k: r2((K[d, j] >= k).mean() * 100) for k in (1, 2, 4)})
    F = {h: PP.futuro(P, h) for h in (20, 40, 60)}; D = {h: peor_cierre(P, h) for h in F}
    for k, h in ((2, 40), (2, 20), (2, 60), (1, 40), (4, 40)):
        o = una(K >= k, gan, r63, F[h], D[h], h, sem, R); dice(ventanas=k, plazo=h, principal=(k, h) == (2, 40), **o)
        if (k, h) == (2, 40): v["AVISO"] = o.get("pasa")
    with np.errstate(all="ignore"): t = {"testigo_azar": gan & (R.random(C.shape) < .1), "testigo_tramposa": gan & (F[40] < 0) & (R.random(C.shape) < .2)}
    for k, S in t.items(): o = una(S, gan, r63, F[40], D[40], 40, sem, R); v[k] = o.get("pasa"); dice(prueba=k, plazo=40, **o)
    return v


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_2002_2016", P, spy, hasta="2016-12-27"); x = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy); print("@@ VARA", json.dumps({k: [x.get(k), y.get(k)] for k in x}), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
