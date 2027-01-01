"""01/01/2027. ¿El MODELO 2 complementa a la Teoría Dabul en el DESEMPATE? SOLO PRUEBA. NO mezclar en main. Definido ANTES de mirar el desempate.
Igual que desempate_dabul.py: cada 5 ruedas se sortean 200 veces 3 candidatos (y 5); se compra el mejor puesto. Ventaja = su rendimiento a 60 ruedas menos el promedio de los candidatos. Sin comisión extra: la compra ya estaba decidida.
Tres puntajes: v1 (congelada), modelo2 (26 pistas + resorte, impulso, empuje y momento) y las DOS juntas (promedio de los puestos del día).
Grupos que la teoría no vio al aprender: S&P 400, S&P 600, Europa. OJO: ya se miraron una vez en resorte_dabul.py (ahí las señales solas no pagaron la comisión); esto mide su uso en el desempate. Argentinas informa.
SIRVE: mayor a cero en los tres grupos y juntos con rango 99% por semestres (también entre igual de nerviosos). COMPLEMENTA: las dos juntas le ganan a la v1, de a pares, con el rango 99% arriba de cero, con 3 y con 5 candidatos.
"""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resorte_dabul as X
import probar_permutacion as PP, teoria_dabul as TD


def correr(G, escuela):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    R = np.random.default_rng(20270102); P, tk, fe, ind = G["ESCUELA"]; PP.OPC.update(entrada="O", monto=0.0); cols = np.isin(tk, escuela); D = X.Mesa(P, fe, "2003", "2019", cols); pi, po = X.pist_ok(D, ind); cinco = (np.arange(len(fe)) % 5 == 0)[:, None]; fa = np.array(fe)
    kw = dict(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, early_stopping=False, random_state=1); X1 = lambda p, d, j: np.column_stack([v[d, j] for v in p.values()]).astype(np.float32)
    E = TD.etapas(P["C"])["suba"]; d, j = np.nonzero(po & np.isfinite(E) & cinco & cols[None] & ((fa >= "2003") & (fa < "2018-12"))[:, None]); v1 = HistGradientBoostingClassifier(**kw).fit(X1(pi, d, j), E[d, j])
    Y = X.nerviosos(D.R[60], P["C"], D.ok, True); d, j = np.nonzero(D.ok & po & cinco & np.isfinite(Y)); m2 = HistGradientBoostingRegressor(**kw).fit(X.tabla(D, pi, d, j), Y[d, j]); del D, pi; ac = {}
    for nom in [k for k in G if k != "ESCUELA"]:
        P, tk, fe, ind = G[nom][:4]; PP.OPC.update(entrada="C" if nom in ("EUROPA", "ARGENTINAS") else "O", monto=2e4 if nom == "ARGENTINAS" else 0.0); D = X.Mesa(P, fe, "2003"); pi, po = X.pist_ok(D, ind if ind is not None else np.exp(np.nancumsum(np.nan_to_num(D.med)))); F = D.R[60]; ok = D.ok & po & np.isfinite(F); d, j = np.nonzero(ok)
        a, b = (np.full(ok.shape, np.nan) for _ in range(2)); a[d, j] = v1.predict_proba(X1(pi, d, j))[:, 1]; b[d, j] = m2.predict(X.tabla(D, pi, d, j)); a, b = X.puesto(a, ok), X.puesto(b, ok); S = {"v1": a, "modelo2": b, "juntas": a + b, "testigo": R.random(ok.shape)}
        with np.errstate(all="ignore"): s1 = X.rol(np.log(P["C"] / X.atras(P["C"], 1)), 250, "std")
        ng = 5 if np.median(ok.sum(1)[ok.sum(1) > 0]) >= 60 else 2; g = np.where(ok, np.ceil(X.puesto(s1, ok) * ng), 0)
        for n in (3, 5):
            for q in ("cualquiera", "igual de nerviosos"):
                v = {k: [] for k in S}; f = []
                for t in range(0, len(fe), 5):
                    x = {k: [] for k in S}
                    for w in ([np.flatnonzero(ok[t])] if q == "cualquiera" else [np.flatnonzero(ok[t] & (g[t] == z)) for z in range(1, ng + 1)]):
                        if len(w) < max(10, 2 * n): continue
                        c = w[np.argsort(R.random((200, len(w))), axis=1)[:, :n]]; y = F[t, c]
                        for k, s in S.items(): x[k].append((y[np.arange(200), s[t, c].argmax(1)] - y.mean(1)).mean())
                    if x["v1"]:
                        f.append(fe[t])
                        for k in S: v[k].append(np.mean(x[k]))
                if len(f) < 50: continue
                bl = X.bloques(np.array(f), 60); v = {k: np.array(z) for k, z in v.items()}; X.dice(nom, candidatos=n, entre=q, fechas=len(f), ventaja={k: X.r2(z.mean()) for k, z in v.items()}, rango99={k: X.rango99(bl, z, R) for k, z in v.items()}, desde_2019={k: X.r2(z[np.array(f) >= "2019"].mean()) for k, z in v.items()})
                if nom != "ARGENTINAS": ac.setdefault((n, q), []).append((bl, v))
        del D, pi
    com = []
    for (n, q), l in ac.items():
        b = np.concatenate([x[0] for x in l]); V = {k: np.concatenate([x[1][k] for x in l]) for k in l[0][1]}; u = {}
        for k in V: m = [X.r2(x[1][k].mean()) for x in l]; r = X.rango99(b, V[k], R); u[k] = dict(por_grupo=m, juntos=X.r2(V[k].mean()), rango99=r, SIRVE=bool(min(m) > 0 and r[0] > 0))
        di = V["juntas"] - V["v1"]; r = X.rango99(b, di, R); com.append(r[0] > 0); X.dice("VARA", candidatos=n, entre=q, **u, juntas_menos_v1=[X.r2(di.mean()), r], modelo2_menos_v1=[X.r2((V["modelo2"] - V["v1"]).mean()), X.rango99(b, V["modelo2"] - V["v1"], R)])
    X.dice("COMPLEMENTA", respuesta=bool(len(com) and all(com)))


if __name__ == "__main__":
    t0 = time.time(); X.correr = correr; X.main(); print("segundos", round(time.time() - t0))
