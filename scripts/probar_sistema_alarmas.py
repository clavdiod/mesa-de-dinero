"""27/12/2026 (pedido de Clau): el cambio de "dejar correr" probado dentro del sistema completo de alarmas, desde la compra.
SOLO PRUEBA, solo fuentes públicas: sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados. Compra cualquiera (una por papel cada 60 ruedas, arriba de su media de 200); se sigue 60 ruedas; objetivo +12% (y +8, +20).
Antes del objetivo: tope 8% abajo y, con +5% de suba, la mitad de lo mejor ganado (regla de hoy, "mitad") o solo el tope ("tope").
Desde que cierra en el objetivo (-1%):  hoy = objetivo -3%, máximo -6%, mitad.  20 = máximo -20%, nunca debajo de la compra.
  HOY: mitad, después hoy.                 SUMA_20: mitad, después 20, pero la alarma ya subida no baja.
  VUELVE_20: mitad, después 20 aunque baje la alarma que había.   TOPE_20: tope, después 20.   TOPE_HOY: tope, después hoy.
  MITAD: la mitad siempre, sin regla especial al llegar al objetivo.   SOLO_TOPE: tope 8% y nada más.
La mitad acá salta sola; en la mesa es una sugerencia y al devolver ganancia opinan los agentes (no se puede rehacer).
Vara: una variante sirve si en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs) le gana a HOY reinvirtiendo, rango 95% (por semestres) sobre cero.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras

HP, COSTO, r2 = 60, 1.2, A.r2


def medir(nom, P, fe, desde="0", hasta="9", metas=(1.12, 1.08, 1.20)):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; R = np.random.default_rng(20261227); out = {}
    with np.errstate(all="ignore"):
        G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    d, j = A.casos(P, "compra", np.searchsorted(fe, desde), np.searchsorted(fe, hasta)); s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])[d]
    b = en[d + 1, j]; k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, j[:, None]]; n = np.arange(len(d)); I = np.exp(G); B = b[:, None]
    # máximo hasta la rueda anterior: la alarma ya estaba puesta cuando toca (el día de la compra no cuenta su máximo)
    m = np.maximum(np.maximum.accumulate(H[t, j[:, None]], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
    tope = np.broadcast_to(B * .92, m.shape); mitad = np.where(m >= B * 1.05, B + (m - B) / 2, tope); fin = C[d + HP, j] / b
    for meta in metas:
        si = c >= B * meta * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), len(k) - 1)
        hoy = np.maximum.reduce([np.broadcast_to(B * meta * .97, m.shape), m * .94, mitad]); v20 = np.maximum(B, m * .8); fijo = mitad[n, q][:, None]
        niv = {"HOY": np.where(toco, hoy, mitad), "SUMA_20": np.where(toco, np.maximum(v20, fijo), mitad), "VUELVE_20": np.where(toco, v20, mitad),
               "TOPE_20": np.where(toco, v20, tope), "TOPE_HOY": np.where(toco, hoy, tope), "MITAD": mitad, "SOLO_TOPE": tope}
        o = {"MANTENER": (fin, fin, n < 0, fin)}
        for x, v in niv.items():
            h = c <= v; hay = h.any(1); e = d + 1 + np.where(hay, h.argmax(1), 0) + 1; p = en[e, j] / b
            o[x] = (np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin), np.where(hay, p * (1 - COSTO / 200), fin), hay, np.where(hay, p, fin))
        llega = si.any(1); y = o["HOY"]; res = {}
        print("@@", nom, json.dumps({"objetivo": r2(meta * 100 - 100), "n": len(d), "papeles": len(set(j)), "llegan_al_objetivo": r2(llega.mean() * 100), "desde": fe[d.min()], "hasta": fe[d.max()]}), flush=True)
        for x, (ro, ca, hay, fb) in o.items():
            res[x] = f = {"alarmas": x, "reinvierte": r2(ro.mean() * 100 - 100), "quieta": r2(ca.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "peor5_quieta": r2(A.peor(ca) * 100 - 100),
                 "terminan_ganando": r2((ca > 1).mean() * 100), "saltan": r2(hay.mean() * 100), "contra_hoy": [r2((ro - y[0]).mean() * 100), A.rango((ro - y[0]) * 100, s, R)],
                 "contra_hoy_quieta": [r2((ca - y[1]).mean() * 100), A.rango((ca - y[1]) * 100, s, R)]}
            print("@@", nom, r2(meta * 100 - 100), json.dumps(f), flush=True)
        out[meta] = res
    return out


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_2002_2016", P, spy, hasta="2016-07"); a = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); b = medir("EXAMEN_SP", P, spy)
    print("@@ VARA", {x: [z[1.12][x]["contra_hoy"][1][0] > 0 for z in (a, b)] for x in a[1.12] if x not in ("HOY", "MANTENER")}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
