"""30/12/2026. (1) El tramo argentino de medidas_dabul.py, que no había podido correr, sin cambiar nada. (2) DESEMPATE: la v1, congelada, para elegir entre compras que IGUAL se iban a hacer.
Idea: los avisos rinden cerca de 1 punto más que el grupo y la comisión es 1,2. Pero si ya decidiste comprar uno de varios candidatos, elegir con la señal no cuesta nada extra.
Definido ANTES de mirar: cada 5 ruedas se sortean 200 veces 3 candidatos (y 5) entre los papeles del día; se compra el de más chance de suba según la v1. Ventaja = su rendimiento a 60 ruedas menos el
  promedio de los candidatos. SIRVE si es mayor que cero en los cuatro exámenes y en todos juntos con el rango 99% por semestres. También con candidatos IGUAL DE NERVIOSOS, y en argentinas (informa).
OJO: la v1 ya había mostrado ventaja sin comisión en estos exámenes; esto mide de cuánto sirve en el uso real, no es una prueba nueva e independiente.
"""
import csv, gc, io, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=False)
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import medidas_dabul as M, teoria_dabul as TD, teoria_dabul_historia as HI, probar_permutacion as PP, probar_alarmas as A
from teoria_dabul import dice, r2


def desempate(nom, D, mod, desde, hasta, R, s1):
    fe = D["fe"]; ok = D["ok"] & ((fe >= desde) & (fe < hasta))[:, None]; p = HI.puesto(D, mod, "suba", ok); g = M.grupos(s1, ok, 5 if ok.sum(1).max() > 60 else 2); out = {}
    for n in (3, 5):
        for q in ("cualquiera", "igual de nerviosos"):
            v, s = [], []
            for t in range(0, len(fe), 5):
                x = []
                for w in ([np.flatnonzero(ok[t])] if q == "cualquiera" else [np.flatnonzero(ok[t] & (g[t] == k)) for k in range(1, 6)]):
                    if len(w) >= max(10, 2 * n): c = w[np.argsort(R.random((200, len(w))), axis=1)[:, :n]]; f = D["F60"][t, c]; x.append((f[np.arange(200), p[t, c].argmax(1)] - f.mean(1)).mean())
                if x: v.append(np.mean(x)); s.append(D["sem"][t])
            v, s = np.array(v), np.array(s); out[n, q] = (v, s); dice(nom, {"candidatos": n, "entre": q, "fechas": len(v), "ventaja": r2(v.mean()), "rango99": TD.rango99(v, s, R), "fechas_a_favor_pct": r2((v > 0).mean() * 100)})
    return out


def main():
    M.SOLO_ARG = True; guard = {}
    import teoria_dabul_arg as TA
    viejo = PP.panel
    def panel(S, f):
        P, t = viejo(S, f); guard["ult"] = (S, f); return P, t
    PP.panel = panel; M.main(); S, fa = guard["ult"]; PP.panel = viejo
    from mesa.datos import gratis
    R = np.random.default_rng(20261237); PP.OPC.update(entrada="O", monto=0.0); ced = PP.universo("cedears"); todo = A.bajar(ced, "max"); corta = lambda s, a: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= a]) > 400}
    sx = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sx]; spy = np.array([x["c"] for x in sx], float); gs = [x for x in gratis.yahoo_ohlcv("^GSPC", "max") if x["fecha"] >= "1968"]; cl = [x["fecha"] for x in gs]; idx = np.array([x["c"] for x in gs], float)
    P, tk = PP.panel(corta(todo, "2002"), cal); N = len(tk); esc = np.zeros(N, bool); esc[np.random.default_rng(20261230).permutation(N)[: N // 2]] = True; mod, _, n = HI.entrenar(P, tk, cal, spy, esc); dice("v1", {"casos": n}); des = lambda P: TD.unidad(P["C"]); T = {}
    D = HI.armar(P, cal, spy); D["ok"] &= ~esc[None]; T[1] = desempate("EX1_CEDEARS_2019", D, mod, "2019-04", "9", R, des(P)); del D, P; gc.collect()
    P = PP.panel(corta(todo, "1968"), cl)[0]; D = HI.armar(P, cl, idx); T[3] = desempate("EX3_CEDEARS_VIEJOS", D, mod, "0", "2002-10", R, des(P)); del D, P, todo; gc.collect()
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; ot = A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")
    P = PP.panel(corta(ot, "1968"), cl)[0]; D = HI.armar(P, cl, idx); T[4] = desempate("EX4_SP_VIEJOS", D, mod, "0", "2002-10", R, des(P)); T[2] = desempate("EX2_SP_2019", D, mod, "2019-04", "9", R, des(P)); del D, P; gc.collect()
    for k in T[1]:
        v, s = (np.concatenate([T[e][k][i] for e in (1, 2, 3, 4)]) for i in (0, 1)); l = TD.rango99(v, s, R); m = [r2(T[e][k][0].mean()) for e in (1, 2, 3, 4)]; dice("VARA_DESEMPATE", {"candidatos": k[0], "entre": k[1], "por_examen": m, "juntos": [r2(v.mean()), l], "SIRVE": bool(min(m) > 0 and l[0] > 0)})
    P = PP.panel(S, fa)[0]; PP.OPC.update(entrada="C", monto=2e4); import pandas as pd; D = HI.armar(P, fa, pd.Series(spy, cal).reindex(sorted(set(cal) | set(fa))).ffill().bfill().reindex(fa).to_numpy()); desempate("ARGENTINAS", D, mod, "0", "9", R, des(P))


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
