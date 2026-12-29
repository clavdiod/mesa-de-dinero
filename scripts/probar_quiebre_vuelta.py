"""28/12/2026 (por un tweet con 20 láminas de velas de 5 minutos): quiebre + vuelta al nivel + rebote, y cruce de medias 8/21, en velas DIARIAS.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar; no se ajusta. Compra al día siguiente (EE.UU. apertura, argentinas cierre). Costo 1,2%.
Resistencia: último máximo que fue el mayor de las 10 ruedas de antes y las 10 de después (se conoce recién 10 ruedas más tarde), de hasta 60 ruedas.
Secuencia: (1) cierre arriba de la resistencia; (2) en 1 a 10 ruedas el mínimo vuelve al nivel (a 0,25 ATR o menos); (3) en 1 a 5 ruedas más, cierre
  arriba del máximo de la vela que volvió. Un cierre debajo del nivel en cualquier momento la anula ("I pass if").
COMPRAR a 20 ruedas (10 y 60 informan), contra el promedio del grupo en los mismos días, neto de costo:
  vuelta: la secuencia. vuelta_8_21: además media exponencial de 8 arriba de la de 21. cruce: la de 8 cruza arriba de la de 21.
  cruce_vuelta (lámina 1): cruce en las 20 ruedas previas al quiebre y después la secuencia.
  vuelta_con_salida: vende al cerrar debajo del nivel, o a las 60 ruedas. cruce_con_salida: vende cuando la de 8 queda debajo de la de 21, o a las 120.
  Informa: quiebre (comprar en el quiebre, sin esperar la vuelta).
VENDER a 20 ruedas (sin costo), sirve si después rinde MENOS que el grupo: vuelta_abajo (la secuencia en espejo) y cruce_abajo.
Vara: rango 99% por semestres del lado correcto en los DOS exámenes (CEDEARs desde 12/2016; S&P fuera de CEDEARs desde 2002). Argentinas informa.
Testigos: azar no pasa; tramposa sí. Límites: solo papeles que hoy existen; no se prueba lo intradiario (5 minutos, preapertura, primeros 15 minutos).
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_burbujas as B
import probar_permutacion as PP
from probar_permutacion import atras, rol

r2 = A.r2
ema = lambda X, n: pd.DataFrame(X).ewm(span=n, adjust=False).mean().to_numpy()
M, VIDA, VUELVE, CONFIRMA, TOL = 10, 60, 10, 5, .25


def espejo(P): return {**P, "O": -P["O"], "C": -P["C"], "H": -P["L"], "L": -P["H"]}


def secuencia(P):
    """quiebre, señal (secuencia completa), nivel y día del quiebre de cada señal. Solo usa datos hasta el día t."""
    H, L, C = P["H"], P["L"], P["C"]; T, N = C.shape; ca = atras(C, 1)
    tr = np.where(np.isfinite(ca), np.maximum(H, ca) - np.minimum(L, ca), H - L); at = pd.DataFrame(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    mx = rol(H, 2 * M + 1, "max")  # en t: máximo de t-20 a t; el candidato es t-10
    q, s = np.zeros(C.shape, bool), np.zeros(C.shape, bool); niv, dq = np.full(C.shape, np.nan), np.zeros(C.shape, int)
    est, k = np.zeros(N, int), np.zeros(N, int); n, dn, m, hr, d0 = np.full(N, np.nan), np.zeros(N, int), np.full(N, np.nan), np.full(N, np.nan), np.zeros(N, int)
    for t in range(2 * M + 1, T):
        c, h, l = C[t], H[t], L[t]
        e1, e2 = est == 1, est == 2; k[e1 | e2] += 1  # las que ya estaban en curso
        mal = (e1 | e2) & ~(c >= m); est[mal] = 0
        sg = e2 & ~mal & (c > hr); s[t, sg] = True; niv[t, sg] = m[sg]; dq[t, sg] = d0[sg]; est[sg] = 0
        est[e2 & ~mal & ~sg & (k >= CONFIRMA)] = 0
        v = e1 & ~mal & (l <= m + TOL * at[t]); est[v] = 2; k[v] = 0; hr[v] = h[v]
        est[e1 & ~mal & ~v & (k >= VUELVE)] = 0
        n[t - dn > VIDA] = np.nan
        b = (c > n) & (C[t - 1] <= n); q[t, b] = True
        ab = b & (est == 0); est[ab] = 1; k[ab] = 0; m[ab] = n[ab]; d0[ab] = t
        n[c > n] = np.nan
        p = (H[t - M] == mx[t]) & (c <= H[t - M]); n[p] = H[t - M][p]; dn[p] = t - M  # se usa desde mañana
    return q, s, niv, dq


def senales(P):
    C = P["C"]; e8, e21 = ema(C, 8), ema(C, 21); up = e8 > e21; ay = np.vstack([up[:1], up[:-1]]); cru, cab = up & ~ay, ~up & ay & np.isfinite(C)
    q, s, niv, dq = secuencia(P); _, sa, _, _ = secuencia(espejo(P))
    cv = np.zeros_like(s); cs = np.cumsum(cru, 0)
    for t, j in zip(*np.nonzero(s)): a = dq[t, j]; cv[t, j] = cs[a, j] - cs[max(a - 20, 0), j] > 0
    return {"vuelta": s, "vuelta_8_21": s & up, "cruce": cru, "cruce_vuelta": cv, "quiebre": q, "vuelta_abajo": sa, "cruce_abajo": cab}, niv, up


def comprar(S, F, h, sem, R, costo=1.2):
    d, j = PP.unicas(S, F, h)
    if len(d) < 40: return {"casos": len(d), "sin": "pocos"}
    with np.errstate(all="ignore"): g = np.nanmean(F, 1); gs = np.nanmean(np.where(np.isfinite(F), F > 0, np.nan), 1) * 100
    f = F[d, j]; x = f - g[d] - costo; q = B.rango(x, sem[d], R)
    return {"casos": len(d), "papeles": len(set(j)), "rinde": r2(f.mean()), "mediana": r2(np.median(f)), "suben": r2((f > 0).mean() * 100), "suben_grupo": r2(gs[d].mean()), "grupo": r2(g[d].mean()), "neto": r2(x.mean()), "rango99": q, "bruto_rango99": [r2(v + costo) for v in q], "peor5": r2(A.peor(f)), "mejor5": r2(-A.peor(-f)), "pasa": bool(q[0] > 0 if costo else q[1] < 0)}


def con_salida(S, P, F, sem, R, fuera, tope):
    """Compra al día siguiente; decide con el cierre y vende al día siguiente. `fuera(t, a, b)`: hay que salir."""
    O, C = P[PP.OPC["entrada"]], P["C"]; d, j = PP.unicas(S, F, 1); T = len(C); x, f, g, du, lib = [], [], [], [], {}
    with np.errstate(all="ignore"): idx = np.concatenate([[0], np.nancumsum(np.log1p(np.nanmean(np.clip(C[1:] / C[:-1] - 1, -.6, .6), 1)))])
    for a, b in zip(d, j):
        i = a + 1
        if i + tope + 1 >= T or a < lib.get(b, 0): continue
        t = i
        while t - i < tope and not fuera(t, a, b): t += 1
        r = (O[t + 1, b] / O[i, b] - 1) * 100; f.append(r - 1.2); x.append(r - 1.2 - (np.exp(idx[t + 1] - idx[a]) - 1) * 100); g.append(sem[a]); du.append(t - i); lib[b] = t
    if len(x) < 40: return {"casos": len(x), "sin": "pocos"}
    x, f = np.array(x), np.array(f); q = B.rango(x, np.array(g), R)
    return {"casos": len(x), "rinde_neto": r2(f.mean()), "gana": r2((f > 0).mean() * 100), "ganancia_media": r2(f[f > 0].mean()), "perdida_media": r2(f[f <= 0].mean()), "neto": r2(x.mean()), "rango99": q, "bruto_rango99": [r2(v + 1.2) for v in q], "dura": r2(np.mean(du)), "pasa": bool(q[0] > 0)}


def medir(nom, P, fe, desde):
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); i0 = max(np.searchsorted(fe, desde), 260); v = {}
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True); F = {h: PP.futuro(P, h) for h in (10, 20, 60)}; corta = lambda S: np.where((np.arange(T)[:, None] >= i0) & np.isfinite(atras(C, 60)), S, False)
    with np.errstate(all="ignore"): S, niv, up = senales(P); S = {n: corta(s) for n, s in S.items()}
    dice(papeles=N, desde=fe[i0], hasta=fe[-1], quiebres=int(S["quiebre"].sum()), secuencias=int(S["vuelta"].sum()))
    for n in ("vuelta", "vuelta_8_21", "cruce", "cruce_vuelta", "quiebre"):
        o = comprar(S[n], F[20], 20, sem, R); dice(comprar=n, plazo=20, informa=n == "quiebre", **o)
        if n != "quiebre": v[n] = o.get("pasa")
        for h in (10, 60): dice(comprar=n, plazo=h, informa=True, **comprar(S[n], F[h], h, sem, R))
    for n, s, fu, tp in (("vuelta_con_salida", "vuelta", lambda t, a, b: C[t, b] < niv[a, b], 60), ("cruce_con_salida", "cruce", lambda t, a, b: not up[t, b], 120)):
        o = con_salida(S[s], P, F[10], sem, R, fu, tp); v[n] = o.get("pasa"); dice(comprar=n, **o)
    for n in ("vuelta_abajo", "cruce_abajo"): o = comprar(S[n], F[20], 20, sem, R, 0); v[n] = o.get("pasa"); dice(vender=n, plazo=20, **o)
    with np.errstate(all="ignore"): t = {"testigo_azar": corta(R.random(C.shape) < .01), "testigo_tramposa": corta((F[20] > 3) & (R.random(C.shape) < .02))}
    for n, s in t.items(): o = comprar(s, F[20], 20, sem, R); v[n] = o.get("pasa"); dice(prueba=n, **o)
    return v


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); x = medir("CEDEARS", P, spy, "2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    P, _ = PP.panel(lim(A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")), spy); y = medir("SP", P, spy, "2002"); print("@@ VARA", json.dumps({n: [x.get(n), y.get(n)] for n in x}), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe, "0")


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
