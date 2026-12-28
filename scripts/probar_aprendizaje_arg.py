"""28/12/2026 (Clau: "me gustaría que lo entrenes para acciones y bonos"). El mismo modelo de probar_aprendizaje.py, en acciones argentinas y en bonos
soberanos en dólares. SOLO PRUEBA, fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar; no se ajusta. Principal: 60 ruedas (el plazo de la sombra), arboles, neto de 1,2% por lo que cambia. Informa: 20 ruedas y lineal.
ACCIONES: hasta 20 años, en dólares CCL, solo cuando operaban US$ 100.000 por día o más; compra al cierre del día siguiente; elige el 10% (mínimo 3).
  "propio" aprende solo con argentinas (principal). "prestado" aprende con CEDEARs y S&P y se usa acá sin haber visto una argentina (informa).
  Vara: rango 99% por semestres arriba de cero en el principal, contra papeles igual de movidos y sin los caídos.
BONOS: Bonares y Globales en dólares (línea D), desde 09/2021, con los pagos contractuales sumados al precio (si no, cada pago parece una caída).
  Aprende hasta 2023 y se reentrena cada enero; examen desde 01/2024; elige 3 contra el promedio de los 11. Datos: los mismos 14 + ninguna tasa.
  Vara: rango 99% arriba de cero. Aclaración previa: con 11 bonos que se mueven juntos y 3 años de examen, difícilmente alcance para afirmar algo.
Testigo "azar": mismo modelo con resultados mezclados.
"""
import csv, io, json, os, sys, time
from datetime import date

import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import HistGradientBoostingRegressor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import confirmar_aprendizaje as K
import probar_alarmas as A
import probar_aprendizaje as M
import probar_permutacion as PP

r2 = M.r2
chico = lambda hoja: (lambda: HistGradientBoostingRegressor(max_depth=3, max_iter=150, learning_rate=.05, min_samples_leaf=hoja, l2_regularization=1.0, early_stopping=False, random_state=0))
BONOS = ["AL29", "AL30", "AL35", "AE38", "AL41", "GD29", "GD30", "GD35", "GD38", "GD41", "GD46"]
# tasa anual que rige desde cada julio, y amortizaciones ya hechas (canje 2020). Se controla contra config/bonos_flujos.yaml.
TASA = {"29": {2020: 1.0}, "30": {2021: .5, 2023: .75, 2027: 1.75}, "35": {2021: 1.125, 2022: 1.5, 2023: 3.625, 2024: 4.125}, "38": {2021: 2.0, 2022: 3.875, 2023: 4.25, 2024: 5.0}, "41": {2021: 2.5, 2022: 3.5}, "46": {2021: 1.125, 2022: 1.5, 2023: 3.625, 2024: 4.125}}
AMORT = {"29": ("2025-01-09", 10.0, 10.0), "30": ("2024-07-09", 4.0, 8.0), "46": ("2025-01-09", 100 / 44, 100 / 44)}


def pagos(tk, hasta="2027-02"):
    s, res, out = tk[-2:], 100.0, []
    for y in range(2021, 2028):
        for m in ("01", "07"):
            f = f"{y}-{m}-09"; base = y - 1  # el cupón de enero corre desde julio anterior; el de julio, desde enero (misma tasa)
            tasa = [v for k, v in sorted(TASA[s].items()) if k <= base]; i = (tasa[-1] if tasa else .125) / 2 * res / 100; am = 0.0
            if s in AMORT and f >= AMORT[s][0]: am = AMORT[s][1] if f == AMORT[s][0] else AMORT[s][2]
            if "2021-09" < f < hasta: out.append((f, i, am))
            res -= am
    return out


def controlar_pagos():
    cfg = yaml.safe_load(open("config/bonos_flujos.yaml", encoding="utf-8")); mal = []
    for t in BONOS:
        g = cfg["equivalentes"].get(t, t); p = {f: (i, a) for f, i, a in pagos(t)}.get("2027-01-09"); q = next((x for x in cfg["bonos"][g]["flujos"] if x["fecha"] == "2027-01-09"), None)
        if not q or abs(p[0] - q["interes"]) > .01 or abs(p[1] - (q.get("amortizacion") or 0)) > .01: mal.append((t, p, q))
    print("@@ pagos distintos de los guardados en la mesa", mal, flush=True); return not mal


def bonos():
    from mesa.datos import gratis
    s = {t: [x for x in gratis.data912_historial("bonds", t + "D")] for t in BONOS}; fe = sorted({x["fecha"] for v in s.values() for x in v}); out, ex = {}, []
    for t, v in s.items():
        cu = {}
        for f, i, a in pagos(t):
            pr = [x for x in fe if x < f]; k = 1 if f >= "2024-06" else 2  # liquidación: 48 hs hasta 05/2024, después 24 hs
            if len(pr) > k and pr[-k] >= v[0]["fecha"]: cu[pr[-k]] = i + a
        fac, w, an = 1.0, [], None
        for x in v:
            c = x["cierre"]
            if x["fecha"] in cu and an: fac *= (c + cu[x["fecha"]]) / c; ex.append(((c + cu[x["fecha"]]) / an - 1) * 100)
            an = c; w.append({"fecha": x["fecha"], "o": x["apertura"] * fac, "h": x["maximo"] * fac, "l": x["minimo"] * fac, "c": c * fac, "v": x["volumen"]})
        out[t] = w
    print("@@ rueda de pago con el pago sumado: mediana", r2(np.median(ex)), "n", len(ex), "(cerca de 0 = bien ajustado)", flush=True); return out, fe


def armar(P):
    N = P["C"].shape[1]
    with np.errstate(all="ignore"): f, d, mk = M.rasgos(P)
    viv = np.isfinite(PP.futuro(P, 1)); X = np.stack([np.where(viv, M.puesto(np.where(viv, np.where(np.isfinite(x), x, np.nan), np.nan)), np.nan) for x in f.values()] + [np.repeat(m[:, None], N, 1) for m in mk], 2).astype(np.float32)
    return X, f


def puntuar(X, Y, dias, h, hacer, ini, minimo):
    S = np.full(Y.shape, np.nan); ok = np.isfinite(X).all(2)
    for a, b in zip(ini, ini[1:]):
        e = dias[dias + h < a]; m = ok[e] & np.isfinite(Y[e]); q = dias[(dias >= a) & (dias < b)]; mq = ok[q]
        if m.sum() < minimo or not mq.any(): continue
        z = np.full(mq.shape, np.nan); z[mq] = hacer().fit(X[e][m], Y[e][m]).predict(X[q][mq]); S[q] = z
    return S


def control(S, F, vol, dias, sem, R, h, modo="principal", piso=15, k0=None):
    antes, x, g = {}, [], []
    for t in dias:
        o = np.flatnonzero(np.isfinite(S[t]) & np.isfinite(F[t]) & np.isfinite(vol[t]))
        if len(o) < piso: continue
        k = k0 or max(3, len(o) // 10); q = o[np.argsort(-S[t, o])[:k]]; antes[t] = set(q); p = antes.get(t - h); c = 1.0 if p is None else len(antes[t] - p) / k; ref = F[t, o].mean()
        if modo == "misma_vol": z = np.setdiff1d(o, q); ref = np.mean([F[t, z[np.argsort(np.abs(vol[t, z] - vol[t, a]))[:5]]].mean() for a in q])
        x.append(F[t, q].mean() - ref - 1.2 * c); g.append(sem[t])
    if len(set(g)) < 5: return {"sin": "pocos semestres", "fechas": len(x)}
    x, g = np.array(x), np.array(g); q = M.rango(x, g, R); por = [x[g == s].mean() for s in np.unique(g)]
    return {"fechas": len(x), "semestres": len(por), "a_favor": int(sum(v > 0 for v in por)), "neto": r2(x.mean()), "rango99": q, "primera_mitad": r2(x[:len(x) // 2].mean()), "segunda_mitad": r2(x[len(x) // 2:].mean()), "pasa": bool(q[0] > 0)}


def examen(nom, P, fe, desde, hoja, minimo, piso, k0, prestado=None):
    T, N = P["C"].shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); X, f = armar(P); dias = np.arange(260, T, M.PASO)
    i0 = max(np.searchsorted(fe, desde), 300); ini = [i0] + [i for i in range(i0 + 1, T) if fe[i][:4] != fe[i - 1][:4]] + [T]; ex = dias[dias >= i0]; vol = f["vol60"]; arriba = f["max250"] > np.log(.7)
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True); dice(papeles=N, historia=fe[0], examen=fe[i0], hasta=fe[-1], con_dato_por_dia=r2(np.isfinite(X[ex]).all(2).sum(1).mean()))
    for h in (60, 20):
        F = PP.futuro(P, h); Y = M.puesto(F); S = puntuar(X, Y, dias, h, chico(hoja), ini, minimo); dice(modelo="propio", plazo=h, principal=h == 60, **control(S, F, vol, ex, sem, R, h, piso=piso, k0=k0))
        if h == 60:
            if not k0: dice(modelo="propio", plazo=h, control="misma_vol", **control(S, F, vol, ex, sem, R, h, "misma_vol", piso)); dice(modelo="propio", plazo=h, control="sin_caidos", **control(np.where(arriba, S, np.nan), F, vol, ex, sem, R, h, piso=piso))
            Z = np.stack([R.permutation(y) for y in Y]); dice(modelo="testigo_azar", plazo=h, **control(puntuar(X, Z, dias, h, chico(hoja), ini, minimo), F, vol, ex, sem, R, h, piso=piso, k0=k0))
        dice(modelo="lineal", plazo=h, **control(puntuar(X, Y, dias, h, M.lineal, ini, minimo), F, vol, ex, sem, R, h, piso=piso, k0=k0)); dice(modelo="momento_simple", plazo=h, **control(np.where(np.isfinite(X).all(2), f["r250_20"], np.nan), F, vol, ex, sem, R, h, piso=piso, k0=k0))
        if prestado: dice(modelo="prestado", plazo=h, **control(prestado(X, dias, ini, fe, h), F, vol, ex, sem, R, h, piso=piso, k0=k0))


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="C", monto=0.0)
    if controlar_pagos():
        s, fe = bonos(); P, _ = PP.panel(s, fe); examen("BONOS", P, fe, "2024-01-01", 100, 600, 8, 3)
    # prestado: el modelo de EE.UU., con los mismos cortes de fecha
    ced = PP.universo("cedears"); spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; sp = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} | set(ced)
    PP.OPC.update(entrada="O", monto=0.0); Pu, _ = PP.panel(lim(A.bajar(sorted(sp - {"BRK.B", "GOOG"}), "max")), spy); Xu, _ = armar(Pu); Yu = {h: M.puesto(PP.futuro(Pu, h)) for h in (60, 20)}; du = np.arange(260, len(spy), M.PASO); oku = np.isfinite(Xu).all(2)
    def prestado(X, dias, ini, fe, h):
        S = np.full(X.shape[:2], np.nan); ok = np.isfinite(X).all(2)
        for a, b in zip(ini, ini[1:]):
            e = du[du + h < np.searchsorted(spy, fe[a])]; m = oku[e] & np.isfinite(Yu[h][e]); q = dias[(dias >= a) & (dias < b)]; mq = ok[q]
            if mq.any(): z = np.full(mq.shape, np.nan); z[mq] = M.arboles().fit(Xu[e][m], Yu[h][e][m]).predict(X[q][mq]); S[q] = z
        return S
    acc = AA.datos_arg(PP.universo("acciones"), 20)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= min(20, len(acc) * .3)].index)
    P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); examen("ACCIONES", P, fe, fe[min(len(fe) - 1, 1250)], 100, 1500, 12, None, prestado)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
# 1798452516
