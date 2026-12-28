"""28/12/2026 (por un tweet en chino sobre una copia gratis del indicador "Squeeze Pro"): ¿sirve para comprar la compresión que "se suelta"?
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar; no se ajusta. Velas diarias. Compra al día siguiente (EE.UU. apertura, argentinas cierre). Costo 1,2%.
La cuenta es la fórmula pública de Bollinger dentro de Keltner con los valores normales (20 ruedas; 2 desvíos; Keltner 1, 1,5 y 2), escrita de cero.
COMPRAR a 20 ruedas, contra el promedio del grupo en los mismos días, neto de costo:
  suelta: ayer había compresión y hoy no, media de 8 arriba de la de 34 e impulso positivo ("FIRE").
  suelta_fuerte: igual, con 6 ruedas o más de compresión que llegó a media o alta.
  lista: rueda 6 de la compresión, medias de 8 y 34 subiendo, impulso positivo, precio entre las dos medias y a menos de 1 ATR de la de 21 ("LONG READY").
  suelta_con_salida: mitad al cerrar 2 ATR arriba de la media de 21, todo a 3 ATR; todo si la de 8 queda debajo de la de 34 o el impulso se da vuelta; 60 ruedas máximo.
VENDER a 20 ruedas (sin costo): suelta_abajo, la misma señal para el otro lado; sirve si después rinde MENOS que el grupo.
Aparte, informa: ¿después de soltarse el movimiento es más grande que lo normal del papel, para cualquier lado?
Vara: rango 99% por semestres del lado correcto en los DOS exámenes (CEDEARs desde 12/2016; S&P fuera de CEDEARs desde 2002). Argentinas informa.
Testigos: azar no pasa; tramposa sí. Límite: solo papeles que hoy existen. No se prueba lo intradiario ni con opciones, que es donde más lo usa su autor.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_burbujas as B
import probar_permutacion as PP
from probar_permutacion import atras, rol

r2 = A.r2; ema = lambda X, n: pd.DataFrame(X).ewm(span=n, adjust=False).mean().to_numpy()


def recta(Y, n=20):
    """Valor final de la recta de mínimos cuadrados de las últimas n ruedas."""
    x = np.arange(n) - (n - 1) / 2; w = 1 / n + x * x[-1] / (x @ x); out = np.zeros_like(Y)
    for k in range(n): out += w[n - 1 - k] * (atras(Y, k) if k else Y)
    return out


def cuentas(P):
    H, L, C = P["H"], P["L"], P["C"]; ca = atras(C, 1); tr = np.where(np.isfinite(ca), np.maximum(H, ca) - np.minimum(L, ca), H - L)
    de = 2 * pd.DataFrame(C).rolling(20, min_periods=20).std(ddof=0).to_numpy(); ra = rol(tr, 20, "mean"); niv = sum((de <= m * ra).astype(int) for m in (1, 1.5, 2))
    imp = recta(C - ((rol(H, 20, "max") + rol(L, 20, "min")) / 2 + rol(C, 20, "mean")) / 2); cu, mx = np.zeros(C.shape, int), np.zeros(C.shape, int)
    for t in range(1, len(C)): on = niv[t] > 0; cu[t] = np.where(on, cu[t - 1] + 1, 0); mx[t] = np.where(on, np.maximum(mx[t - 1], niv[t]), 0)
    return {"niv": niv, "imp": imp, "cu": cu, "mx": mx, "e8": ema(C, 8), "e21": ema(C, 21), "e34": ema(C, 34), "atr": pd.DataFrame(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()}


def senales(P, k):
    C, e8, e34, at = P["C"], k["e8"], k["e34"], k["atr"]; a1 = lambda X: np.vstack([np.zeros((1, X.shape[1]), int), X[:-1]]); suelta = (k["niv"] == 0) & (a1(k["niv"]) > 0)
    arriba = suelta & (e8 > e34) & (k["imp"] > 0)
    lista = (k["cu"] == 6) & (e8 > e34) & (e8 > atras(e8, 1)) & (e34 > atras(e34, 1)) & (k["imp"] > 0) & (C <= e8 + .1 * at) & (C >= e34 - .1 * at) & (np.abs(C - k["e21"]) <= at)
    return {"suelta": arriba, "suelta_fuerte": arriba & (a1(k["cu"]) >= 6) & (a1(k["mx"]) >= 2), "lista": lista, "suelta_abajo": suelta & (e8 < e34) & (k["imp"] <= 0), "suelta_cualquiera": suelta}


def comprar(S, F, h, sem, R, costo=1.2):
    d, j = PP.unicas(S, F, h)
    if len(d) < 40: return {"casos": len(d), "sin": "pocos"}
    with np.errstate(all="ignore"): g = np.nanmean(F, 1); gs = np.nanmean(np.where(np.isfinite(F), F > 0, np.nan), 1) * 100
    f = F[d, j]; x = f - g[d] - costo; q = B.rango(x, sem[d], R)
    return {"casos": len(d), "papeles": len(set(j)), "semestres": len(set(sem[d])), "rinde": r2(f.mean()), "mediana": r2(np.median(f)), "suben": r2((f > 0).mean() * 100), "suben_grupo": r2(gs[d].mean()), "grupo": r2(g[d].mean()), "neto": r2(x.mean()), "rango99": q, "bruto_rango99": [r2(v + costo) for v in q], "peor5": r2(A.peor(f)), "mejor5": r2(-A.peor(-f)), "pasa": bool(q[0] > 0 if costo else q[1] < 0)}


def con_salida(S, P, k, F, sem, R):
    O, C = P[PP.OPC["entrada"]], P["C"]; d, j = PP.unicas(S, F, 20); T = len(C); x, g, du, lib = [], [], [], {}
    with np.errstate(all="ignore"): idx = np.concatenate([[0], np.nancumsum(np.log1p(np.nanmean(np.clip(C[1:] / C[:-1] - 1, -.6, .6), 1)))])
    dist = (C - k["e21"]) / k["atr"]; mal = (k["e8"] < k["e34"]) | (k["imp"] <= 0)
    for a, b in zip(d, j):
        i = a + 1
        if i + 61 >= T or a < lib.get(b, 0): continue
        q, r, t, media = 1.0, 0.0, i, False
        while q > 0:
            if mal[t, b] or dist[t, b] >= 3 or t - i >= 60: p = q
            elif dist[t, b] >= 2 and not media: p, media = .5, True
            else: p = 0
            if p: r += p * ((O[t + 1, b] / O[i, b] - 1) * 100 - (np.exp(idx[t + 1] - idx[a]) - 1) * 100); q -= p
            t += 1
        x.append(r - 1.2); g.append(sem[a]); du.append(t - i); lib[b] = t
    if len(x) < 40: return {"casos": len(x), "sin": "pocos"}
    x = np.array(x); q = B.rango(x, np.array(g), R); return {"casos": len(x), "neto": r2(x.mean()), "rango99": q, "bruto_rango99": [r2(v + 1.2) for v in q], "le_gana_al_grupo": r2((x > 0).mean() * 100), "dura": r2(np.mean(du)), "pasa": bool(q[0] > 0)}


def tamano(S, F, C, h, sem, R):
    """Tamaño del movimiento en h ruedas, medido en lo que ese papel se mueve normalmente (100 ruedas), contra el grupo del mismo día."""
    vo = pd.DataFrame(np.log(C / atras(C, 1))).rolling(100, min_periods=100).std().to_numpy() * np.sqrt(h) * 100; M = np.where(vo > .1, np.abs(F) / np.where(vo > .1, vo, 1), np.nan); d, j = PP.unicas(S, M, h)
    if len(d) < 40: return {"casos": len(d), "sin": "pocos"}
    g = np.nanmean(M, 1)[d]; x = M[d, j] - g; return {"casos": len(d), "movimiento": r2(M[d, j].mean()), "grupo": r2(g.mean()), "dif": r2(x.mean()), "rango99": B.rango(x, sem[d], R)}


def medir(nom, P, fe, desde):
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); i0 = max(np.searchsorted(fe, desde), 260); v = {}
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True); F = {h: PP.futuro(P, h) for h in (10, 20, 60)}; corta = lambda S: np.where((np.arange(T)[:, None] >= i0) & np.isfinite(atras(C, 60)), S, False)
    with np.errstate(all="ignore"): k = cuentas(P); S = {n: corta(s) for n, s in senales(P, k).items()}
    dice(papeles=N, desde=fe[i0], hasta=fe[-1])
    for n in ("suelta", "suelta_fuerte", "lista"):
        o = comprar(S[n], F[20], 20, sem, R); v[n] = o.get("pasa"); dice(comprar=n, plazo=20, **o)
        for h in (10, 60): dice(comprar=n, plazo=h, informa=True, **comprar(S[n], F[h], h, sem, R))
    o = con_salida(S["suelta"], P, k, F[20], sem, R); v["suelta_con_salida"] = o.get("pasa"); dice(comprar="suelta_con_salida", **o)
    o = comprar(S["suelta_abajo"], F[20], 20, sem, R, 0); v["suelta_abajo"] = o.get("pasa"); dice(vender="suelta_abajo", plazo=20, **o)
    with np.errstate(all="ignore"):
        for h in (10, 20): dice(tamano="suelta_cualquiera", plazo=h, informa=True, **tamano(S["suelta_cualquiera"], F[h], C, h, sem, R))
        t = {"testigo_azar": corta(R.random(C.shape) < .01), "testigo_tramposa": corta((F[20] > 3) & (R.random(C.shape) < .02))}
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
