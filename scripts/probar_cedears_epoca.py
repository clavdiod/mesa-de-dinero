"""28/12/2026: la trampa que quedaba en CEDEARs. La lista de hoy incluye papeles que se sumaron después de haber subido. Acá cada papel entra al examen
recién 20 ruedas después de su primera rueda como CEDEAR en Buenos Aires (data912). SOLO PRUEBA, fuentes públicas. NO mezclar en main.
Definido ANTES de mirar: mismo modelo, 60 ruedas, 10% mejor, neto de costo, examen desde 12/2016. Aprende con lo mismo que antes.
  A "de_la_epoca": solo CEDEARs que ya cotizaban ese día (principal). B "todavia_no": los que hoy son CEDEAR pero ese día no lo eran (muestra el tamaño de la trampa).
Vara: A con rango 99% por semestres arriba de cero, y también contra papeles igual de movidos. Informa: 5 elegidos y sin los caídos.
Límite: los CEDEARs que se dieron de baja no están.
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import confirmar_aprendizaje as K
import probar_alarmas as A
import probar_aprendizaje as M
import probar_aprendizaje_arg as Q
import probar_permutacion as PP


def main():
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    with ThreadPoolExecutor(6) as ex: ini = {t: (v[0]["fecha"] if v else None) for t, v in zip(ced, ex.map(lambda t: gratis.data912_historial("cedears", t), ced))}
    P, tks = PP.panel({t: w for t, v in A.bajar(ced, "max").items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}, spy); T, N = P["C"].shape
    an = [ini.get(t) for t in tks]; print("@@ primera rueda como CEDEAR", json.dumps({y: sum(1 for a in an if a and a[:4] == y) for y in sorted({a[:4] for a in an if a})}), "sin dato", an.count(None), flush=True)
    desde = np.array([np.searchsorted(spy, a) + 20 if a else T for a in an]); era = np.arange(T)[:, None] >= desde[None]
    X, f = Q.armar(P); dias = np.arange(260, T, 5); i0 = np.searchsorted(spy, "2016-12-27"); inis = [i0] + [i for i in range(i0 + 1, T) if spy[i][:4] != spy[i - 1][:4]] + [T]; ex = dias[dias >= i0]; R = np.random.default_rng(20261228)
    sem = np.array([int(x[:4]) * 2 + (int(x[5:7]) > 6) for x in spy]); F = PP.futuro(P, 60); S = M.entrenar_y_puntuar(X, M.puesto(F), dias, 60, M.arboles, inis); vol = f["vol60"]; arriba = f["max250"] > np.log(.7); v = {}
    print("@@ papeles por día", {y: int(np.mean([(era[t] & np.isfinite(S[t])).sum() for t in ex if spy[t][:4] == y])) for y in sorted({spy[t][:4] for t in ex})}, flush=True)
    for g, m in (("de_la_epoca", era), ("todavia_no", ~era)):
        for modo, s in (("principal", S), ("misma_vol", S), ("sin_caidos", np.where(arriba, S, np.nan)), ("cinco", S)):
            o = K.control(np.where(m, s, np.nan), F, vol, ex, sem, R, modo); v[g, modo] = o["pasa"]; print("@@", g, json.dumps({"control": modo, **o}), flush=True)
    print("@@ VARA", "PASA" if v["de_la_epoca", "principal"] and v["de_la_epoca", "misma_vol"] else "NO PASA")


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
# 1798452677
