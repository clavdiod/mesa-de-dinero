"""27/12/2026 (láminas de un tweet que pasó Clau, «10 AI trades»): "nunca subas la alarma al precio de compra" y "tomá la señal que viene después de una pérdida".
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados. Aviso: probar_sistema_alarmas.py (27/12) ya había sugerido que la mitad cuesta; por eso acá se usan OTROS días de
compra (corridos 30 ruedas) y se compara contra lo que la mesa hace hoy. Los papeles y los años son los mismos: no es una confirmación independiente.
Casos: compra cualquiera arriba de su media de 200, una por papel cada 60 ruedas; objetivo +12%; se sigue 60 ruedas (120 informa). Se decide con el cierre y
  se vende al día siguiente. Comisión 1,2%. La alarma del día usa el máximo hasta la rueda anterior.
Después del objetivo, todas igual que la mesa: 20% debajo del máximo, nunca debajo de la compra ni de la alarma ya puesta. Antes del objetivo:
  HOY = tope 8% abajo; desde +5%, la mitad de lo mejor ganado.     QUIETA = tope 8% y no se toca (lo que dice la lámina).
  COMPRA_5 = tope 8%; desde +5%, al precio de compra (lo que la lámina dice que no).     MITAD_8 = como HOY pero desde +8% (informa).
En la mesa subir la alarma es una sugerencia y al devolver ganancia opinan los agentes: eso no se puede rehacer; acá salta sola.
Vara: QUIETA sirve si en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs) le gana a HOY reinvirtiendo, rango 95% (por semestres) sobre cero,
  y el peor 5% no empeora más de 2 puntos.
Después de una pérdida: regla HOY; resultado contra el grupo del caso siguiente del mismo papel, según si el anterior ganó o perdió. "Saltear" sirve si
  después de una pérdida rinde menos que después de una ganancia en los DOS exámenes, rango 95% entero debajo de cero.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2


def medir(nom, P, fe, desde="0", hasta="9"):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; R = np.random.default_rng(20261227); out = {}; T, N = C.shape
    with np.errstate(all="ignore"):
        G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
        S = (C > rol(C, 200, "mean")) & ((np.arange(T)[:, None] + np.arange(N) * 7) % 60 == 30) & np.isfinite(PP.futuro(P, 20))
    a, z = max(201, int(np.searchsorted(fe, desde))), min(int(np.searchsorted(fe, hasta)), T - 122); S[:a] = False; S[z:] = False
    d, j = np.nonzero(S); I = np.exp(G)
    if len(d) < 60: print("@@", nom, "pocos", len(d)); return out
    s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])[d]; b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); jj = j[:, None]
    for HP in (60, 120):
        k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, jj]; fin = C[d + HP, j] / b
        m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
        tope = np.broadcast_to(B * .92, m.shape); mit = B + (m - B) / 2
        antes = {"HOY": np.where(m >= B * 1.05, mit, tope), "QUIETA": tope, "COMPRA_5": np.where(m >= B * 1.05, B, tope), "MITAD_8": np.where(m >= B * 1.08, mit, tope)}
        si = c >= B * 1.12 * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), len(k) - 1)
        o = {"MANTENER": (fin, fin, n < 0)}
        for x, v in antes.items():
            v = np.where(toco, np.maximum(np.maximum(B, v[n, q][:, None]), m * .8), v)
            h = c <= v; hay = h.any(1); e = d + 1 + np.where(hay, h.argmax(1), 0) + 1; p = en[e, j] / b
            o[x] = (np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin), np.where(hay, p * (1 - COSTO / 200), fin), hay)
        y = o["HOY"]; res = {}
        print("@@", nom, json.dumps({"ruedas": HP, "n": len(d), "papeles": len(set(j)), "llegan_al_objetivo": r2(si.any(1).mean() * 100), "desde": fe[d.min()], "hasta": fe[d.max()]}), flush=True)
        for x, (ro, ca, hay) in o.items():
            res[x] = f = {"alarma": x, "reinvierte": r2(ro.mean() * 100 - 100), "quieta": r2(ca.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "peor5_plata_quieta": r2(A.peor(ca) * 100 - 100),
                 "terminan_ganando": r2((ca > 1).mean() * 100), "saltan": r2(hay.mean() * 100), "contra_hoy": [r2((ro - y[0]).mean() * 100), A.rango((ro - y[0]) * 100, s, R)],
                 "contra_hoy_plata_quieta": [r2((ca - y[1]).mean() * 100), A.rango((ca - y[1]) * 100, s, R)], "semestres_que_le_gana_a_hoy": r2(np.mean([(ro - y[0])[s == u].mean() > 0 for u in set(s)]) * 100)}
            print("@@", nom, HP, json.dumps(f), flush=True)
        res["pasa"] = bool(res["QUIETA"]["contra_hoy"][1][0] > 0 and res["QUIETA"]["peor5"] >= res["HOY"]["peor5"] - 2); out[HP] = res
        if HP == 60:
            g = (y[0] - I[d + 60] / I[d]) * 100; ult = {}; pa, ti = [], []
            for i in np.lexsort((d, j)):
                w = ult.get(j[i])
                if w is not None and d[i] - d[w] <= 180: pa.append(i); ti.append(y[1][w] > 1)
                ult[j[i]] = i
            pa, ti = np.array(pa), np.array(ti); L, W = pa[~ti], pa[ti]; u = np.unique(s); bs = []
            for _ in range(4000):
                w = np.bincount(np.searchsorted(u, R.choice(u, len(u))), minlength=len(u))[np.searchsorted(u, s)]
                if w[L].sum() and w[W].sum(): bs.append((g[L] * w[L]).sum() / w[L].sum() - (g[W] * w[W]).sum() / w[W].sum())
            ran = [r2(v) for v in np.percentile(bs, [2.5, 97.5])]; out["saltear"] = ran[1] < 0
            print("@@", nom, "SEÑAL SIGUIENTE", json.dumps({"tras_perdida": [len(L), r2(g[L].mean())], "tras_ganancia": [len(W), r2(g[W].mean())], "diferencia": [r2(g[L].mean() - g[W].mean()), ran]}), flush=True)
    return out


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_2002_2016", P, spy, hasta="2016-07"); x = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy)
    print("@@ VARA", {"QUIETA_60": [x[60]["pasa"], y[60]["pasa"]], "QUIETA_120": [x[120]["pasa"], y[120]["pasa"]], "SALTEAR": [x["saltear"], y["saltear"]]}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
