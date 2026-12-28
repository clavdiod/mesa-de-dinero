"""28/12/2026 (por un tweet en chino con "10 métodos probados en real"): los seis que se pueden escribir como regla y no estaban probados.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar; no se ajusta. Velas diarias. Compra al día siguiente (EE.UU. apertura, argentinas cierre). Costo 1,2%.
COMPRAR, contra el promedio del grupo en los mismos días, neto de costo:
  christian (20 ruedas): subió 30% o más en hasta 63 ruedas, base de 10 a 40 ruedas de hasta 25% de profundidad con mínimos crecientes, cierra arriba de la base.
    Además, con su salida: alarma en el mínimo del día del quiebre; 1/3 a las 5 ruedas; 1/3 al cerrar debajo de la EMA10; todo debajo de la EMA20.
  williams (5): la vela supera el máximo y el mínimo de la anterior y cierra debajo del mínimo anterior.
  estocasticos (10): cuatro estocásticos (9-3, 14-3, 40-4, 60-10) debajo de 20, mínimo nuevo del precio que el rápido no acompaña, y el rápido gira hacia arriba.
  flight (5): cae 15% o más en 5 ruedas hasta el mínimo de 60, con 3 veces el volumen normal y una vela del doble de lo habitual.
VENDER, papeles que sumaron 25% o más en 63 ruedas, contra ganadoras parecidas del mismo día sin el aviso (sirve si después rinden MENOS):
  macd3 (20): tres techos de precio cada vez más altos con el histograma del MACD cada vez más bajo.
  primera_roja (5): tres o más subas seguidas que suman 20% o más y el primer cierre en baja.
Vara: rango 99% por semestres del lado correcto en los DOS exámenes (CEDEARs desde 12/2016; S&P fuera de CEDEARs desde 2002). Argentinas informa.
Testigos: azar no pasa; tramposa sí. Límite: solo papeles que hoy existen, que favorece a comprar caídos. No se prueba lo intradiario ni con deuda.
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


def christian(P):
    H, L, C = P["H"], P["L"], P["C"]; S = np.zeros(C.shape, bool)
    for b in (10, 15, 20, 30, 40):
        mx, mn = atras(rol(H, b, "max"), 1), atras(rol(L, b, "min"), 1); m2 = atras(rol(L, b // 2, "min"), 1); m1 = atras(rol(L, b - b // 2, "min"), 1 + b // 2); piso = atras(rol(L, 63, "min"), 1 + b)
        S |= (mx / piso - 1 >= .30) & (mn / mx >= .75) & (m2 > m1) & (C > mx)
    return S


def williams(P):
    H, L, C = P["H"], P["L"], P["C"]; return (H > atras(H, 1)) & (L < atras(L, 1)) & (C < atras(L, 1))


def estoc(P, n, s):
    lo, hi = rol(P["L"], n, "min"), rol(P["H"], n, "max"); return rol(np.where(hi > lo, (P["C"] - lo) / np.where(hi > lo, hi - lo, 1) * 100, np.nan), s, "mean")


def estocasticos(P):
    d = [estoc(P, *x) for x in ((9, 3), (14, 3), (40, 4), (60, 10))]; r = d[0]; L = P["L"]; todos = np.all([x < 20 for x in d], 0)
    return (rol(todos.astype(float), 3, "max") > 0) & (rol(L, 3, "min") < atras(rol(L, 22, "min"), 3)) & (rol(r, 3, "min") > atras(rol(r, 22, "min"), 3)) & (r > atras(r, 1)) & (atras(r, 1) <= atras(r, 2))


def flight(P):
    H, L, C, V = (P[k] for k in "HLCV"); ra = H - L
    return (C / atras(C, 5) - 1 <= -.15) & (rol(L, 3, "min") <= rol(L, 60, "min")) & (V >= 3 * atras(rol(V, 20, "mean"), 1)) & (V > 0) & (ra >= 2 * atras(rol(ra, 20, "mean"), 1))


def macd3(P):
    C, H = P["C"], P["H"]; m = ema(C, 12) - ema(C, 26); h = (m - ema(m, 9)) / C; S = np.zeros(C.shape, bool); T, N = C.shape
    for j in range(N):
        prev, act, ya = [], None, False
        for t in range(60, T):
            x = h[t, j]
            if not np.isfinite(x): continue
            if x > 0:
                if act is None: act, ya = [t, x, H[t, j]], False
                act[2] = max(act[2], H[t, j])
                if x >= act[1]: act[1] = x
                elif not ya and len(prev) >= 2 and t - prev[-2][0] <= 120 and prev[-2][1] > prev[-1][1] > act[1] and prev[-2][2] < prev[-1][2] < act[2]: S[t, j] = ya = True
            elif act: prev = (prev + [act])[-2:]; act = None
    return S


def primera_roja(P):
    C = P["C"]; up = C > atras(C, 1); g = atras(C / atras(C, 3) - 1, 1); return (C < atras(C, 1)) & (atras(up.astype(float), 1) == 1) & (atras(up.astype(float), 2) == 1) & (atras(up.astype(float), 3) == 1) & (g >= .20)


def comprar(S, F, h, sem, R):
    d, j = PP.unicas(S, F, h)
    if len(d) < 40: return {"casos": len(d), "sin": "pocos"}
    with np.errstate(all="ignore"): g = np.nanmean(F, 1)
    f = F[d, j]; x = f - g[d] - 1.2; q = B.rango(x, sem[d], R)
    return {"casos": len(d), "papeles": len(set(j)), "semestres": len(set(sem[d])), "rinde": r2(f.mean()), "mediana": r2(np.median(f)), "suben": r2((f > 0).mean() * 100), "grupo": r2(g[d].mean()), "neto": r2(x.mean()), "rango99": q, "bruto_rango99": [r2(v + 1.2) for v in q], "peor5": r2(A.peor(f)), "pasa": bool(q[0] > 0)}


def salida_christian(S, P, F, sem, R):
    O, L, C = P[PP.OPC["entrada"]], P["L"], P["C"]; e10, e20 = ema(C, 10), ema(C, 20); d, j = PP.unicas(S, F, 20); T = len(C); x, g, du = [], [], []
    with np.errstate(all="ignore"): idx = np.concatenate([[0], np.nancumsum(np.log1p(np.nanmean(np.clip(C[1:] / C[:-1] - 1, -.6, .6), 1)))])
    for a, b in zip(d, j):
        i = a + 1
        if i + 121 >= T: continue
        en, st, q, r, k, v5, v10 = O[i, b], L[a, b], 1.0, 0.0, i, False, False
        while True:
            c = C[k, b]; fuera = c < st or c < e20[k, b] or k - i >= 120
            p = q if fuera else 0.0
            if not fuera and not v5 and k - i >= 5: p += 1 / 3; v5 = True
            if not fuera and not v10 and c < e10[k, b]: p += 1 / 3; v10 = True
            p = min(p, q)
            if p > 0: s = O[k + 1, b]; r += p * ((s / en - 1) * 100 - (np.exp(idx[k + 1] - idx[a]) - 1) * 100); q -= p
            k += 1
            if q < 1e-9: break
        x.append(r - 1.2); g.append(sem[a]); du.append(k - i)
    if len(x) < 40: return {"casos": len(x), "sin": "pocos"}
    x = np.array(x); q = B.rango(x, np.array(g), R); return {"casos": len(x), "neto_contra_grupo": r2(x.mean()), "rango99": q, "le_gana_al_grupo": r2((x > 0).mean() * 100), "dura": r2(np.mean(du)), "pasa": bool(q[0] > 0)}


def medir(nom, P, fe, desde):
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); i0 = max(np.searchsorted(fe, desde), 260); v = {}
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True); F = {h: PP.futuro(P, h) for h in (5, 10, 20)}; corta = lambda S: np.where(np.arange(T)[:, None] >= i0, S, False)
    with np.errstate(all="ignore"):
        S = {k: corta(f(P)) for k, f in (("christian", christian), ("williams", williams), ("estocasticos", estocasticos), ("flight", flight), ("macd3", macd3), ("primera_roja", primera_roja))}; r63 = C / atras(C, 63) - 1; gan = corta(r63 >= .25)
    dice(papeles=N, desde=fe[i0], hasta=fe[-1])
    for k, h in (("christian", 20), ("williams", 5), ("estocasticos", 10), ("flight", 5)): o = comprar(S[k], F[h], h, sem, R); v[k] = o.get("pasa"); dice(comprar=k, plazo=h, **o)
    for k in ("williams", "estocasticos", "flight"): dice(comprar=k, plazo=20, informa=True, **comprar(S[k], F[20], 20, sem, R))
    o = salida_christian(S["christian"], P, F[20], sem, R); v["christian_salida"] = o.get("pasa"); dice(comprar="christian_con_su_salida", **o)
    for k, h in (("macd3", 20), ("primera_roja", 5)): o = B.una(S[k] & gan, gan, r63, F[h], B.peor_cierre(P, h), h, sem, R); v[k] = o.get("pasa"); dice(vender=k, plazo=h, **o)
    with np.errstate(all="ignore"): t = {"testigo_azar": corta(R.random(C.shape) < .01), "testigo_tramposa": corta((F[10] > 3) & (R.random(C.shape) < .02))}
    for k, s in t.items(): o = comprar(s, F[10], 10, sem, R); v[k] = o.get("pasa"); dice(prueba=k, **o)
    return v


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); x = medir("CEDEARS", P, spy, "2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    P, _ = PP.panel(lim(A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")), spy); y = medir("SP", P, spy, "2002"); print("@@ VARA", json.dumps({k: [x.get(k), y.get(k)] for k in x}), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe, "0")


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
# 1798453264
