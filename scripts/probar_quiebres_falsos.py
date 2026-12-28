"""27/12/2026 (pedido de Clau, por un tweet con 20 gráficos de quiebres verdaderos y falsos): dos pruebas con la historia.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Nivel = máximo (o mínimo) de las 20 ruedas previas, sin contar la de hoy.
1) PISO: el Técnico vota en contra con fuerza 0,7 cuando el precio perfora el mínimo de 20 ruedas. Acá: cierre debajo de ese mínimo,
   contra los papeles que ese MISMO día no lo perforaron. Plazo principal 10 ruedas (con el que la mesa mide sus votos); 5, 20 y 40 informan.
   El voto sirve si después rinde MENOS. Informan también, a 10 ruedas: solo la primera perforación en 20 ruedas; con el papel arriba de su media de 200;
   y contra papeles que ese día también bajaron pero sin perforar.
2) SALIDA: compra al día siguiente de un cierre arriba del máximo de 20 con volumen de 1,5 veces o más el promedio de 20.
   NUEVA (la del tweet) = vende al día siguiente del primer cierre debajo del nivel roto, o al cierre de la rueda 10.
   MESA = tope 1 ATR(14) debajo del nivel (en el día; si abre más abajo, a la apertura), objetivo 2,5 veces lo arriesgado, o rueda 10. Si toca los dos, tope.
   MANTENER = rueda 10. Mismas compras para las tres; un papel no se repite antes de 20 ruedas. Comisión 1,2%.
   La salida sirve si NUEVA le gana a MESA y además su neto es positivo y le gana al grupo en las mismas ruedas.
   Informan: sin filtro de volumen, y con volumen de 1,3 (el de la mesa).
Compra: EE.UU. en la apertura siguiente; ARG al cierre siguiente (dólares CCL, US$ 100.000 por día o más).
Vara: rango 99,2% sorteando semestres enteros, del lado correcto de cero en los DOS exámenes (CEDEARs desde 12/2016; S&P 500 fuera de CEDEARs desde 2002).
Testigos: azar no pasa; tramposa (mira el futuro) sí. Límites: solo papeles que hoy existen (favorece comprar caídas); CEDEARs en dólares en Nueva York.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
import probar_weinstein_pocket as W
from probar_permutacion import atras, rol, unicas

COSTO, r2, INI, H10 = 1.2, A.r2, 210, 10


def niveles(P):
    return atras(rol(P["H"], 20, "max"), 1), atras(rol(P["L"], 20, "min"), 1)


def piso(nom, P, a, z, sem, R, dice):
    C = P["C"]; _, mn = niveles(P); F = {h: PP.futuro(P, h) for h in (5, 10, 20, 40)}
    with np.errstate(all="ignore"):
        S = C < mn; hay = np.isfinite(mn); baja = C < atras(C, 1); arr = C > rol(C, 200, "mean")
        nueva = S & ~(atras(rol(S.astype(float), 20, "max"), 1) > 0); azar = hay & (R.random(C.shape) < .02); tr = hay & (F[10] < -3) & (R.random(C.shape) < .02)
    v = {}
    for h in (10, 5, 20, 40):
        o = W.una(S, hay & ~S, "baja", F[h], h, a, z, sem, R); dice(prueba="PISO", plazo=h, principal=h == 10, **o)
        if h == 10: v["PISO"] = o.get("pasa")
    for k, s, ref in (("PISO primera perforación", nueva, hay & ~S), ("PISO arriba de la media de 200", S & arr, hay & ~S & arr), ("PISO contra los que también bajaron ese día", S, hay & ~S & baja)):
        dice(informa=k, plazo=10, **W.una(s, ref, "baja", F[10], 10, a, z, sem, R))
    for k, s in (("testigo_azar", azar), ("testigo_tramposa", tr)):
        o = W.una(s, hay, "baja", F[10], 10, a, z, sem, R); v["PISO " + k] = o.get("pasa"); dice(prueba="PISO " + k, plazo=10, **o)
    return v


def salidas(P, d, j, I):
    """% bruto y grupo en las mismas ruedas, por salida. Cada una decide solo con lo sabido hasta ese momento."""
    O, H, L, C = (P[k] for k in "OHLC"); abre = PP.OPC["entrada"] == "O"; X = O if abre else C; mx, _ = niveles(P); pc = atras(C, 1)
    atr = rol(np.fmax(H, pc) - np.fmin(L, pc), 14, "mean"); n = np.arange(len(d)); e = d + 1; pe, niv = X[e, j], mx[d, j]; fin = d + H10
    g0 = I[e - 1] if abre else I[e]; g = lambda s, ap: (np.exp(np.where(ap, I[s - 1], I[s]) - g0) - 1) * 100
    out = {"MANTENER": (C[fin, j] / pe, fin, np.zeros(len(d), bool), np.zeros(len(d), bool))}
    # NUEVA: cierres de la rueda e a la fin-1; se vende en la siguiente
    t = e[:, None] + np.arange(0, H10 - 1); m = C[t, j[:, None]] < niv[:, None]; hay = m.any(1); s = np.where(hay, e + m.argmax(1) + 1, fin)
    out["NUEVA"] = (np.where(hay, X[s, j], C[fin, j]) / pe, s, hay & abre, hay)
    # MESA: se mira desde la rueda de compra (EE.UU.) o la siguiente (ARG, que compra al cierre)
    st = niv - atr[d, j]; ob = pe + 2.5 * (pe - st); ini = 0 if abre else 1; t = e[:, None] + np.arange(ini, H10); jj = j[:, None]
    ts, to = L[t, jj] <= st[:, None], H[t, jj] >= ob[:, None]; m = ts | to; hay = m.any(1); q = m.argmax(1); s = np.where(hay, e + ini + q, fin); tope = ts[n, q]
    px = np.where(tope, np.fmin(st, O[s, j]), np.fmax(ob, O[s, j])); valido = st < pe
    out["MESA"] = (np.where(hay, px, C[fin, j]) / pe, s, hay, hay & tope)
    return {k: ((p - 1) * 100, g(s, ap), s - e, x) for k, (p, s, ap, x) in out.items()}, valido


def salida(nom, P, a, z, sem, R, dice):
    C, V = P["C"], P["V"]; mx, _ = niveles(P); F = PP.futuro(P, H10); v = {}
    with np.errstate(all="ignore"):
        I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum(); q = C > mx; vr = V / atras(rol(V, 20, "mean"), 1)
        casos = {"volumen 1,5": q & (vr >= 1.5), "sin filtro de volumen": q, "volumen 1,3": q & (vr >= 1.3), "tramposa": q & (F > 5)}
    for k, S in casos.items():
        S = S.copy(); S[:max(a, INI)] = False; S[min(z, len(C) - H10 - 1):] = False; d, j = unicas(S, F); x, ok = salidas(P, d, j, I) if len(d) else ({}, np.zeros(0, bool))
        ok = ok & np.isfinite(sum(y[0] for y in x.values())) if len(d) else ok; d, j = d[ok], j[ok]
        if len(d) < 40: dice(prueba="SALIDA " + k, n=len(d), sin="pocos"); continue
        x = {s: tuple(np.asarray(w)[ok] for w in y) for s, y in x.items()}; u = sem[d]; rg = lambda y: W.rango(y, u, R); f = {}
        for s, (b, gr, ru, sal) in x.items():
            neto = b - COSTO; f[s] = {"neto": r2(neto.mean()), "rango_neto": rg(neto), "mediana": r2(np.median(neto)), "ganan_pct": r2((neto > 0).mean() * 100), "peor5": r2(A.peor(neto)),
                "bruto_contra_grupo": [r2((b - gr).mean()), rg(b - gr)], "neto_contra_grupo": [r2((neto - gr).mean()), rg(neto - gr)], "salta_pct": r2(sal.mean() * 100), "ruedas": r2(ru.mean())}
        for o in ("MESA", "MANTENER"):
            y = x["NUEVA"][0] - x[o][0]; w = y - x["NUEVA"][1] + x[o][1]; f["NUEVA contra " + o] = {"plata_quieta": [r2(y.mean()), rg(y)], "descontando_el_grupo": [r2(w.mean()), rg(w)]}
        pasa = [f["NUEVA contra MESA"]["plata_quieta"][1][0] > 0, f["NUEVA"]["neto"] > 0 and f["NUEVA"]["neto_contra_grupo"][1][0] > 0]
        dice(prueba="SALIDA " + k, principal=k == "volumen 1,5", n=len(d), papeles=len(set(j)), semestres=len(set(u)), gana_a_mesa=bool(pasa[0]), paga_y_gana_al_grupo=bool(pasa[1]), pasa=all(map(bool, pasa)), **f)
        if k in ("volumen 1,5", "tramposa"): v["SALIDA " + k + " gana a mesa"], v["SALIDA " + k + " paga y gana al grupo"] = map(bool, pasa)
    return v


def medir(nom, P, fe, desde="0", hasta="9"):
    R = np.random.default_rng(20261227); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta)
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True); dice(papeles=P["C"].shape[1], desde=fe[a], hasta=fe[min(z, len(fe)) - 1])
    return {**piso(nom, P, a, z, sem, R, dice), **salida(nom, P, a, z, sem, R, dice)}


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
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy); print("@@ VARA", json.dumps({k: [x.get(k), y.get(k)] for k in x}, ensure_ascii=False), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
