"""28/12/2026 (pedido de Clau, por un tweet sobre paperswithbacktest.com): dos ideas de los papers, medidas como cartera completa.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500, base de Ken French): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Precios con dividendos (Yahoo ajustado). Se decide con el cierre de fin de mes, se opera al cierre
de la rueda siguiente. Costo 0,6% por lado (1,2% ida y vuelta) sobre lo que se mueve de verdad; "doble" = 1,2% por lado.
1) MOMENTUM: cada mes, los 20 papeles que más subieron en 12 meses sin contar el último, en partes iguales.
   Contra: SPY quieto, y el grupo entero en partes iguales (sin costo). Informan: 10 papeles; 12 meses con el último; soltar recién al salir de los 40.
   Vara (en CEDEARs Y en S&P 500 fuera de CEDEARs): (a) neto contra el grupo, rango 99% por semestres sobre cero; (b) en el 30% final de los años,
   con costo doble, le gana por año al SPY y al grupo.
   Sin sesgo de supervivencia (informan): decil ganador de French desde 1927 y los fondos reales MTUM y SPMO contra SPY.
2) TENDENCIA: comprado si el cierre de fin de mes está arriba de su media de 200 ruedas; si no, en letras de EE.UU.
   Exámenes: mercado de EE.UU. de French 1927-2001 y 2002 a hoy. Informan: fondos sueltos, y CEDEARs papel por papel en partes iguales.
   GANA si con costo doble rinde más por año que mantener en los dos exámenes. CUIDA si, con costo normal, la peor caída baja al menos un cuarto y cuesta
   1 punto por año o menos en los dos exámenes, y también en 2 de cada 3 fondos.
Testigos: 200 carteras de 20 papeles al azar; tramposa (mira el mes siguiente) tiene que pasar.
Límite: solo papeles que hoy existen y hoy son CEDEAR. Infla a los dos (grupo y momentum), sobre todo contra el SPY.
"""
import csv, io, json, os, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
LADO = .006
r2 = lambda v: round(float(v), 2)
dice = lambda nom, **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def bajar_adj(s):
    """Serie de cierres ajustados por divisiones y dividendos."""
    from urllib.parse import quote
    from mesa.datos import gratis
    for k in range(3):
        try:
            r = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=946684800&period2={int(time.time())}&interval=1d&events=div%2Csplit", headers=gratis._UA_JSON, timeout=30)
            x = r.json()["chart"]["result"][0]; i = x["indicators"]; a = (i.get("adjclose") or [{}])[0].get("adjclose") or i["quote"][0]["close"]
            z = pd.Series(a, index=pd.to_datetime(x["timestamp"], unit="s").strftime("%Y-%m-%d"), dtype=float).dropna()
            return z[~z.index.duplicated(keep="last")]
        except Exception: time.sleep(1 + k)
    return pd.Series(dtype=float)


def panel(tks, cal):
    with ThreadPoolExecutor(6) as ex: d = dict(zip(tks, ex.map(lambda t: bajar_adj(t.replace(".", "-")), tks)))
    return limpiar({t: s for t, s in d.items() if len(s) > 320}, cal)


def limpiar(d, cal):
    X = pd.DataFrame(d).reindex(cal); X = X.where(X > 0); viejo = X.isna().rolling(10, min_periods=1).sum() >= 10; F = X.ffill().where(~viejo)
    malo = np.log(F / F.shift()).abs() > 1.1
    for t in F:
        k = np.flatnonzero(malo[t].to_numpy())
        if len(k): F.iloc[: k[-1] + 1, F.columns.get_loc(t)] = np.nan
    return F


def finmes(cal):
    m = np.array([f[:7] for f in cal]); return np.flatnonzero(m[1:] != m[:-1])


def simular(C, pesos, caja, lado, ms):
    """pesos(m, w_anterior) -> pesos por papel; lo que falta hasta 1 va a la caja. Devuelve rendimientos diarios, desde, por mes y rotación."""
    T, N = C.shape; w = np.zeros(N); dia, mes, rot = [], [], []
    for k in range(len(ms) - 1):
        a, z = ms[k] + 1, ms[k + 1] + 1; n = pesos(ms[k], w); n = np.where(np.isfinite(C[a]), n, 0); mv = np.abs(n - w).sum(); rot.append(mv / 2)
        with np.errstate(all="ignore"): g = C[a + 1:z + 1] / C[a]
        g = pd.DataFrame(np.where(n > 0, g, 1.0)).ffill().fillna(1.0).to_numpy(); q = (1 - n.sum()) * np.cumprod(1 + caja[a + 1:z + 1]); v = g @ n + q
        neto = v * (1 - mv * lado); dia.append(neto / np.concatenate([[1.0], neto[:-1]]) - 1); mes.append(neto[-1] - 1); w = g[-1] * n / v[-1]
    return np.concatenate(dia), np.array(mes), np.array(rot)


def ficha(d, caja):
    v = np.concatenate([[1.0], np.cumprod(1 + d)]); a = len(d) / 252; e = d - caja
    return {"anual": r2((v[-1] ** (1 / a) - 1) * 100), "sharpe": r2(e.mean() / e.std() * 252 ** .5) if e.std() > 0 else None, "peor_caida": r2((v / np.maximum.accumulate(v) - 1).min() * 100), "movimiento": r2(d.std() * 252 ** .5 * 100)}


def rango(x, g, R, a=99):
    u, i = np.unique(g, return_inverse=True); s, c = np.bincount(i, x), np.bincount(i); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def mejores(C, n, sin_ultimo=True, colchon=0):
    def f(m, w):
        v = C[m] if not sin_ultimo else C[m - 21]; x = v / C[m - 252]; x = np.where(np.isfinite(x) & np.isfinite(C[m]), x, -np.inf); o = np.argsort(-x); o = o[np.isfinite(x[o])]
        if colchon: q = [j for j in o[:colchon] if w[j] > 0]; o = (q + [j for j in o if j not in q])[:n]
        p = np.zeros(C.shape[1]); s = o[:n]
        if len(s): p[s] = 1 / len(s)
        return p
    return f


def grupo(C):
    def f(m, w): x = (np.isfinite(C[m]) & np.isfinite(C[m - 252])).astype(float); return x / max(x.sum(), 1)
    return f


def momentum(nom, X, cal, spy, caja, n=20, desde="2002-01"):
    C = X.to_numpy(float); R = np.random.default_rng(20261228); ms = finmes(cal); ms = ms[ms >= 252]; hay = np.array([np.isfinite(C[m] * C[m - 252]).sum() for m in ms]); ms = ms[(hay >= n * 2.5) & (np.array(cal)[ms] >= desde)]
    a0, z0 = ms[0] + 2, ms[-1] + 2; cj = caja[a0:z0]; sem = np.array([int(cal[m + 1][:4]) * 2 + (int(cal[m + 1][5:7]) > 6) for m in ms[:-1]]); corte = int((len(ms) - 1) * .7); dc = ms[corte] + 2 - a0
    P = {"top": mejores(C, n), "top_mitad": mejores(C, n // 2), "top_con_ultimo": mejores(C, n, False), "top_colchon": mejores(C, n, colchon=2 * n)}
    G = simular(C, grupo(C), caja, 0, ms); S = simular(spy[:, None], lambda m, w: np.ones(1), caja, 0, ms) if spy is not None else None
    dice(nom, papeles=C.shape[1], elegibles=[int(hay.min()), int(hay.max())], desde=cal[a0], final_desde=cal[a0 + dc], hasta=cal[z0 - 1], meses=len(ms) - 1)
    ref = {"grupo": G, **({"SPY": S} if S else {})}
    for k, o in ref.items(): dice(nom, cartera=k, todo=ficha(o[0], cj), final=ficha(o[0][dc:], cj[dc:]))
    out = {}
    for k, f in P.items():
        for l, t in ((LADO, "normal"), (2 * LADO, "doble"), (0, "sin_costo")):
            o = simular(C, f, caja, l, ms); q = {"todo": ficha(o[0], cj), "final": ficha(o[0][dc:], cj[dc:]), "rota_por_mes_pct": r2(o[2][1:].mean() * 100)}
            for b, y in ref.items(): x = (o[1] - y[1]) * 100; q["contra_" + b] = {"por_mes": r2(x.mean()), "rango99": rango(x, sem, R), "le_gana_meses": r2((x > 0).mean() * 100), "final_por_mes": r2(x[corte:].mean()), "final_rango95": rango(x[corte:], sem[corte:], R, 95)}
            out[k, t] = q; dice(nom, cartera=k, costo=t, principal=k == "top", **q)
    az = []
    for _ in range(200):
        def f(m, w): e = np.flatnonzero(np.isfinite(C[m] * C[m - 252])); p = np.zeros(C.shape[1]); p[R.choice(e, n, replace=False)] = 1 / n; return p
        az.append(simular(C, f, caja, 0, ms)[1].mean() * 100)
    real = (out["top", "sin_costo"]["contra_grupo"]["por_mes"]) + G[1].mean() * 100; dice(nom, testigo="azar_sin_costo", por_mes=[r2(v) for v in np.percentile(az, [5, 50, 95])], momentum=r2(real), azar_igual_o_mejor_pct=r2((np.array(az) >= real).mean() * 100))
    sig = {m: ms[k + 1] for k, m in enumerate(ms[:-1])}
    def tram(m, w): x = C[sig[m]] / C[m]; x = np.where(np.isfinite(x) & np.isfinite(C[m - 252]), x, -np.inf); p = np.zeros(C.shape[1]); p[np.argsort(-x)[:n]] = 1 / n; return p
    x = (simular(C, tram, caja, LADO, ms)[1] - G[1]) * 100; dice(nom, testigo="tramposa", por_mes=r2(x.mean()), rango99=rango(x, sem, R))
    v = out["top", "normal"]["contra_grupo"]["rango99"][0] > 0; d = out["top", "doble"]["final"]["anual"]; b = all(d > ficha(y[0][dc:], cj[dc:])["anual"] for y in ref.values())
    dice(nom, VARA_momentum={"a_contra_grupo": bool(v), "b_final_costo_doble": bool(b), "pasa": bool(v and b)}); return bool(v and b), out["top", "normal"]["rota_por_mes_pct"]


def tendencia(nom, X, cal, caja, desde="0", hasta="9", detalle=True):
    C = X.to_numpy(float); M = pd.DataFrame(C).rolling(200, min_periods=200).mean().to_numpy(); ms = finmes(cal); ini = 252 if C.shape[1] > 1 else np.flatnonzero(np.isfinite(M[:, 0]))[0]; fe = np.array(cal); ms = ms[(ms >= ini) & (fe[ms] >= desde) & (fe[ms] < hasta)]; ms = ms[ms + 1 < len(C)]
    el = lambda m: np.isfinite(M[m]) & np.isfinite(C[m]); ms = np.array([m for m in ms if el(m).any()]); cj = caja[ms[0] + 2:ms[-1] + 2]
    def man(m, w): e = el(m); return e / e.sum()
    def fil(m, w): e = el(m); return (e & (C[m] > M[m])) / e.sum()
    H = simular(C, man, caja, 0, ms); o = {t: simular(C, fil, caja, l, ms) for t, l in (("normal", LADO), ("doble", 2 * LADO))}; h = ficha(H[0], cj); f = {t: ficha(x[0], cj) for t, x in o.items()}
    g = f["doble"]["anual"] > h["anual"]; c = f["normal"]["peor_caida"] >= .75 * h["peor_caida"] and h["anual"] - f["normal"]["anual"] <= 1
    dice(nom, tendencia=True, desde=cal[ms[0] + 2], hasta=cal[ms[-1] + 1], mantener=h, filtro=f["normal"], filtro_doble_anual=f["doble"]["anual"], movidas_por_anio=r2(o["normal"][2].sum() / (len(ms) - 1) * 12), gana=bool(g), cuida=bool(c)); return bool(g), bool(c)


def french(arch):
    from mesa.datos import gratis
    b = gratis._S.get(f"https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{arch}_CSV.zip", timeout=60).content; z = zipfile.ZipFile(io.BytesIO(b)); return z.read(z.namelist()[0]).decode("latin-1").splitlines()


def filas(ls, n):
    """Primera tabla cuyas filas empiezan con una fecha de n cifras."""
    out = []
    for l in ls:
        p = [x.strip() for x in l.split(",")]
        if len(p[0]) == n and p[0].isdigit(): out.append(p)
        elif out: break
    return pd.DataFrame([[float(v) for v in p[1:] if v] for p in out], index=[p[0] for p in out])


def main():
    import probar_permutacion as PP
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    S = bajar_adj("SPY"); cal = list(S.index)
    if len(cal) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    irx = bajar_adj("^IRX").reindex(cal).ffill().fillna(0).to_numpy() / 100; caja = np.concatenate([[0], np.maximum(irx[:-1], 0) / 252]); spy = S.to_numpy()
    ced = PP.universo("cedears"); X = panel(ced, cal); a, rot = momentum("CEDEARS", X, cal, spy, caja)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    b, _ = momentum("SP_FUERA", panel(otras, cal), cal, spy, caja); print("@@ VARA MOMENTUM", {"cedears": a, "sp": b, "pasa": a and b}, flush=True)
    tendencia("CEDEARS_papel_por_papel", X, cal, caja)
    fondos = ["SPY", "QQQ", "DIA", "IWM", "EFA", "EEM", "EWZ", "ARGT", "GLD", "SLV", "XLE", "XLK", "XLF", "TLT"]; F = panel(fondos + ["MTUM", "SPMO"], cal); q = {t: tendencia(t, F[[t]], cal, caja) for t in fondos if t in F}
    for t in ("MTUM", "SPMO"):
        x = F[t].dropna(); i = cal.index(x.index[0]); d = F[t].iloc[i:].pct_change().iloc[1:].to_numpy(); s = S.iloc[i:].pct_change().iloc[1:].to_numpy(); dice("FONDO_MOMENTUM", fondo=t, desde=cal[i], ese=ficha(d, caja[i + 1:]), SPY=ficha(s, caja[i + 1:]))
    # French: con las empresas que quebraron o desaparecieron adentro
    D = filas(french("F-F_Research_Data_Factors_daily"), 8); fe = [f"{x[:4]}-{x[4:6]}-{x[6:]}" for x in D.index]; m = (D[0] + D[3]).to_numpy() / 100; rf = D[3].to_numpy() / 100; I = pd.DataFrame({"mercado": np.cumprod(1 + m)}, index=fe)
    t1 = tendencia("FRENCH_mercado_1927_2001", I, fe, rf, hasta="2002"); t2 = tendencia("FRENCH_mercado_2002_hoy", I, fe, rf, desde="2001-12-20")
    c = [v[1] for v in q.values()]; print("@@ VARA TENDENCIA", {"gana": t1[0] and t2[0], "cuida_examenes": t1[1] and t2[1], "cuida_fondos": f"{sum(c)} de {len(c)}", "cuida": t1[1] and t2[1] and sum(c) * 3 >= 2 * len(c)}, flush=True)
    L = french("10_Portfolios_Prior_12_2"); k = next(i for i, l in enumerate(L) if "Value Weight" in l and "Month" in l); W = filas(L[k:], 6) / 100; Y = filas(french("F-F_Research_Data_Factors"), 6) / 100; j = W.index.intersection(Y.index); g, mk, r = W.loc[j].iloc[:, 9], Y.loc[j][0] + Y.loc[j][3], Y.loc[j][3]
    an = lambda x: r2((np.prod(1 + x) ** (12 / len(x)) - 1) * 100); dd = lambda x: r2(((v := np.cumprod(1 + np.asarray(x))) / np.maximum.accumulate(np.concatenate([[1], v]))[1:] - 1).min() * 100)
    for d, h in (("1927", "2002"), ("2002", "2099"), ("2017", "2099")):
        s = (j >= d) & (j < h); cost = rot / 100 * 2 * LADO; dice("FRENCH_decil_ganador", desde=j[s][0], hasta=j[s][-1], ganador=an(g[s]), ganador_neto=an(g[s] - cost), mercado=an(mk[s]), peor_caida=[dd(g[s]), dd(mk[s])])
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    A = limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa); sa = S.reindex(fa).ffill().bfill().to_numpy(); ca = pd.Series(caja, cal).reindex(fa).fillna(0).to_numpy()
    print("@@ ARGENTINAS en dólares, sin dividendos: informa"); momentum("ARGENTINAS", A, fa, sa, ca, n=10, desde="0"); tendencia("ARGENTINAS_papel_por_papel", A, fa, ca)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
