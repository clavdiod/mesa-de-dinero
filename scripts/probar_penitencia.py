"""27/12/2026 (pedido de Clau): la "penitencia" de la mesa (nucleo/protecciones.py): un papel cuyas 2 últimas ideas perdieron queda afuera 7 días.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados. Las propuestas reales son muy pocas y las decide el Comité: acá se arma una cadena de compras por papel.
Cadena: se compra; al cerrar se espera entre 1 y 5 ruedas (fijo de antemano, no según el precio) y se vuelve a comprar el primer día en que el papel se puede operar y
  está arriba de su media de 200 ("suba", principal) o en cualquier situación ("cualquiera", informa). Alarmas de la mesa: tope 8%; desde +5% la mitad de lo
  mejor ganado; al llegar a +12%, 20% debajo del máximo, nunca debajo de la compra ni de la alarma puesta. Plazo 20 ruedas (principal) y 60 (informa).
  Se decide al cierre y se opera al día siguiente (EE.UU. apertura; argentinas, en dólares CCL y con US$ 100.000 por día o más, al cierre). Comisión 1,2%.
Se miran las compras señaladas hasta 7 días corridos después de cerrar la anterior: PENITENCIA (las 2 últimas perdieron) contra RESTO (no las 2).
Medida: neto menos lo que rindió el grupo en las mismas ruedas. Diferencia PENITENCIA - RESTO; rango 95% por semestres.
Vara: la penitencia sirve si la diferencia es < 0 con el rango entero debajo de cero, en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs).
  Argentinas se juzga aparte con la misma vara y al menos 200 casos en penitencia; comparte datos con la pista de probar_no_mover_alarma.py.
Informa: 1 sola pérdida, 3 seguidas, y el testigo "tramposa" (penitencia a los que van a perder), que tiene que dar muy negativo.
"""
import csv, io, json, os, sys, time
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2


def operar(P, t, j, HP):
    """Señal en t -> (rueda de entrada, precio, rueda de salida, precio)."""
    X = P[PP.OPC["entrada"]]; e = t + 1; b = X[e, j]; k = np.arange(e, e + HP - 1); c = P["C"][k, j]
    m = np.maximum(np.maximum.accumulate(P["H"][k, j]), b); m = np.concatenate([[b], m[:1] * 0 + b, m[1:-1]]) if len(m) > 1 else m
    v = np.where(m >= b * 1.05, b + (m - b) / 2, b * .92); si = c >= b * 1.12 * .99
    if si.any():
        q = int(si.argmax()); v[q + 1:] = np.maximum(max(b, v[q]), m[q + 1:] * .8)
    h = c <= v
    if h.any(): s = int(k[h.argmax()]) + 1; return e, b, s, X[s, j]
    return e, b, t + HP, P["C"][t + HP, j]


def cadena(P, ok, HP, a, z):
    f = []
    for j in range(ok.shape[1]):
        dias = np.flatnonzero(ok[:, j]); t0, n, hist, cierre = a + j % 20, 0, [], None
        while True:
            i = np.searchsorted(dias, t0)
            if i >= len(dias) or dias[i] >= z: break
            t = int(dias[i]); e, b, s, p = operar(P, t, j, HP); x = (p / b - 1) * 100 - COSTO
            f.append((t, j, e, s, x, cierre if cierre is not None else -1, len(hist), sum(1 for y in hist[-1:] if y < 0), sum(1 for y in hist[-2:] if y < 0), sum(1 for y in hist[-3:] if y < 0)))
            hist.append(x); cierre = s; n += 1; t0 = s + (j * 3 + n * 2) % 5
    return np.array(f, float)


def dif(g, m, sem, R, n=4000):
    u, iv = np.unique(sem, return_inverse=True); K = len(u); w = R.integers(0, K, (n, K))
    S = [np.bincount(iv[q], g[q], K) for q in (m, ~m)]; N = [np.bincount(iv[q], minlength=K) for q in (m, ~m)]
    with np.errstate(all="ignore"): d = S[0][w].sum(1) / N[0][w].sum(1) - S[1][w].sum(1) / N[1][w].sum(1)
    return [r2(g[m].mean() - g[~m].mean()), [r2(v) for v in np.nanpercentile(d, [2.5, 97.5])]]


def medir(nom, P, fe, desde="0", hasta="9"):
    C = P["C"]; T = len(C); R = np.random.default_rng(20261227); out = {}
    with np.errstate(all="ignore"):
        I = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()); op = np.isfinite(PP.futuro(P, 5)); sube = C > rol(C, 200, "mean")
    dia = np.array([date.fromisoformat(f).toordinal() for f in fe]); ss = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); a = max(201, int(np.searchsorted(fe, desde)))
    for modo, ok in (("suba", op & sube), ("cualquiera", op)):
        for HP in (20, 60):
            F = cadena(P, ok, HP, a, min(int(np.searchsorted(fe, hasta)), T - HP - 2))
            if len(F) < 200: print("@@", nom, modo, HP, "pocas", len(F)); continue
            t, e, s, ci = (F[:, i].astype(int) for i in (0, 2, 3, 5)); ini = e - 1 if PP.OPC["entrada"] == "O" else e
            # la salida es a la apertura en EE.UU.: el grupo se mide hasta el cierre anterior salvo que haya salido por plazo
            fin = np.where((PP.OPC["entrada"] == "O") & (s < t + HP), s - 1, s); g = F[:, 4] - (I[fin] / I[ini] - 1) * 100
            cerca = (ci >= 0) & (dia[t] - dia[np.maximum(ci, 0)] <= 7); base = {"n": len(F), "neto": r2(F[:, 4].mean()), "contra_grupo": r2(g.mean()), "ganan": r2((F[:, 4] > 0).mean() * 100), "ruedas": r2((s - e).mean())}
            print("@@", nom, modo, HP, json.dumps(base), flush=True)
            for k, (m, q) in {"PENITENCIA": (F[:, 8] == 2, F[:, 6] >= 2), "una_perdida": (F[:, 7] == 1, F[:, 6] >= 1), "tres_perdidas": (F[:, 9] == 3, F[:, 6] >= 3), "tramposa": (F[:, 4] < 0, F[:, 6] >= 2)}.items():
                q = q & cerca; mm, gg, ne = m[q], g[q], F[q, 4]
                if mm.sum() < 30: print("@@", nom, modo, HP, k, "pocas", int(mm.sum())); continue
                f = {"regla": k, "adentro": [int(mm.sum()), r2(gg[mm].mean()), r2(ne[mm].mean()), r2((ne[mm] > 0).mean() * 100)], "resto": [int((~mm).sum()), r2(gg[~mm].mean()), r2(ne[~mm].mean()), r2((ne[~mm] > 0).mean() * 100)],
                     "diferencia_contra_grupo": dif(gg, mm, ss[t[q]], R), "diferencia_neta": dif(ne, mm, ss[t[q]], R)}
                f["pasa"] = f["diferencia_contra_grupo"][1][1] < 0; out[modo, HP, k] = f; print("@@", nom, modo, HP, json.dumps(f), flush=True)
    return out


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
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy)
    print("@@ VARA", {" ".join(map(str, k)): [x[k]["pasa"], y[k]["pasa"]] for k in x if k in y}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
