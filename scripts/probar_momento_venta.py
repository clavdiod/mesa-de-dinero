"""27/12/2026 (pedido de Clau): deducir de la historia el momento de vender una ganadora con algunos activos y ver si sirve para el resto.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin la base de la mesa ni secretos. NO mezclar en main.

Definido ANTES de mirar resultados:
  ESCUELA = mitad de los CEDEARs (sorteada, semilla fija) en el 60% inicial de los años. EXAMEN = la otra mitad en el 40% final.
    Segundo examen: acciones argentinas (dólares CCL, US$ 100.000 por día o más) en su 40% final, con lo aprendido en CEDEARs, sin tocar nada.
  Ganadora = subió 25% o más en 63 ruedas. F = lo que hace en las 20 ruedas siguientes, vendiendo o no al día siguiente.
PARTE 1, el momento. 18 rasgos (subas, distancia a medias, RSI, volumen, recorrido, rechazo, caída desde el máximo, volatilidad, mercado).
  Reglas de 1 y 2 condiciones con cortes en los extremos (10, 20, 80 y 90%), más un modelo de árboles.
  Dos metas: "rel" = F menos el promedio de las ganadoras de ese día (¿qué papel vender?); "abs" = F menos el F medio de las ganadoras (¿qué día?).
  Se eligen en la ESCUELA las 5 peores (t por meses; 150 casos y 20 meses como mínimo) y se examinan. "suerte" = qué t logra la mejor regla
  cuando los finales se sortean (rel: entre papeles del mismo día; abs: corriendo los finales en el tiempo).
  Sirve si en el EXAMEN la meta es < 0 con el rango 99% bajo cero (son 5 por meta: se exige más que 95%); modelo: rango 95%.
PARTE 2, la salida. Desde que un papel se vuelve ganadora, 120 ruedas: mantener contra 15 formas de salir (alarma móvil desde el máximo, medias, etc.).
  Lo vendido se pone en el promedio del grupo ("rota") o queda en efectivo a 0%. Vender y volver a comprar cuesta 1,2%.
  Se elige la mejor (rota) en la ESCUELA; sirve si en el EXAMEN le gana a mantener con el rango 95% sobre cero. Se muestran todas.
Corregido con datos inventados, ANTES de la primera corrida real: el índice del grupo usaba subas logarítmicas (favorecía a mantener ~4 puntos) y los
  rangos agrupaban por mes; ahora por trimestre, con 8 trimestres como mínimo para decir que sirve.
Límites: solo papeles que hoy existen (los que se fundieron no están: eso favorece a mantener); no usa noticias ni balances.
"""
import itertools, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from probar_permutacion import atras, rol

H20, HP, COSTO = 20, 120, 1.2
r2 = lambda v: round(float(v), 2)


def rasgos(P):
    O, H, L, C, V = (P[k] for k in "OHLCV"); pc = atras(C, 1)
    with np.errstate(all="ignore"):
        lr = np.log(C / pc); up, dn = rol(np.maximum(C - pc, 0), 14, "mean"), rol(np.maximum(pc - C, 0), 14, "mean")
        tr = np.fmax(H, pc) - np.fmin(L, pc); v20 = rol(V, 20, "mean")
        G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / pc - 1, -.6, .6), axis=1))).cumsum()  # partes iguales, suba simple
        g20 = np.r_[np.full(20, np.nan), G[20:] - G[:-20]]; g120 = G - pd.Series(G).rolling(200).mean().to_numpy()
        lug = np.where(H > L, (C - L) / np.where(H > L, H - L, 1), .5); sig = np.where(C >= pc, V, 0)
        X = {"sube5": C / atras(C, 5) - 1, "sube20": C / atras(C, 20) - 1, "sube63": C / atras(C, 63) - 1, "sube126": C / atras(C, 126) - 1,
             "sube252": C / atras(C, 252) - 1, "sobre_m20": C / rol(C, 20, "mean") - 1, "sobre_m50": C / rol(C, 50, "mean") - 1, "sobre_m200": C / rol(C, 200, "mean") - 1,
             "rsi14": 100 - 100 / (1 + up / np.where(dn == 0, 1e-12, dn)), "volumen_dia": V / atras(v20, 1), "volumen_20_vs_60": v20 / rol(V, 60, "mean"),
             "volumen_en_subas": rol(sig, 20, "sum") / rol(V, 20, "sum"), "recorrido_dia": tr / atras(rol(tr, 20, "mean"), 1), "cierre_lugar5": rol(lug, 5, "mean"),
             "caida_max20": C / rol(H, 20, "max") - 1, "volatilidad20": rol(lr, 20, "std"),
             "mercado20": np.repeat(g20[:, None], C.shape[1], 1), "mercado_vs_m200": np.repeat(g120[:, None], C.shape[1], 1)}
    return X, G


def filas(P, fechas, monto_entrada):
    PP.OPC.update(monto_entrada); X, G = rasgos(P); F = PP.futuro(P, H20)
    M = (X["sube63"] >= .25) & np.isfinite(F)
    for x in X.values(): M &= np.isfinite(x)
    d, j = np.nonzero(M); f = F[d, j]
    n = np.bincount(d, minlength=len(F)); m = np.bincount(d, f, minlength=len(F)) / np.maximum(n, 1)
    k = n[d] >= 5; d, j, f = d[k], j[k], f[k]
    mes = np.array([int(x[:4]) * 12 + int(x[5:7]) for x in fechas])[d]
    return dict(d=d, j=j, f=f, rel=f - m[d], mes=mes, X=np.column_stack([x[d, j] for x in X.values()]).astype(np.float32), nom=list(X), G=G)


def tmes(B, y, mes):
    """B: reglas x filas (bool). Media de y y t agrupando por mes."""
    u, inv = np.unique(mes, return_inverse=True); o = np.argsort(inv, kind="stable"); cor = np.r_[0, np.flatnonzero(np.diff(inv[o])) + 1]
    B = B[:, o].astype(np.float32); s = np.add.reduceat(B * y[o].astype(np.float32), cor, 1).astype(float); c = np.add.reduceat(B, cor, 1).astype(float)
    N = c.sum(1); m = s.sum(1) / np.maximum(N, 1); e = s - m[:, None] * c
    return m, m / np.maximum(np.sqrt((e ** 2).sum(1)) / np.maximum(N, 1), 1e-9), N, (c > 0).sum(1)


def buscar(E, y, R, meta, n_suerte=60):
    q = np.quantile(E["X"], [.1, .2, .8, .9], axis=0)
    con = [(k, "<", float(q[c, k])) for k in range(E["X"].shape[1]) for c in (0, 1)] + [(k, ">", float(q[c, k])) for k in range(E["X"].shape[1]) for c in (2, 3)]
    B = np.array([(E["X"][:, k] < v) if s == "<" else (E["X"][:, k] > v) for k, s, v in con])
    reg = [(a,) for a in range(len(con))] + [(a, b) for a, b in itertools.combinations(range(len(con)), 2) if con[a][0] != con[b][0]]
    A, Z = np.array([x[0] for x in reg]), np.array([x[-1] for x in reg])
    def todas(yy):
        o = [tmes(B[A[i:i + 100]] & B[Z[i:i + 100]], yy, E["mes"]) for i in range(0, len(reg), 100)]
        m, t, N, ms = (np.concatenate(x) for x in zip(*o)); t = np.where((N >= 150) & (ms >= 20), t, 0.0); return m, t, N, ms
    m, t, N, ms = todas(y); az = []
    dias, ini, cu = np.unique(E["d"], return_index=True, return_counts=True)  # filas ordenadas por día
    for _ in range(n_suerte):
        if meta == "rel":
            yy = y[np.lexsort((R.random(len(y)), E["d"]))]
        else:  # corre en el tiempo el nivel del día (lo que hizo el grupo) y sortea el resto dentro del día
            md = np.add.reduceat(y, ini) / cu; k = R.integers(H20, len(dias) - H20); res = y - np.repeat(md, cu)
            yy = np.repeat(np.roll(md, k), cu) + res[np.lexsort((R.random(len(y)), E["d"]))]
        az.append(todas(yy)[1].min())
    el, usa = [], []
    for i in np.argsort(t):  # las 5 peores sin repetir casi la misma regla
        w = B[A[i]] & B[Z[i]]
        if all((w & u).sum() / max((w | u).sum(), 1) < .5 for u in usa):
            el.append(i); usa.append(w)
        if len(el) == 5: break
    return [{"cond": [con[c] for c in reg[i]], "m": r2(m[i]), "t": r2(t[i]), "n": int(N[i])} for i in el], {"reglas": len(reg), "mejor_t": r2(t.min()), "suerte_mediana": r2(np.median(az)), "suerte_5pct": r2(np.quantile(az, .05)), "p": r2((1 + sum(a <= t.min() for a in az)) / (1 + len(az)))}


def rg(x, mes, R, a=95, n=4000):
    u, inv = np.unique(mes // 3, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (n, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def examen(D, w, meta, base, R, a):
    if w.sum() < 30: return {"n": int(w.sum()), "sin": "pocos"}
    y = D["rel"][w] if meta == "rel" else D["f"][w] - base; f = D["f"][w]; q = rg(y, D["mes"][w], R, a)
    return {"n": int(w.sum()), "papeles": len(set(D["j"][w])), "meses": len(set(D["mes"][w])), "despues": r2(f.mean()), "mediana": r2(np.median(f)), "bajan_pct": r2((f < 0).mean() * 100),
            "meta": r2(y.mean()), "rango": q, "sirve": bool(q[1] < 0 and len(set(D["mes"][w] // 3)) >= 8)}


def corta(D, w): return {**{k: D[k][w] for k in ("d", "j", "f", "rel", "mes", "X")}, "nom": D["nom"]}


# ---------- parte 2 ----------
def salidas(P, G, X):
    C, H, L = P["C"], P["H"], P["L"]; pc = atras(C, 1)
    with np.errstate(all="ignore"):
        atr = rol(np.fmax(H, pc) - np.fmin(L, pc), 14, "mean")
        m20, m50, m200, z = rol(C, 20, "mean"), rol(C, 50, "mean"), rol(C, 200, "mean"), X["sobre_m50"]
        clim = (X["volumen_dia"] >= 2) & (V60(P)) & (X["recorrido_dia"] >= 1.5)
    s = {f"alarma_{p}": (lambda c, mx, e, t, j, p=p: c < mx * (1 - p / 100)) for p in (8, 10, 12, 15, 20, 25, 30)}
    s.update({f"atr_{k}": (lambda c, mx, e, t, j, k=k: c < mx - k * atr[t, j]) for k in (3, 5)})
    s.update(bajo_m20=lambda c, mx, e, t, j: c < m20[t, j], bajo_m50=lambda c, mx, e, t, j: c < m50[t, j], bajo_m200=lambda c, mx, e, t, j: c < m200[t, j],
             estirada_30_m50=lambda c, mx, e, t, j: z[t, j] > .30, climax=lambda c, mx, e, t, j: clim[t, j], objetivo_20=lambda c, mx, e, t, j: c >= e * 1.2)
    return s


def V60(P): return P["V"] >= rol(P["V"], 60, "max")


def parte2(P, X, G, dentro, lo, hi, mes_f):
    """dentro: papeles; señales entre lo y hi. Devuelve por salida: resultado rotando y en efectivo, en %."""
    C, en = P["C"], P[PP.OPC["entrada"]]; F = PP.futuro(P, 20); w = (X["sube63"] >= .25)
    antes = pd.DataFrame(w.astype(float)).rolling(20, min_periods=1).max().shift().to_numpy() > 0
    S = w & ~antes & np.isfinite(F); S[:, ~dentro] = False; S[:max(lo, 253)] = False; S[min(hi, len(C) - HP - 2):] = False
    d, j = np.nonzero(S); I = np.exp(G); sal = salidas(P, G, X); out = {}
    fin = C[d + HP, j] / en[d + 1, j]; out["mantener"] = (fin, fin, np.full(len(d), HP), np.zeros(len(d), bool))
    k = np.arange(1, HP - 1); t = d[:, None] + k; jj = np.repeat(j[:, None], len(k), 1); c = C[t, jj]; e = en[d + 1, j][:, None]
    mx = np.maximum(np.maximum.accumulate(c, 1), e)
    for nom, f in sal.items():
        with np.errstate(all="ignore"): h = f(c, mx, e, t, jj)
        hay = h.any(1); a = np.where(hay, h.argmax(1), 0); x = t[np.arange(len(d)), a] + 1
        px = en[x, j] / e[:, 0]; cash = np.where(hay, px * (1 - COSTO / 200), fin); rota = np.where(hay, px * (1 - COSTO / 100) * I[d + HP] / I[x], fin)
        out[nom] = (rota, cash, np.where(hay, x - d, HP), hay)
    return d, j, mes_f[d], out


def tabla2(tag, r, R):
    d, j, mes, out = r; b = out["mantener"][0]
    if len(d) < 30: print("@@2", tag, json.dumps({"n": len(d), "sin": "pocos"})); return {}
    med = {}
    for k, (ro, ca, du, hay) in out.items():
        x = (ro - 1) * 100; y = (ro - b) * 100; med[k] = x.mean(); n5 = max(1, len(x) // 20)
        print("@@2", tag, json.dumps({"salida": k, "n": len(d), "rota": r2(x.mean()), "mediana": r2(np.median(x)), "contra_mantener": r2(y.mean()), "rango95": rg(y, mes, R) if k != "mantener" else None,
              "efectivo": r2((ca.mean() - 1) * 100), "peor5pct": r2(np.sort(x)[:n5].mean()), "peor5pct_efectivo": r2((np.sort(ca)[:n5].mean() - 1) * 100), "salen_pct": r2(hay.mean() * 100), "dura": r2(du.mean())}), flush=True)
    return med


# ---------- corrida ----------
def datos(cual):
    if cual == "arg":
        from mesa.agentes import anticipadores as AA
        acc = AA.datos_arg(PP.universo("acciones"), 10)[0]
        cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
        fe = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fe); return P, fe
    from mesa.datos import gratis
    ser = PP.bajar(PP.universo("cedears")); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(ser, fe); return P, fe


def correr(ced, arg, n_suerte=60):
    from sklearn.ensemble import HistGradientBoostingRegressor
    R = np.random.default_rng(20261227); P, fe = ced; oc, oa = {"entrada": "O", "monto": 0.0}, {"entrada": "C", "monto": 1e5}
    D = filas(P, fe, oc); N = P["C"].shape[1]; A = np.zeros(N, bool); A[R.permutation(N)[: N // 2]] = True
    corte = int(len(fe) * .6); esc = A[D["d"] * 0 + D["j"]] & (D["d"] < corte - H20); exa = ~A[D["j"]] & (D["d"] >= corte)
    Q = filas(arg[0], arg[1], oa); ca = int(len(arg[1]) * .6)
    ex = {"EXAMEN": (D, exa), "misma_mitad_final": (D, A[D["j"]] & (D["d"] >= corte)), "otra_mitad_inicio": (D, ~A[D["j"]] & (D["d"] < corte - H20)), "ARGENTINAS": (Q, Q["d"] >= ca)}
    E = corta(D, esc); be = E["f"].mean()
    print("@@", json.dumps({"cedears": N, "escuela": int(A.sum()), "desde": fe[0], "corte": fe[corte], "hasta": fe[-1], "filas_escuela": int(esc.sum()), "arg": arg[0]["C"].shape[1], "corte_arg": arg[1][ca],
          "ganadora_despues_20r": {"escuela": r2(be), **{k: r2(d["f"][w].mean()) for k, (d, w) in ex.items()}}}), flush=True)
    for meta in ("rel", "abs"):
        y = E["rel"] if meta == "rel" else E["f"] - be
        el, su = buscar(E, y, R, meta, n_suerte); print("@@1", meta, "busqueda", json.dumps(su), flush=True)
        for r in el:
            o = {}
            for k, (d, w) in ex.items():
                z = w.copy()
                for c, s, v in r["cond"]: z &= (d["X"][:, c] < v) if s == "<" else (d["X"][:, c] > v)
                o[k] = examen(d, z, meta, d["f"][w].mean(), R, 99)
            print("@@1", meta, json.dumps({"regla": " y ".join(f"{D['nom'][c]} {s} {v:.3g}" for c, s, v in r["cond"]), "escuela": {k: r[k] for k in "mtn"}, **o}, ensure_ascii=False), flush=True)
        mo = HistGradientBoostingRegressor(max_depth=3, learning_rate=.03, max_iter=200, min_samples_leaf=400, l2_regularization=10, random_state=1).fit(E["X"], np.clip(y, -40, 40))
        u = np.quantile(mo.predict(E["X"]), .1); o = {}
        for k, (d, w) in ex.items():
            p = np.full(len(w), np.inf); p[w] = mo.predict(d["X"][w]); o[k] = examen(d, w & (p <= u), meta, d["f"][w].mean(), R, 95)
        print("@@1", meta, json.dumps({"regla": "MODELO, 10% peor", **o}), flush=True)
    mf = lambda f: np.array([int(x[:4]) * 12 + int(x[5:7]) for x in f])
    PP.OPC.update(oc); X, G = rasgos(P)
    m = tabla2("escuela", parte2(P, X, G, A, 0, corte - HP, mf(fe)), R); print("@@2 elegida", max(m, key=m.get), flush=True)
    tabla2("EXAMEN", parte2(P, X, G, ~A, corte, len(fe), mf(fe)), R)
    PP.OPC.update(oa); X, G = rasgos(arg[0]); tabla2("ARGENTINAS", parte2(arg[0], X, G, np.ones(arg[0]["C"].shape[1], bool), ca, len(arg[1]), mf(arg[1])), R)


if __name__ == "__main__":
    t0 = time.time(); correr(datos("cedears"), datos("arg")); print("segundos", round(time.time() - t0))
