"""30/12/2026 (pedido de Clau: "más CEDEARs y más años"). La Teoría Dabul v1, CONGELADA, en los años anteriores a 2003, que nunca vio, y 17 papeles de cerca.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa ni la cartera. NO mezclar en main.

Definido ANTES de mirar: nada de la v1 cambia (etapas, pistas, reglas, modelo entrenado con la misma escuela de 2003 a 2018). Mercado: índice S&P 500 (el SPY nace en 1993).
EXAMEN 3: CEDEARs, de lo más viejo que haya hasta 9/2002.  EXAMEN 4: S&P 500 fuera de CEDEARs, igual. Solo días con 20 papeles o más. Misma vara, rango 99% por semestres.
Informa por época: hasta 1989, 1990-1996, 1997-2002 y desde 4/2019 (esta última ya se había visto).
GALERÍA: los 7 de antes y 10 más, elegidos por conocidos y variados. Toda su historia. Los avisos se muestran solo en años que el modelo no estudió.
Límite GRANDE en años viejos: solo papeles que hoy existen. Los que cayeron y quebraron no están, y eso favorece a comprar caídas.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
import teoria_dabul as TD
from teoria_dabul import ETAPAS, dice, r2

GALERIA = ["AAPL", "NVDA", "MELI", "KO", "PBR", "INTC", "VIST", "MSFT", "AMZN", "GOOGL", "TSLA", "WMT", "JPM", "XOM", "BABA", "VALE", "PFE"]
REGLA = {"suba": ["suba de 5 ruedas: 20% más bajo", "suba de 20 ruedas: 40% más bajo", "nervios de 60 contra 250: 40% más alto"],
         "baja": ["suba de 60 ruedas: 20% más bajo", "suba de 250 ruedas: 40% más bajo", "volumen en los días de suba: 40% más alto"],
         "meseta": ["lugar en el rango de 60: 20% más alto", "volumen en los días de suba: 40% más alto", "papeles arriba de su media de 200: 20% más bajo"]}


def armar(P, fe, m):
    F = {k: v.astype(np.float32) for k, v in TD.pistas(P, m).items()}; E = TD.etapas(P["C"]); F60 = PP.futuro(P, 60)
    listo = np.logical_and.reduce([np.isfinite(v) for v in F.values()]); return dict(P=P, fe=np.array(fe), F=F, E=E, F60=F60, listo=listo, ok=listo & np.isfinite(F60) & np.isfinite(E["suba"]), sem=TD.semestres(fe))


def entrenar(P, tks, cal, spy, esc):
    from sklearn.ensemble import HistGradientBoostingClassifier
    D = armar(P, cal, spy); fe = D["fe"]; Me = D["ok"] & ((fe >= "2003") & (fe < "2018-12") & (np.arange(len(fe)) % 5 == 0))[:, None] & esc[None]; d, j = np.nonzero(Me)
    cor = TD.condiciones({k: v[d, j] for k, v in D["F"].items()})[2]; X = np.column_stack([v[d, j] for v in D["F"].values()])
    return {e: HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, random_state=1).fit(X, D["E"][e][d, j]) for e in ETAPAS}, cor, len(d)


def puesto(D, mod, e, ok):
    d, j = np.nonzero(ok); p = np.full(ok.shape, np.nan); Z = np.column_stack([v[d, j] for v in D["F"].values()]); p[d, j] = mod[e].predict_proba(Z)[:, 1]; return pd.DataFrame(p).rank(axis=1, pct=True).to_numpy()


def examen(nom, D, mod, cor, desde, hasta, RK, solo=None):
    from sklearn.metrics import roc_auc_score
    R = np.random.default_rng(20261231); fe = D["fe"]; ok = D["ok"] & ((fe >= desde) & (fe < hasta))[:, None]; ok &= (ok.sum(1) >= 20)[:, None]; dd, jj = np.nonzero(ok)
    if len(dd) < 2000: dice(nom, {"pocos": len(dd)}); return {}
    dice(nom, {"desde": fe[dd.min()], "hasta": fe[dd.max()], "papeles": int(ok.any(0).sum()), "papeles_por_dia_mediana": r2(np.median(ok.sum(1)[ok.any(1)]))}); U = TD.contra_dia(D["F60"], ok); GG = {k: TD.contra_dia(D["E"][k], ok) for k in ETAPAS}; out = {}
    nomc, col, _ = TD.condiciones(D["F"], cor)
    for e in solo or ETAPAS:
        rk = pd.DataFrame(np.where(ok, RK[e], np.nan)).rank(axis=1, pct=True).to_numpy(); m5 = dd % 5 == 0; dice(nom, {"etapa": e, "acierto_de_orden_50_es_moneda": r2(roc_auc_score(D["E"][e][dd, jj][m5], rk[dd, jj][m5]) * 100)})
        out[e, "modelo"] = TD.examinar(nom, e, "modelo (10% más alto del día)", ok & (rk > .9), D["E"][e], GG[e], U, D["F60"], D["sem"], R, GG)
        if not solo: out[e, "regla"] = TD.examinar(nom, e, "regla", np.logical_and.reduce([col[nomc.index(x)] for x in REGLA[e]]) & ok, D["E"][e], GG[e], U, D["F60"], D["sem"], R, GG)
    return out


def main():
    from mesa.datos import gratis
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=-252460800&period2={int(time.time())}" if r == "max" else viejo(r)  # desde 1962; la mesa pide desde 2000
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); todo = A.bajar(ced, "max"); corta = lambda s, a: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= a]) > 400}
    sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sp]
    P, tks = PP.panel(corta(todo, "2002"), cal); N = len(tks); esc = np.zeros(N, bool); esc[np.random.default_rng(20261230).permutation(N)[: N // 2]] = True  # el mismo sorteo que la v1
    mod, cor, casos = entrenar(P, tks, cal, np.array([x["c"] for x in sp], float), esc); dice("ESCUELA", {"papeles": int(esc.sum()), "casos": casos, "debe_dar": "176 y 97407"})
    json.dump({"escuela": [t for t, q in zip(tks, esc) if q], "cortes": {k: [float(x) for x in v] for k, v in cor.items()}, "regla": REGLA}, open("scripts/resultados/dabul_v1.json", "w"), ensure_ascii=False, indent=1)
    gs = [x for x in gratis.yahoo_ohlcv("^GSPC", "max") if x["fecha"] >= "1968"]; cl = [x["fecha"] for x in gs]; idx = np.array([x["c"] for x in gs], float); largo = lambda s: PP.panel(corta(s, "1968"), cl)
    P, tk = largo(todo); D = armar(P, cl, idx); del P; RK = {e: puesto(D, mod, e, D["listo"]) for e in ETAPAS}; v = {3: examen("EXAMEN_3", D, mod, cor, "0", "2002-10", RK)}
    for a, z in (("0", "1990"), ("1990", "1997"), ("1997", "2002-10"), ("2019-04", "9")): examen(f"EPOCA_CEDEARS_{a}_{z}", D, mod, cor, a, z, RK, ["suba", "meseta"])
    # galería y cuenta papel por papel
    fe = D["fe"]; gal = {}; C = D["P"]["C"]; fuera = (fe < "2002-10") | (fe >= "2019-04")
    for t in GALERIA:
        if t not in tk: dice("GALERIA", {"falta": t}); continue
        w = tk.index(t); i0 = int(np.flatnonzero(np.isfinite(C[:, w]))[0]); tr = TD.tramos(C, D["E"], list(fe), w, fe[i0]); av = {e: (RK[e][:, w] > .9) & fuera for e in ("suba", "meseta")}; f = {"papel": t, "desde": fe[i0]}
        for e in ETAPAS:
            q = [(C[z, w] / C[a, w] - 1) * 100 for k, a, z in tr if k == e]; f[e] = {"veces": len(q), "mediana_pct": r2(np.median(q)) if q else None, "ruedas": r2(np.median([z - a for k, a, z in tr if k == e])) if q else None}
        m = fuera & D["ok"][:, w]; y = D["E"]["suba"][:, w] == 1; f["aviso_suba"] = {"dias_con_aviso": int((av["suba"] & m).sum()), "terminan_en_suba_pct": r2(y[av["suba"] & m].mean() * 100) if (av["suba"] & m).any() else None, "cualquier_dia_pct": r2(y[m].mean() * 100) if m.any() else None}; dice("GALERIA", f)
        gal[t] = {"fecha": list(fe[i0:]), "c": [r2(x) if x > 1 else round(float(x), 4) for x in C[i0:, w]], "tramos": [[k, str(fe[a]), str(fe[z])] for k, a, z in tr], "avisos": {"suba": [str(x) for x in fe[av["suba"]]]}}
    json.dump(gal, open("scripts/resultados/teoria_dabul_galeria_larga.json", "w"), ensure_ascii=False); del D, RK
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = largo(A.bajar(otras, "max")); D = armar(P, cl, idx); del P; RK = {e: puesto(D, mod, e, D["listo"]) for e in ETAPAS}; v[4] = examen("EXAMEN_4", D, mod, cor, "0", "2002-10", RK)
    for a, z in (("0", "1990"), ("1990", "1997"), ("1997", "2002-10"), ("2019-04", "9")): examen(f"EPOCA_SP_{a}_{z}", D, mod, cor, a, z, RK, ["suba", "meseta"])
    print("@@ VARA", {k: {q: [bool(v[x].get(k) and v[x][k][q]) for x in (3, 4)] for q in ("avisa", "plata")} for k in v[3]}, flush=True)


if __name__ == "__main__":
    t0 = time.time(); os.makedirs("scripts/resultados", exist_ok=True); main(); print("segundos", round(time.time() - t0))
