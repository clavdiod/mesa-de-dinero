"""01/01/2027. Verifica el código que iría a la mesa (scripts/dabul_2.py, dabul_sombra.py), no el de la prueba. SOLO PRUEBA. NO mezclar en main.
1 Corre el trabajo de la madrugada completo en una carpeta temporal. El orden de la v1 tiene que ser idéntico al del código que hoy está en main, con los mismos datos.
2 Con los mismos grupos del examen, el desempate con el código de la mesa (datos desde 2002, como en producción) tiene que dar lo mismo que la prueba, con hasta 0,1 puntos de diferencia.
"""
import importlib.util, json, sys, tempfile, time
from pathlib import Path
import numpy as np
from mesa.nucleo.reloj import ahora
from mesa.datos import gratis
from scripts import aprendiz_sombra as S, dabul_2 as D2, dabul_sombra as V
sys.path.insert(0, "scripts")
import desempate_dabul2 as Z, probar_permutacion as PP, resorte_dabul as X

t0 = time.time(); datos = S.datos("cedears", ahora().date()); S.datos = lambda *a: datos; d = Path(tempfile.mkdtemp()); V.main(d); a = json.loads((d / "puestos.json").read_text()); u = json.loads(next((d / "anotaciones").glob("*.json")).read_text())
sp = importlib.util.spec_from_file_location("viejo", "/tmp/dabul_sombra_main.py"); W = importlib.util.module_from_spec(sp); W_cfg = Path("config/dabul_v1.json").resolve(); sp.loader.exec_module(W); W.CONFIG = W_cfg; e = Path(tempfile.mkdtemp()); W.S.datos = lambda *a: datos; W.main(e, True); b = json.loads((e / "puestos.json").read_text())
o2, o1 = a["orden_2"], a["orden"]; c = [t for t in o1 if t in set(o2)]; r = np.corrcoef([c.index(t) for t in c], [o2.index(t) for t in c])[0, 1]
X.dice("MADRUGADA", segundos=round(time.time() - t0), v1_identica=a["orden"] == b["orden"], papeles_v1=len(o1), papeles_juntas=len(o2), sin_dabul_2=[t for t in o1 if t not in set(o2)], parecido_entre_ordenes=round(float(r), 2), primeros_v1=o1[:10], primeros_juntas=o2[:10], anotadas=len(u["juntas"]))


def correr(G, escuela):
    R = np.random.default_rng(20270102); corta = lambda P, f: ({k: v[np.array(f) >= "2002"] for k, v in P.items()}, [x for x in f if x >= "2002"]); P, tk, fe, ind = G["ESCUELA"]; Q, f = corta(P, fe); spy = ind[np.array(fe) >= "2002"]; mod = D2.aprender(Q, tk, f, spy, escuela, V.pistas)
    from sklearn.ensemble import HistGradientBoostingClassifier
    T1 = np.stack(list(V.pistas(Q, spy).values()), 2).astype(np.float32); E = V.etapas(Q["C"])["suba"]; fa = np.array(f); m = np.isfinite(T1).all(2) & np.isfinite(E) & ((fa >= "2003") & (fa < "2018-12") & (np.arange(len(f)) % 5 == 0))[:, None]; v1 = HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, random_state=1).fit(T1[m], E[m]); tot = {3: [], 5: []}
    for nom in ("SP400", "SP600", "EUROPA"):
        P, tk, fe, ind = G[nom][:4]; Q, f = corta(P, fe); PP.OPC.update(entrada="C" if nom == "EUROPA" else "O", monto=0.0); F = PP.futuro(Q, 60)
        if ind is None:
            with np.errstate(all="ignore"): ind = np.exp(np.nancumsum(np.nan_to_num(np.nanmean(np.clip(np.log(P["C"] / X.atras(P["C"], 1)), -.4, .4), axis=1))))
        T, ok = D2.tabla(Q, ind[np.array(fe) >= "2002"], V.pistas); ok &= np.isfinite(F)
        for n in (3, 5):
            v = []
            for t in range(0, len(f), 5):
                w = np.flatnonzero(ok[t])
                if f[t] < "2004" or len(w) < 10: continue
                z = D2.juntar(v1.predict_proba(T[t, w, :26])[:, 1], mod.predict(T[t, w])); c = np.argsort(R.random((200, len(w))), axis=1)[:, :n]; y = F[t, w][c]; v.append((y[np.arange(200), z[c].argmax(1)] - y.mean(1)).mean())
            tot[n].append(np.mean(v)); X.dice(nom, candidatos=n, fechas=len(v), juntas=X.r2(np.mean(v)))
    X.dice("CODIGO_DE_LA_MESA", uno_de_3=X.r2(np.mean(tot[3])), uno_de_5=X.r2(np.mean(tot[5])), prueba=[.51, .78])


X.correr = correr; X.main(); print("segundos", round(time.time() - t0))
