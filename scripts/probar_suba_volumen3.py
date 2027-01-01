"""31/12/2026 (video de @ThiccTeddy que pasó Clau): filtro de Finviz "volumen relativo mayor a 3 y +5% en el día" (o -5% para el otro lado).
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, listas de Wikipedia): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Fijado ANTES de mirar resultados; no se ajusta. El video no dice cuándo se compra ni cuándo se vende: eso se completa acá.
  SUBE = cierra 5% o más arriba del cierre anterior, con 3 veces o más el volumen promedio de las 63 ruedas previas (Finviz usa 3 meses).
  BAJA = cierra 5% o más abajo, con el mismo volumen.
  Diferencias con el video: él mira a mitad de la rueda y acá se decide con el cierre; "que tenga opciones" no se puede reconstruir hacia atrás y no se pide.
Se compra en la apertura siguiente (argentinas, al cierre siguiente). Un caso por papel cada 20 ruedas. Comisión 1,2%.
Plazos: 5, 10, 20 y 60 ruedas. El PRINCIPAL es 20; los otros informan y, si uno solo pasa, hay que confirmarlo en el S&P 400 antes de creerle.
VARA COMPRA, en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002): a 20 ruedas, después de la comisión, le gana al promedio de
  todos los papeles en los mismos días, con el rango 95% (por semestres) sobre cero, y también en el 30% final.
VARA AVISO DE VENTA, en los DOS: después de BAJA el papel rinde menos que el grupo a 20 ruedas, sin comisión, con el rango 95% debajo de cero, y también en el 30% final.
Informan: sin pedir volumen; suba de 10%; SUBE que cierra en la mitad de arriba del día; SUBE que el Cazador ya ve (gap de 4% con volumen) y la que no ve;
  BAJA en papeles que venían ganando 12% o más en 63 ruedas; SUBE con las alarmas de hoy de la mesa a 60 ruedas; S&P 400 y argentinas.
Testigo: "tramposa" (mira el futuro) tiene que pasar.   Límite: solo papeles que hoy existen (favorece a comprar).
"""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from probar_retroceso_sano import alarmas, lista

COSTO, r2, PLAZOS = 1.2, A.r2, (5, 10, 20, 60)
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def senales(P):
    H, L, C, V = (P[k] for k in "HLCV")
    with np.errstate(all="ignore"):
        v63 = atras(rol(V, 63, "mean"), 1); dia = C / atras(C, 1) - 1; vol = (V >= 3 * v63) & (v63 > 0); sube, baja = (dia >= .05) & vol, (dia <= -.05) & vol
        gap = PP.s_gap(P); arriba = (C - L) / np.maximum(H - L, 1e-9) >= .5; venia = atras(C, 1) / atras(C, 64) - 1 >= .12
    S = {"SUBE": sube, "BAJA": baja, "suba 5% sin pedir volumen": dia >= .05, "baja 5% sin pedir volumen": dia <= -.05, "suba 10% con volumen": (dia >= .10) & vol, "SUBE y cierra arriba": sube & arriba,
         "SUBE que ya ve el Cazador": sube & gap, "SUBE que no ve el Cazador": sube & ~gap, "BAJA en papel que venía ganando": baja & venia}
    for x in S.values(): x[:260] = False
    return S


def medir(nom, P, fe, desde="0", hasta="9"):
    S = senales(P); C = P["C"]; R = np.random.default_rng(20261231); a, z = max(260, int(np.searchsorted(fe, desde))), min(len(fe) - 2, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7)
    sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}; F = {h: PP.futuro(P, h) for h in PLAZOS}
    with np.errstate(all="ignore"):
        G = {h: F[h] - np.nanmean(F[h], axis=1)[:, None] for h in F}; I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    S["tramposa"] = S["suba 5% sin pedir volumen"] & (np.nan_to_num(G[20]) > 0)
    dice(nom, {"papeles": C.shape[1], "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z], "normal": {h: r2(np.nanmean(F[h][a:z])) for h in PLAZOS}})
    for k, s in S.items():
        s = s.copy(); s[:a] = False; s[z:] = False; f = {"regla": k}
        for h in PLAZOS:
            d, j = PP.unicas(s, F[h], 20)
            if len(d) < 30: f[f"a{h}"] = {"pocos": len(d)}; continue
            y, u = F[h][d, j], G[h][d, j]; fi = d >= corte
            f[f"a{h}"] = {"n": len(d), "neto": r2(y.mean() - COSTO), "mediana": r2(np.median(y) - COSTO), "suben": r2((y > 0).mean() * 100), "contra_grupo_sin_comision": [r2(u.mean()), A.rango(u, sem[d], R)],
                          "contra_grupo_neto": [r2(u.mean() - COSTO), A.rango(u - COSTO, sem[d], R)], "final_sin_comision": [int(fi.sum()), r2(u[fi].mean()) if fi.any() else None], "sin_5pct_mejores_neto": r2(np.sort(u)[: -max(1, len(u) // 20)].mean() - COSTO)}
            if h == 60 and k.startswith("SUBE"):
                x, e = alarmas(P, d, j); g = x - (np.exp(I[np.minimum(e, len(I) - 1)] - I[d]) - 1) * 100
                f["con_alarmas_de_hoy"] = {"neto": r2(x.mean()), "ganan": r2((x > 0).mean() * 100), "ganadora_y_perdedora": [r2(x[x > 0].mean()), r2(x[x <= 0].mean())], "contra_grupo": [r2(g.mean()), A.rango(g, sem[d], R)]}
        def pasa(h):
            q = f[f"a{h}"]; return bool("n" in q and q["contra_grupo_neto"][1][0] > 0 and (q["final_sin_comision"][1] or 0) > COSTO)
        def vende(h):
            q = f[f"a{h}"]; return bool("n" in q and q["contra_grupo_sin_comision"][1][1] < 0 and (q["final_sin_comision"][1] or 0) < 0)
        f["pasa_compra"] = [h for h in PLAZOS if pasa(h)]; f["pasa_venta"] = [h for h in PLAZOS if vende(h)]; res[k] = f; dice(nom, f)
    return res, S


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2002"]) > 320}, spy)
    P, tk = pan(ced); medir("CEDEARS_2002_2016", P, spy, hasta="2016-11"); c, S = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    dice("HOY CEDEARS (ultimas 5 ruedas)", {r: sorted([tk[j], spy[t]] for t, j in zip(*np.nonzero(S[r])) if t >= len(spy) - 5) for r in ("SUBE", "BAJA")})
    s = medir("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"})[0], spy)[0]; m = medir("SP400", pan(set(g4) - set(g5) - set(ced))[0], spy)[0]
    for v in ("pasa_compra", "pasa_venta"): print("@@ VARA", v, "plazos que pasan [CEDEARs, S&P 500, S&P 400 informa]", {k: [x[k][v] for x in (c, s, m)] for k in c}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
