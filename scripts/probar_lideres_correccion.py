"""1/1/2027 (Clau, tweet de @BlogJulianKomar: "estudiá a los grandes ganadores"). SOLO PRUEBA. NO mezclar en main. Yahoo, data912, lista del S&P 500: sin IOL, sin IA, sin la base.
La receta de líder, base tranquila y quiebre ya se probó y no anduvo (cuatro quiebres, multibagger). Lo que faltaba de este tweet: que la base se forme MIENTRAS EL MERCADO CORRIGE. Ventas, ganancias e historia de la empresa no se prueban acá.
Definido ANTES de mirar; no se ajusta:
  CORRECCIÓN = en las últimas 60 ruedas el SPY llegó a estar 10% o más debajo de su máximo de 250.   ANTES = subió 30% o más en las 120 ruedas previas a la base.   FUERZA = en 120 ruedas, entre el 20% que más subió del grupo.
  BASE = 40 ruedas con máximo y mínimo a 30% o menos.   QUIEBRE = cierre arriba del máximo de la base, a 5% o menos del máximo del año, con 1,5 veces el volumen de 50 ruedas.
  Se compra en la apertura siguiente y se tiene 60, 120 y 250 ruedas; 1,2% ida y vuelta; un caso por papel cada 60 ruedas.
VARA: a 120 ruedas, neto, contra papeles IGUAL DE NERVIOSOS los mismos días (mismo quinto de volatilidad de 60), rango 99% por semestres sobre cero en CEDEARs (desde 12/2016) Y S&P 500 fuera de CEDEARs (desde 2003). Con menos de 100 casos no se decide.
Además: de cada 100 papeles con la receta, ¿cuántos duplican en un año?, contra los igual de nerviosos. Y al revés: de las subas de 100% en un año, ¿cuántas tuvieron la receta en sus primeras 60 ruedas?
Límites: listas de hoy (las que quebraron no están: favorece a la receta); argentinas informan."""
import csv, io, json, os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_cuatro_formas as Q
import probar_permutacion as PP
from probar_permutacion import atras, rol
r2, COM = A.r2, 1.2


def senal(P, spy):
    H, L, C, V = (P[k] for k in "HLCV"); pa = lambda x: atras(x, 1)
    with np.errstate(all="ignore"):
        s = pd.Series(spy); cor = ((s / s.rolling(250, min_periods=200).max()).rolling(60).min() <= .9).to_numpy()[:, None]; hb, lb = pa(rol(H, 40, "max")), pa(rol(L, 40, "min")); antes = atras(C, 41) / atras(C, 161) >= 1.3; act = rol((V > 0).astype(float), 20, "sum") >= 15
        fz = pd.DataFrame(np.where(act, C / atras(C, 120), np.nan)).rank(axis=1, pct=True).to_numpy() > .8; qu = (C > hb) & (hb / lb <= 1.3) & (C >= .95 * rol(H, 250, "max")) & (V >= 1.5 * pa(rol(V, 50, "mean")))
    sin = qu & antes & fz & act; return {"CON CORRECCION": sin & cor, "sin correccion": sin & ~cor, "todas": sin}


def medir(nom, P, fe, spy, desde, todo=False):
    C, O, V = P["C"], P["O"], P["V"]; T, N = C.shape; en = P[PP.OPC["entrada"]]; R = np.random.default_rng(20270102); a0 = max(260, int(np.searchsorted(fe, desde))); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    with np.errstate(all="ignore"): vo = rol(np.log(C / atras(C, 1)), 60, "std")
    act = rol((V > 0).astype(float), 20, "sum") >= 15; qv = np.ceil(pd.DataFrame(np.where(act, vo, np.nan)).rank(axis=1, pct=True).to_numpy() * 5); mx = np.full((T, N), np.nan); mx[:-251] = np.stack([np.nanmax(C[t + 1:t + 251], 0) for t in range(T - 251)]) / en[1:T - 250] - 1
    S = senal(P, spy); F = {h: PP.futuro(P, h) for h in (60, 120, 250)}
    for k, s in S.items():
        w = []
        for j in range(N):
            u = -99
            for t in np.flatnonzero(s[:, j]):
                if t >= a0 and t - u >= 60: w.append((t, j)); u = t
        o = {"casos": len(w), "papeles": len({j for _, j in w}), "semestres": len({sem[t] for t, _ in w})}
        for h in F:
            x = [(F[h][t, j] - COM, F[h][t, j] - COM - np.nanmean(np.where(qv[t] == qv[t, j], F[h][t], np.nan)), F[h][t, j] - COM - np.nanmean(F[h][t]), sem[t]) for t, j in w if np.isfinite(F[h][t, j]) and qv[t, j] == qv[t, j]]
            if len(x) < 20: o[h] = {"pocos": len(x)}; continue
            x = np.array(x); o[h] = {"casos": len(x), "neto": r2(x[:, 0].mean()), "mediana": r2(np.median(x[:, 0])), "ganan_pct": r2((x[:, 0] > 0).mean() * 100), "contra_igual_de_nerviosos": r2(x[:, 1].mean()), "rango99": Q.rango(x[:, 1], x[:, 3].astype(int), R), "contra_grupo": r2(x[:, 2].mean()), "peor5": r2(np.sort(x[:, 0])[:max(1, len(x) // 20)].mean()), "mejor5": r2(np.sort(x[:, 0])[-max(1, len(x) // 20):].mean())}
        d = [(mx[t, j] >= 1, np.nanmean(np.where((qv[t] == qv[t, j]) & np.isfinite(mx[t]), mx[t] >= 1, np.nan))) for t, j in w if np.isfinite(mx[t, j]) and qv[t, j] == qv[t, j]]
        if len(d) >= 20: o["duplican_en_un_anio_pct"] = {"receta": r2(np.mean([a for a, _ in d]) * 100), "igual_de_nerviosos": r2(np.mean([b for _, b in d]) * 100)}
        print("@@", nom, k, json.dumps(o), flush=True); S[k] = o if k != "todas" else s
    g = [0, 0]  # subas de 100% en un año, desde su mínimo de 250 ruedas; una por papel y año
    for j in range(N):
        u = -999
        for t in range(a0, T - 251):
            if t - u >= 250 and np.isfinite(mx[t, j]) and mx[t, j] >= 1: g[0] += 1; g[1] += bool(S["todas"][t:t + 61, j].any()); u = t
    print("@@", nom, "SUBAS DE 100%", {"hubo": g[0], "con_la_receta_cerca_del_arranque": g[1]}, flush=True); return S["CON CORRECCION"].get(120, {}) if isinstance(S["CON CORRECCION"], dict) else {}


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2001"]; fe = [x["fecha"] for x in sp]; spy = np.array([x["c"] for x in sp], float); ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; SE = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))}; lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2001"]) > 320}; V = {}
    for nom, u, des in (("CEDEARS", ced, "2016-12-27"), ("SP500", sorted(SE - set(ced) - {"BRK.B", "GOOG"}), "2003")):
        P, tk = PP.panel(lim(A.bajar(u, "max")), fe); print("@@", nom, "papeles", len(tk), flush=True); V[nom] = medir(nom, P, np.array(fe), spy, des)
    print("@@ VARA", {k: bool(v.get("casos", 0) >= 100 and v["rango99"][0] > 0) for k, v in V.items()}, flush=True)
    try:
        acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index); P, tk = PP.panel(acc, fa); s = pd.Series(spy, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, np.array(fa), s.reindex(sorted(set(fe) | set(fa))).ffill().reindex(fa).to_numpy(), "2017")
    except Exception as ex: print("@@ ARGENTINAS error", type(ex).__name__, str(ex)[:150])


def inventado():
    R = np.random.default_rng(2); T, N = 5500, 150; m = R.normal(.0004, .011, (T, 1)); C = 50 * np.exp((m + R.normal(0, 1, (T, N)) * np.linspace(.01, .025, N)).cumsum(0)); O = np.vstack([C[:1], C[:-1]]); v = np.exp(R.normal(0, .5, (T, N)))
    medir("INVENTADO", {"O": O, "H": np.maximum(O, C) * 1.003, "L": np.minimum(O, C) * .997, "C": C, "V": v}, np.array([str(x)[:10] for x in pd.bdate_range("2003-01-01", periods=T)]), 100 * np.exp(m.cumsum()), "2003")


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
