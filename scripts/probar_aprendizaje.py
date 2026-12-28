"""28/12/2026 (por un tweet que pasó Clau: "cómo entrenar bots con machine learning"): ¿un modelo entrenado elige papeles mejor que el grupo?
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Sigue los controles de la propia guía.
A) ELEGIR. 14 datos por papel, solo con precios y volumen hasta el cierre del día, como puesto dentro del grupo ese día (0 a 1), más 2 del grupo.
  Aprende el puesto que tuvo el papel en las h ruedas siguientes. Modelos: "arboles" (gradient boosting, poca profundidad) y "lineal" (ridge).
  Se reentrena cada enero con todo lo anterior, sin los casos cuyo final todavía no se conocía. El examen siempre es posterior.
  Cada 5 ruedas compra el 10% mejor puesto (mínimo 3) al día siguiente y lo tiene h ruedas. Compara contra el promedio del grupo del MISMO día.
  Costo: 1,2% por la parte que cambia respecto de la elección de h ruedas antes. El grupo no paga (le exige más al modelo).
  Principal: arboles, 20 ruedas, neto de costo. Informan: lineal, 60 ruedas, y la regla simple "momento" (suba de 12 meses sin el último).
  Vara: rango 99%, sorteando semestres enteros, arriba de cero en los DOS exámenes (CEDEARs desde 12/2016; S&P fuera de CEDEARs desde 2008).
  Testigos: "azar" (aprende con resultados mezclados) no debe pasar; "tramposa" (ve parte del futuro) sí.
B) VOLATILIDAD (lo que muestra el tweet). Desvío diario de las próximas 10 ruedas, mirado cada 5. Rivales: los últimos 10 días (el del tweet), EWMA 0,94
  (el que usa la mesa en Colas) y esa misma EWMA corregida por una constante aprendida. Vara: los arboles bajan el error medio 5% o más contra la EWMA corregida,
  con el rango 99% de la mejora arriba de cero, en los dos exámenes.
Límite: solo papeles que hoy existen; los que quebraron no están y eso JUEGA A FAVOR del modelo (comprar caídos parece mejor de lo que fue).
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

r2 = lambda v: round(float(v), 3)
COSTO, PASO = 1.2, 5
arboles = lambda: HistGradientBoostingRegressor(max_depth=3, max_iter=150, learning_rate=.05, min_samples_leaf=300, l2_regularization=1.0, early_stopping=False, random_state=0)
lineal = lambda: make_pipeline(StandardScaler(), Ridge(alpha=100.0))
puesto = lambda X: pd.DataFrame(X).rank(axis=1, pct=True).to_numpy()


def rango(x, g, R, a=99):
    u, inv = np.unique(g, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def rasgos(P):
    C, H, L, V = (P[k] for k in "CHLV"); l = np.log(C); d = l - atras(l, 1)
    em = lambda x: pd.DataFrame(x).ewm(span=27, adjust=False).mean().to_numpy(); up, dn = em(np.nan_to_num(np.maximum(d, 0))), em(np.nan_to_num(np.maximum(-d, 0)))
    f = {f"r{n}": l - atras(l, n) for n in (1, 5, 20, 60, 120)}
    f |= {"r250_20": atras(l, 20) - atras(l, 250), "vol20": rol(d, 20, "std"), "vol60": rol(d, 60, "std"), "max250": l - np.log(rol(H, 250, "max")), "min250": l - np.log(rol(L, 250, "min")),
          "ma50": l - np.log(rol(C, 50, "mean")), "ma200": l - np.log(rol(C, 200, "mean")), "rsi": up / (up + dn + 1e-12), "volumen": np.log(rol(V, 20, "mean") + 1) - np.log(rol(V, 60, "mean") + 1)}
    m = np.nanmean(np.clip(d, -.3, .3), axis=1); g = pd.Series(m)
    return f, d, [g.rolling(20).sum().to_numpy(), g.rolling(20).std().to_numpy()]


def entrenar_y_puntuar(X, Y, dias, h, hacer, inicios):
    """X: T x N x K. Reentrena en cada inicio; devuelve el puntaje T x N, solo en el examen."""
    S = np.full(Y.shape, np.nan); ok = np.isfinite(X).all(2)
    for a, b in zip(inicios, inicios[1:]):
        e = dias[dias + h < a]; m = ok[e] & np.isfinite(Y[e])
        if m.sum() < 5000: continue
        mod = hacer().fit(X[e][m], Y[e][m]); q = dias[(dias >= a) & (dias < b)]; mq = ok[q]
        if mq.any(): z = np.full(mq.shape, np.nan); z[mq] = mod.predict(X[q][mq]); S[q] = z
    return S


def elegir(S, F, dias, h, sem, R):
    antes, bru, net, g, rot, n = {}, [], [], [], [], []
    for t in dias:
        o = np.flatnonzero(np.isfinite(S[t]) & np.isfinite(F[t]))
        if len(o) < 15: continue
        k = max(3, len(o) // 10); q = o[np.argsort(-S[t, o])[:k]]; antes[t] = set(q); p = antes.get(t - h)
        c = 1.0 if p is None else len(antes[t] - p) / k; x = F[t, q].mean() - F[t, o].mean()
        bru.append(x); net.append(x - COSTO * c); g.append(sem[t]); rot.append(c); n.append(k)
    if len(set(g)) < 6: return {"sin": "pocos semestres", "fechas": len(g)}
    b, x, g = map(np.array, (bru, net, g)); q = rango(x, g, R); por = [x[g == s].mean() for s in np.unique(g)]
    return {"fechas": len(x), "semestres": len(por), "papeles_por_vez": r2(np.mean(n)), "bruto": r2(b.mean()), "bruto_rango99": rango(b, g, R), "cambia_pct": r2(np.mean(rot) * 100), "neto": r2(x.mean()), "neto_rango99": q,
            "semestres_a_favor": int(sum(v > 0 for v in por)), "primera_mitad": r2(x[:len(x) // 2].mean()), "segunda_mitad": r2(x[len(x) // 2:].mean()), "pasa": bool(q[0] > 0)}


def medir(nom, P, fe, desde, rapido=False):
    dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
    C = P["C"]; T, N = C.shape; R = np.random.default_rng(20261228); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); v = {}
    i0 = max(np.searchsorted(fe, desde), 260); an = np.array([f[:4] for f in fe]); inicios = [i0] + [i for i in range(i0 + 1, T) if an[i] != an[i - 1]] + [T]
    dias = np.arange(260, T, PASO); ex = dias[dias >= i0]
    with np.errstate(all="ignore"): f, d, mk = rasgos(P)
    f = {k: np.where(np.isfinite(x), x, np.nan) for k, x in f.items()}; vivo = np.isfinite(PP.futuro(P, 1))
    X = np.stack([np.where(vivo, puesto(np.where(vivo, x, np.nan)), np.nan) for x in f.values()] + [np.repeat(m[:, None], N, 1) for m in mk], 2).astype(np.float32)
    dice(papeles=N, desde=fe[i0], hasta=fe[-1], examen_dias=len(ex), entrenamientos=len(inicios) - 1)
    for h in (20, 60):
        F = PP.futuro(P, h); Y = puesto(F)
        for q, hacer in (("arboles", arboles), ("lineal", lineal)):
            S = entrenar_y_puntuar(X, Y, dias, h, hacer, inicios); o = elegir(S, F, ex, h, sem, R); dice(modelo=q, plazo=h, principal=(q, h) == ("arboles", 20), **o)
            if (q, h) == ("arboles", 20): v["ELEGIR"] = o.get("pasa")
        dice(modelo="momento_simple", plazo=h, **elegir(np.where(vivo, f["r250_20"], np.nan), F, ex, h, sem, R))
        if h == 20:
            Z = np.stack([R.permutation(y) for y in Y]); o = elegir(entrenar_y_puntuar(X, Z, dias, h, arboles, inicios), F, ex, h, sem, R); v["testigo_azar"] = o.get("pasa"); dice(modelo="testigo_azar", plazo=h, **o)
            Xt = np.concatenate([X, (Y + R.normal(0, 1, Y.shape))[..., None].astype(np.float32)], 2); o = elegir(entrenar_y_puntuar(Xt, Y, dias, h, arboles, inicios), F, ex, h, sem, R); v["testigo_tramposa"] = o.get("pasa"); dice(modelo="testigo_tramposa", plazo=h, **o)
    # B) volatilidad
    with np.errstate(all="ignore"):
        s = lambda n: rol(d, n, "std"); fut = np.full_like(C, np.nan); fut[:-10] = s(10)[10:]
        ew = np.sqrt(pd.DataFrame(np.where(np.isfinite(d), d, np.nan) ** 2).ewm(alpha=.06, min_periods=60).mean().to_numpy()); s5, s10, s20, s60 = (s(n) for n in (5, 10, 20, 60))
        base = np.where(vivo & (fut > 1e-4) & (s5 > 1e-4) & (s60 > 1e-4) & (ew > 1e-4), 1, np.nan)
        lg = lambda x: np.log(x) * base; Xv = np.stack([lg(x) for x in (s5, s10, s20, s60, ew)] + [np.repeat(np.log(mk[1])[:, None], N, 1), f["r20"], f["max250"]], 2); Yv = lg(fut) - lg(ew)
    pr = {"arboles": np.exp(entrenar_y_puntuar(Xv, Yv, dias, 11, arboles, inicios)) * ew, "ultimos_10_dias": s10, "ewma_mesa": ew}; cor = np.full_like(C, np.nan)
    for a, b in zip(inicios, inicios[1:]): e = dias[dias + 11 < a]; cor[a:b] = ew[a:b] * np.exp(np.nanmedian(Yv[e]))
    pr["ewma_corregida"] = cor; ok = np.isfinite(pr["arboles"]) & np.isfinite(fut) & np.isfinite(base); er = {}
    dd, jj = np.nonzero(ok); m = dd >= i0; dd, jj = dd[m], jj[m]
    for k, x in pr.items(): er[k] = np.abs(x[dd, jj] - fut[dd, jj]) * 100
    dif = er["ewma_corregida"] - er["arboles"]; q = rango(dif, sem[dd], R); mej = {k: r2((1 - er["arboles"].mean() / e.mean()) * 100) for k, e in er.items() if k != "arboles"}
    v["VOLATILIDAD"] = bool(mej["ewma_corregida"] >= 5 and q[0] > 0); dice(volatilidad_casos=len(dd), error_medio_pp={k: r2(e.mean()) for k, e in er.items()}, arboles_mejora_pct=mej, contra_corregida_rango99_pp=q, pasa=v["VOLATILIDAD"])
    return v


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); x = medir("EXAMEN_CEDEARS", P, spy, "2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy, "2008-01-01"); print("@@ VARA", json.dumps({k: [x.get(k), y.get(k)] for k in x}), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe, fe[min(len(fe) - 1, 1000)])


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
