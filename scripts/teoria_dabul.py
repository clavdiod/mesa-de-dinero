"""30/12/2026 (pedido de Clau): la TEORÍA DABUL. Mirar el gráfico de muchos CEDEARs, marcar cuándo empezó una suba fuerte, una baja fuerte o una meseta, y ver
si ANTES había algo en el gráfico que lo anunciara. SOLO PRUEBA, solo fuentes públicas: sin IOL, sin IA, sin la base de la mesa ni la cartera. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta después.
MEDIDA PROPIA DE CADA PAPEL: u = lo que ese papel suele moverse en 60 ruedas (desvío diario de las últimas 250 x raíz de 60). Así, KO y NVDA se miden con la misma vara.
TRES ETAPAS (se marcan mirando lo que pasó después; nadie las conoce en el momento):
  SUBA  = en las 60 ruedas siguientes sube 1,5 u antes de cerrar 0,5 u abajo.     BAJA = cae 1,5 u antes de cerrar 0,5 u arriba.
  MESETA = en las 60 siguientes ningún cierre se aleja más de 0,8 u.
PISTAS: 26 datos del gráfico conocidos al cierre de ese día (tendencia, lugar en el año, compresión, volumen, fuerza contra el SPY, cómo viene el mercado).
ESCUELA: la mitad de los CEDEARs (sorteada), 2003 a 2018. Se prueban todas las combinaciones de hasta 3 pistas ("está entre el 20% o 40% más alto/más bajo") y
  se elige, para cada etapa, la que más aumenta la frecuencia contra los demás papeles el mismo día (t por semestres; 400 casos o más; buena en las dos mitades de
  la escuela). Aparte, un modelo de árboles con las 26 pistas: muestra cuánto se puede exprimir del gráfico como máximo.
  Suerte: la misma búsqueda con las etapas mezcladas entre papeles del mismo día (20 veces) dice qué t aparece sin que haya nada.
EXAMEN 1: la OTRA mitad de los CEDEARs, desde 4/2019. EXAMEN 2: S&P 500 fuera de CEDEARs, desde 4/2019. Argentinas: informa.
VARA, en los DOS exámenes, rango 99% por semestres:  AVISA si la etapa aparece más que en los demás papeles el mismo día (rango sobre cero).
  GANA (suba) si además comprar al día siguiente y tener 60 ruedas, con 1,2% de comisión, le gana al grupo (rango sobre cero).
  SIRVE PARA VENDER (baja o meseta) si esos papeles rinden 1,2 puntos menos que el grupo, o peor, en 60 ruedas (rango debajo de -1,2).
Corregido con precios inventados al azar, ANTES de ver datos reales: con el desvío de 60 ruedas, "meseta" parecía anunciarse sola por el error de medir u; con 250 baja mucho.
  Y control de DIRECCIÓN: cada regla muestra también cuánto cambian las otras dos etapas. Si suben la suba y la baja juntas, avisa movimiento, no dirección.
Se miran días cada 5 ruedas para la escuela; en el examen, un caso por papel cada 20 ruedas. Límite: solo papeles que hoy existen.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

HP, r2 = 60, A.r2
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
ETAPAS = ("suba", "baja", "meseta")
GALERIA = ["AAPL", "NVDA", "MELI", "KO", "PBR", "DIS", "INTC", "VIST"]


def unidad(C):
    with np.errstate(all="ignore"): return rol(np.log(C / atras(C, 1)), 250, "std") * HP ** .5


def etapas(C):
    """1 si desde ese cierre arranca la etapa; NaN si todavía no se sabe."""
    T, N = C.shape; lc = np.log(C); u = unidad(C); su, ba, vs, vb = (np.zeros((T, N), bool) for _ in range(4)); mx = np.zeros((T, N))
    with np.errstate(all="ignore"):
        for k in range(1, HP + 1):
            d = np.full((T, N), np.nan); d[:-k] = (lc[k:] - lc[:-k]) / u[:-k]; mx = np.fmax(mx, np.abs(d))
            su |= (d >= 1.5) & ~vs; vs |= d <= -.5; ba |= (d <= -1.5) & ~vb; vb |= d >= .5
    ok = np.isfinite(u) & np.isfinite(C) & (u > 0); ok[-HP:] = False
    return {k: np.where(ok, v.astype(float), np.nan) for k, v in zip(ETAPAS, (su, ba, mx <= .8))}


def pistas(P, spy):
    H, L, C, V = (P[k] for k in "HLCV"); u = unidad(C); s1 = u / HP ** .5; lc = np.log(C); ls = np.log(spy)[:, None]
    em = lambda n: pd.DataFrame(C).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
    with np.errstate(all="ignore"):
        ret = lambda n: (lc - atras(lc, n)) / (s1 * n ** .5); e20, e50, e200 = em(20), em(50), em(200); pc = atras(C, 1); tr = (np.fmax(H, pc) - np.fmin(L, pc)) / C
        d = C - pc; ew = lambda x: pd.DataFrame(x).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().to_numpy(); rsi = 100 - 100 / (1 + ew(np.maximum(d, 0)) / np.maximum(ew(np.maximum(-d, 0)), 1e-12))
        rango = lambda n: np.log(rol(H, n, "max") / rol(L, n, "min")); q = np.where(H > L, (2 * C - H - L) / np.where(H > L, H - L, 1), 0)
        fr = lambda n: (lc - atras(lc, n) - (ls - atras(ls, n))) / (s1 * n ** .5); sub = np.where(d > 0, V, 0.); arr = np.where(np.isfinite(e200), (C > e200).astype(float), np.nan)
        m = np.repeat(np.nanmean(arr, axis=1)[:, None], C.shape[1], 1); sm = (ls - atras(ls, 60)); sm = np.repeat(sm, C.shape[1], 1)
        vm = lambda n: rol(V, n, "mean")
        return {"suba de 5 ruedas": ret(5), "suba de 20 ruedas": ret(20), "suba de 60 ruedas": ret(60), "suba de 120 ruedas": ret(120), "suba de 250 ruedas": ret(250),
                "distancia a la media de 20": np.log(C / e20) / u, "distancia a la media de 50": np.log(C / e50) / u, "distancia a la media de 200": np.log(C / e200) / u,
                "pendiente de la media de 50": np.log(e50 / atras(e50, 20)) / u, "pendiente de la media de 200": np.log(e200 / atras(e200, 20)) / u,
                "distancia al máximo del año": np.log(C / rol(H, 250, "max")) / u, "distancia al mínimo del año": np.log(C / rol(L, 250, "min")) / u, "lugar en el rango de 60": (C - rol(L, 60, "min")) / (rol(H, 60, "max") - rol(L, 60, "min")),
                "RSI": rsi, "ancho del rango de 20 contra el de 120": rango(20) / rango(120), "ancho del rango de 60 contra el de 250": rango(60) / rango(250), "nervios de 10 contra 60": rol(tr, 10, "mean") / rol(tr, 60, "mean"),
                "nervios de 60 contra 250": rol(tr, 60, "mean") / rol(tr, 250, "mean"), "volumen de 5 contra 60": vm(5) / vm(60), "volumen de 20 contra 120": vm(20) / vm(120), "volumen en los días de suba": rol(sub, 20, "sum") / rol(V, 20, "sum"),
                "flujo de dinero de 20": rol(q * V, 20, "sum") / rol(V, 20, "sum"), "fuerza contra el SPY en 20": fr(20), "fuerza contra el SPY en 120": fr(120), "papeles arriba de su media de 200": m, "SPY en 60 ruedas": sm}


def semestres(fe): return np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])


def contra_dia(Y, ok):
    with np.errstate(all="ignore"): return np.where(ok, Y - np.nanmean(np.where(ok, Y, np.nan), axis=1)[:, None], np.nan)


def t_sem(M, y, S):
    """M: casos x reglas (0/1). Devuelve t agrupado por semestre, cantidad y promedio."""
    a, n = (M * y[:, None]).T @ S, M.T @ S; N = n.sum(1); m = a.sum(1) / np.maximum(N, 1); z = a - m[:, None] * n
    return a.sum(1) / np.maximum(np.sqrt((z ** 2).sum(1)), 1e-9), N, m


def buscar(X, y, sem, minimo=400, ancho=60):
    """X: casos x condiciones. Combina hasta 3. Devuelve lista [(t, n, promedio, (i, j, k))] ordenada."""
    u, g = np.unique(sem, return_inverse=True); S = np.eye(len(u), dtype=np.float32)[g]; mitad = g < len(u) / 2; out, haz = [], [()]
    for _ in range(3):
        nue = {}
        for b in haz:
            B = X if not b else X * X[:, list(b)].prod(1)[:, None]; t, n, m = t_sem(B, y, S); a = t_sem(B[mitad], y[mitad], S[mitad])[2]; z = t_sem(B[~mitad], y[~mitad], S[~mitad])[2]
            for i in np.flatnonzero((n >= minimo) & (m > 0) & (a > 0) & (z > 0)):
                k = tuple(sorted((*b, int(i))))
                if len(set(k)) == len(k): nue[k] = (float(t[i]), int(n[i]), float(m[i]), k)
        v = sorted(nue.values(), reverse=True); out += v; haz = [x[3] for x in v[:ancho]]
        if not haz: break
    return sorted(out, reverse=True)


def condiciones(F, cortes=None):
    """Cada pista en cuatro cortes de la escuela: 20% y 40% más bajo, 40% y 20% más alto."""
    nom, col, cor = [], [], cortes or {}
    for k, v in F.items():
        if cortes is None: cor[k] = np.nanpercentile(v, [20, 40, 60, 80])
        for i, (q, d) in enumerate((("20% más bajo", 0), ("40% más bajo", 0), ("40% más alto", 1), ("20% más alto", 1))):
            nom.append(f"{k}: {q}"); col.append((v >= cor[k][i]) if d else (v <= cor[k][i]))
    return nom, col, cor


def rango99(x, sem, R, n=4000):
    u, i = np.unique(sem, return_inverse=True); s, c = np.bincount(i, x), np.bincount(i); k = R.integers(0, len(u), (n, len(u))); return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [.5, 99.5])]


def examinar(nom, e, quien, S, Y, G, U, F60, sem, R, GG={}):
    """S: señal. Y: etapa 0/1. G: etapa contra los demás el mismo día. U: rendimiento a 60 contra el grupo ese día."""
    d, j = PP.unicas(S & np.isfinite(G) & np.isfinite(U), F60, 20)
    if len(d) < 60: dice(nom, {"etapa": e, "quien": quien, "pocos": len(d)}); return None
    g, x = G[d, j] * 100, U[d, j]; f = {"etapa": e, "quien": quien, "casos": len(d), "papeles": len(set(j)), "aparece_pct": r2(Y[d, j].mean() * 100), "mismo_dia_los_demas_pct": r2((Y[d, j] - G[d, j]).mean() * 100),
         "diferencia": [r2(g.mean()), rango99(g, sem[d], R)], "las_tres_etapas_contra_los_demas": {k: r2(np.nanmean(v[d, j]) * 100) for k, v in GG.items()}, "rinde_60": r2(F60[d, j].mean()), "contra_grupo_60": [r2(x.mean()), rango99(x, sem[d], R)]}
    f["avisa"] = f["diferencia"][1][0] > 0; f["plata"] = f["contra_grupo_60"][1][0] > 1.2 if e == "suba" else f["contra_grupo_60"][1][1] < -1.2; dice(nom, f); return f


def tramos(C, E, fe, j, desde):
    """Las etapas de un papel, una detrás de otra, mirando el pasado."""
    out, t, T = [], int(np.searchsorted(fe, desde)), len(C) - 1
    while t < T:
        k = next((k for k in ETAPAS if E[k][t, j] == 1), None)
        if not k: t += 1; continue
        v = C[t:min(T, t + HP) + 1, j]; z = t + (int(v.argmax()) if k == "suba" else int(v.argmin()) if k == "baja" else len(v) - 1)
        if out and out[-1][0] == k and t - out[-1][2] <= 5: out[-1][2] = z
        else: out.append([k, t, z])
        t = z if z > t else t + 1
    return out


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score
    R = np.random.default_rng(20261230); ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 400}
    sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sp]; spy = np.array([x["c"] for x in sp], float)
    if len(cal) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})

    def armar(P, fe, sp_):
        F = pistas(P, sp_); E = etapas(P["C"]); F60 = PP.futuro(P, HP); ok = np.isfinite(F60) & np.isfinite(E["suba"]) & np.logical_and.reduce([np.isfinite(v) for v in F.values()]); return dict(P=P, fe=np.array(fe), F=F, E=E, F60=F60, ok=ok, sem=semestres(fe), G={k: contra_dia(v, ok) for k, v in E.items()}, U=contra_dia(F60, ok))
    P, tks = PP.panel(lim(A.bajar(ced, "max")), cal); Dc = armar(P, cal, spy); N = len(tks); esc = np.zeros(N, bool); esc[R.permutation(N)[: N // 2]] = True
    fe = Dc["fe"]; T = len(fe); dias = (fe >= "2003") & (fe < "2018-12") & (np.arange(T) % 5 == 0); Me = Dc["ok"] & dias[:, None] & esc[None]; d, j = np.nonzero(Me); se = Dc["sem"][d]
    dice("ESCUELA", {"papeles": int(esc.sum()), "casos": len(d), "desde": fe[d.min()], "hasta": fe[d.max()], "cada_cuanto_aparece_pct": {k: r2(Dc["E"][k][d, j].mean() * 100) for k in ETAPAS}})
    # 1) cómo estaba el gráfico justo antes (promedio de cada pista en puestos de 0 a 100 dentro del mismo día)
    Q = {k: pd.DataFrame(np.where(Dc["ok"], v, np.nan)).rank(axis=1, pct=True).to_numpy() * 100 for k, v in Dc["F"].items()}
    for e in ETAPAS:
        y = Dc["E"][e][d, j] == 1; w = {k: r2(np.nanmean(v[d, j][y]) - np.nanmean(v[d, j])) for k, v in Q.items() if k not in ("papeles arriba de su media de 200", "SPY en 60 ruedas")}
        dice("ANTES", {"etapa": e, "casos": int(y.sum()), "puestos_mas_que_los_demas": dict(sorted(w.items(), key=lambda x: -abs(x[1]))[:8])})
    # 2) la búsqueda
    nom, col, cor = condiciones({k: v[d, j] for k, v in Dc["F"].items()}); X = np.column_stack(col).astype(np.float32); reglas = {}
    for e in ETAPAS:
        ge = contra_dia(Dc["E"][e], Me)[d, j].astype(np.float32); r = buscar(X, ge, se); az = []
        for _ in range(20):
            o = np.lexsort((R.random(len(d)), d)); z = np.empty_like(ge); z[np.lexsort((np.arange(len(d)), d))] = ge[o]; b = buscar(X, z, se, ancho=15); az.append(b[0][0] if b else 0)
        reglas[e] = r[0][3]; dice("REGLA", {"etapa": e, "si": [nom[i] for i in r[0][3]], "t": r2(r[0][0]), "casos": r[0][1], "de_mas_pct": r2(r[0][2] * 100), "combinaciones": len(r), "t_por_suerte_mediana_y_max": [r2(np.median(az)), r2(max(az))],
             "otras": [[[nom[i] for i in x[3]], r2(x[0]), r2(x[2] * 100)] for x in r[1:4]]})
    # 3) el techo de lo que se puede sacar del gráfico
    XX = np.column_stack([v[d, j] for v in Dc["F"].values()]); mod = {e: HistGradientBoostingClassifier(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1, random_state=1).fit(XX, Dc["E"][e][d, j]) for e in ETAPAS}
    # 4) exámenes
    P2, _ = PP.panel(lim(A.bajar(otras, "max")), cal); Ds = armar(P2, cal, spy); res = {}

    def senal(D, e): S = np.ones(D["ok"].shape, bool); c = condiciones(D["F"], cor)[1]; return np.logical_and.reduce([S, *(c[i] for i in reglas[e])]) & D["ok"]
    def exam(nombre, D, cols, desde):
        q = (D["fe"] >= desde)[:, None] & cols[None]; ok = D["ok"] & q; dd, jj = np.nonzero(ok); Z = np.column_stack([v[dd, jj] for v in D["F"].values()]); dice(nombre, {"papeles": int(ok.any(0).sum()), "desde": D["fe"][dd.min()], "hasta": D["fe"][dd.max()]})
        GG = {k: contra_dia(D["E"][k], ok) for k in ETAPAS}; U = contra_dia(D["F60"], ok); m5 = dd % 5 == 0
        for e in ETAPAS:
            G = contra_dia(D["E"][e], ok); p = np.full(ok.shape, np.nan); p[dd, jj] = mod[e].predict_proba(Z)[:, 1]; rk = pd.DataFrame(p).rank(axis=1, pct=True).to_numpy(); y = D["E"][e][dd, jj]
            dice(nombre, {"etapa": e, "aparece_siempre_pct": r2(y.mean() * 100), "modelo_acierto_de_orden_50_es_moneda": r2(roc_auc_score(y[m5], rk[dd, jj][m5]) * 100)})
            res[nombre, e, "regla"] = examinar(nombre, e, "regla", senal(D, e) & ok, D["E"][e], G, U, D["F60"], D["sem"], R, GG); res[nombre, e, "modelo"] = examinar(nombre, e, "modelo (10% más alto del día)", ok & (rk > .9), D["E"][e], G, U, D["F60"], D["sem"], R, GG)
        perf = np.nan_to_num(D["E"]["suba"]) == 1; res[nombre, "suba", "tramposa"] = examinar(nombre, "suba", "tramposa", ok & perf, D["E"]["suba"], contra_dia(D["E"]["suba"], ok), U, D["F60"], D["sem"], R)
    exam("EXAMEN_1", Dc, ~esc, "2019-04"); exam("EXAMEN_2", Ds, np.ones(Ds["ok"].shape[1], bool), "2019-04")
    print("@@ VARA", {(e, w): {q: [bool(res[x, e, w] and res[x, e, w][q]) for x in ("EXAMEN_1", "EXAMEN_2")] for q in ("avisa", "plata")} for e in ETAPAS for w in ("regla", "modelo")}, flush=True)
    # galería: solo papeles conocidos elegidos de antemano, no la cartera de nadie
    gal = {}
    for t in GALERIA:
        if t not in tks: continue
        w = tks.index(t); i0 = int(np.searchsorted(fe, "2023-01")); gal[t] = {"escuela": bool(esc[w]), "fecha": list(fe[i0:]), "c": [r2(x) for x in P["C"][i0:, w]], "tramos": [[k, str(fe[a]), str(fe[z])] for k, a, z in tramos(P["C"], Dc["E"], list(fe), w, "2023-01")],
            "avisos": {e: [str(x) for x in fe[i0:][condiciones({k: v[i0:, w] for k, v in Dc["F"].items()}, cor)[1][reglas[e][0]] & np.logical_and.reduce([condiciones({k: v[i0:, w] for k, v in Dc["F"].items()}, cor)[1][i] for i in reglas[e]])]] for e in ETAPAS}}
    json.dump(gal, open("scripts/resultados/teoria_dabul_galeria.json", "w"), ensure_ascii=False)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index); P3, _ = PP.panel(acc, fa); PP.OPC.update(entrada="C", monto=1e5)
    exam("ARGENTINAS", armar(P3, fa, pd.Series(spy, cal).reindex(fa).ffill().bfill().to_numpy()), np.ones(P3["C"].shape[1], bool), "2019-04")


if __name__ == "__main__":
    t0 = time.time(); os.makedirs("scripts/resultados", exist_ok=True); main(); print("segundos", round(time.time() - t0))
