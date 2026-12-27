"""27/12/2026 (tweet que pasó Clau, «12 repos», punto 11: riesgo de cartera): ¿conviene no comprar papeles que se mueven igual que los que ya tenés?
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados. Cada 20 ruedas se arman 60 carteras de 8 papeles en partes iguales y se tienen 60 ruedas (se compra al cierre siguiente).
  AZAR = papeles sorteados.   EVITA = sorteados, pero se saltea el que tenga correlación diaria de 120 ruedas arriba de 0,6 con alguno ya elegido
  (si ninguno de 60 sorteados cumple, va el menos parecido).   IGUAL_MOVIDOS = por cada papel de EVITA, otro sorteado entre los 10 más parecidos en volatilidad:
  sirve para separar "se mueven distinto" de "se mueven poco".   PARECIDOS = lo contrario, solo entra si supera 0,6 con alguno (informa).
Medidas: ganancia a 60 ruedas y peor caída desde el máximo de la cartera en ese tiempo. Diferencias EVITA - IGUAL_MOVIDOS; rango 95% por semestres.
Vara: sirve como aviso si en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002) la peor caída mejora 1 punto o más con el rango sobre
  cero, y la ganancia no baja más de 0,5 puntos. Umbrales 0,5 y 0,7 informan. Las comisiones son iguales en todas y no se cuentan.
Límites: solo papeles que hoy existen; todo en dólares.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras

HP, V, K, r2 = 60, 120, 8, A.r2


def medir(nom, P, fe, desde="0", hasta="9", us=(.6, .5, .7), por=60):
    C = P["C"]; T = len(C); R = np.random.default_rng(20261227); op = np.isfinite(PP.futuro(P, 20)); out = {}
    with np.errstate(all="ignore"): D = C / atras(C, 1) - 1
    a, z = max(V + 2, int(np.searchsorted(fe, desde))), min(int(np.searchsorted(fe, hasta)), T - HP - 2); ds = np.arange(a, z, 20); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    for u in us:
        F = {k: [] for k in ("AZAR", "EVITA", "IGUAL_MOVIDOS", "PARECIDOS")}; cm = {k: [] for k in F}; ss = []; mediana = []
        for t in ds:
            W = D[t - V + 1: t + 1]; ok = np.flatnonzero(op[t] & np.isfinite(W).all(0) & (np.abs(W).max(0) < .6) & (W.std(0) > 0))
            if len(ok) < 25: continue
            M = np.corrcoef(W[:, ok].T); sd = W[:, ok].std(0); n = len(ok); veci = np.argsort(np.abs(sd[:, None] - sd[None]), 1)[:, 1:11]; mediana.append(np.median(M[np.triu_indices(n, 1)]))
            path = C[t + 1: t + 2 + HP, ok] / C[t + 1, ok]
            for _ in range(por):
                o = R.permutation(n); c = {"AZAR": list(o[:K])}
                for k, signo in (("EVITA", 1), ("PARECIDOS", -1)):
                    e = [o[0]]
                    while len(e) < K:
                        q = np.array([x for x in o[:60] if x not in e] or [x for x in o if x not in e]); m = M[np.ix_(q, e)].max(1); b = q[m <= u] if signo > 0 else q[m > u]
                        e.append(b[0] if len(b) else q[(m * signo).argmin()])
                    c[k] = e
                g = []
                for x in c["EVITA"]:
                    b = [y for y in veci[x] if y not in g]; g.append(R.choice(b))
                c["IGUAL_MOVIDOS"] = g
                for k, e in c.items():
                    p = path[:, e].mean(1); F[k].append((p[-1] * 100 - 100, (p / np.maximum.accumulate(p) - 1).min() * 100, sd[e].mean() * 100)); cm[k].append(M[np.ix_(e, e)][np.triu_indices(K, 1)].mean())
                ss.append(sem[t])
        if not ss: print("@@", nom, "pocos papeles"); return out
        X = {k: np.array(v) for k, v in F.items()}; ss = np.array(ss)
        print("@@", nom, json.dumps({"umbral": u, "fechas": len(mediana), "desde": fe[a], "hasta": fe[z], "carteras": len(ss), "correlacion_tipica": r2(np.median(mediana))}), flush=True)
        for k, x in X.items():
            f = {"cartera": k, "ganancia": r2(x[:, 0].mean()), "peor_caida_media": r2(x[:, 1].mean()), "peor_caida_en_el_5pct_peor": r2(np.sort(x[:, 1])[: len(x) // 20].mean()), "volatilidad": r2(x[:, 2].mean()), "correlacion_adentro": r2(np.mean(cm[k]))}
            for c in ("IGUAL_MOVIDOS", "AZAR"):
                if k != c: f["contra_" + c] = {m: [r2((x - X[c])[:, i].mean()), A.rango((x - X[c])[:, i], ss, R)] for i, m in ((0, "ganancia"), (1, "caida"))}
            print("@@", nom, u, json.dumps(f), flush=True)
            if k == "EVITA": ev = f["contra_IGUAL_MOVIDOS"]; out[u] = bool(ev["caida"][0] >= 1 and ev["caida"][1][0] > 0 and ev["ganancia"][0] >= -.5)
    return out


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="C", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_2002_2016", P, spy, hasta="2016-12-27", us=(.6,)); x = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy)
    print("@@ VARA", {u: [x[u], y[u]] for u in x}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe, us=(.6,))


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
