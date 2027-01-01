"""29/12/2026 (Clau): el Escéptico. Rehace DESDE CERO las pruebas de las reglas que hoy pueden originar una compra. SOLO PRUEBA, no va a main.
Solo fuentes públicas (Yahoo, data912, ArgentinaDatos, SEC): sin IOL, IA, base de la mesa ni secretos.

Las cuentas (bajada, señales, compras, estadística) están escritas de nuevo acá. Lo original se importa solo para examinarlo.
Definido ANTES de mirar resultados. Tres errores que se buscan en cada prueba:
  1 FUTURO: se ensucian con ruido los datos posteriores a una fecha y las señales originales hasta esa fecha no tienen que cambiar.
  2 COMISION: 1,2% ida y vuelta descontado; se muestra bruto, neto y neto con el doble.
  3 SE REPITE: mis números contra los de la prueba original corrida el mismo día. Vale si las compras difieren hasta 5% y el neto por compra
    hasta 0,5 puntos (Anticipador ARG y pánico con balances: 10% y 1 punto, porque el modelo y la lectura de balances están rehechos).
  Además: que la regla probada sea la misma que usa la mesa (se llama a la función de la mesa en días al azar).
Aparte, ¿la ventaja está probada? Exceso = neto de la compra menos el promedio del grupo en las mismas ruedas (el grupo sin comisión).
  t por trimestres. Probada: t >= 3. Indicio: 2 a 3. Sin probar: menos de 2. Y tiene que ganar plata neta en el 30% final.
Compra: CEDEARs a la apertura siguiente; argentinas al cierre siguiente y solo con US$ 100.000 por día. Un papel no se repite mientras sigue abierto.
Límites: solo papeles que hoy existen, sin dividendos, alarmas, filtros de Riesgo ni votos del Comité.
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
CI, INI = 1.2, 260
RNG = np.random.default_rng(912)


def p(tipo, **k):
    print(tipo, json.dumps(k, ensure_ascii=False, default=lambda x: x.item() if hasattr(x, "item") else str(x)), flush=True)


# ---------- datos ----------
def baja_json(url, **kw):
    for k in range(4):
        try:
            r = requests.get(url, headers=kw.get("h", UA), timeout=40)
            if r.status_code == 200: return r.json()
        except Exception: pass
        time.sleep(1.5 * (k + 1))
    return None


def velas(sym):
    j = baja_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=10y&interval=1d")
    try: r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]; q["open"], q["close"], r["timestamp"]
    except Exception: return None
    df = pd.DataFrame({k: pd.to_numeric(pd.Series(q[k]), errors="coerce") for k in ("open", "high", "low", "close", "volume")})
    df.index = [datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d") for t in r["timestamp"]]
    df = df[df["close"] > 0]; df = df[~df.index.duplicated(keep="last")]
    df["volume"] = df["volume"].fillna(0)
    for k in ("open", "high", "low"): df[k] = df[k].where(df[k] > 0, df["close"])
    return df.astype(float)


def varias(tks, suf=""):
    with ThreadPoolExecutor(6) as ex:
        d = dict(zip(tks, ex.map(lambda t: velas(t.replace(".", "-") + suf), tks)))
    return {t: v for t, v in d.items() if v is not None and len(v) > 320}


def sin_rotos(df):
    """Un salto de más de 3 veces en un día es una división mal cargada: se usa solo lo posterior."""
    s = np.flatnonzero(np.abs(np.log(df["close"]).diff().to_numpy()) > 1.1)
    return df.iloc[s[-1] + 1:] if len(s) else df


# ---------- señales, papel por papel, con lo que se sabía al cierre de cada día ----------
def sma(s, n): return s.rolling(n).mean()


def sig_cazador(df, fr):
    c, v = df["close"], df["volume"]
    m50, m150, m200 = sma(c, 50), sma(c, 150), sma(c, 200)
    alto, bajo, vn = c.rolling(252).max(), c.rolling(252).min(), v.shift(1).rolling(20).mean()
    r10 = c.rolling(10).max() / c.rolling(10).min() - 1; r50 = c.rolling(50).max() / c.rolling(50).min() - 1
    ok = np.arange(len(df)) >= 260
    pos = (c - df["low"]) / (df["high"] - df["low"]).clip(lower=1e-9)
    return {"cazador_tendencia": ok & (c > m50) & (m50 > m150) & (m150 > m200) & (m200 > m200.shift(20)) & (c >= .75 * alto) & (c >= 1.3 * bajo) & (fr.reindex(df.index) >= .7),
            "cazador_maximo52": ok & (c >= alto.shift(1)) & (v >= 1.5 * vn) & (vn > 0),
            "cazador_gap": ok & (df["open"] / c.shift(1) - 1 >= .04) & (v >= 2.5 * vn) & (vn > 0) & (pos >= .5),
            "cazador_contraccion": ok & (r50 > 0) & (r10 < .35 * r50) & (c >= .9 * alto) & (c > m50)}


def rsi14(c):
    d = c.diff(); a = d.clip(lower=0).rolling(14).sum(); b = (-d.clip(upper=0)).rolling(14).sum()
    return (100 * a / (a + b)).where(b > 1e-12, 100.0).where(a.notna())


def hay_soporte(minimos, precio):
    piv = sorted(minimos[i] for i in range(2, len(minimos) - 2) if minimos[i] == min(minimos[i - 2:i + 3]))
    z = []
    for x in piv:
        if z and abs(x / (sum(z[-1]) / len(z[-1])) - 1) <= .015: z[-1].append(x)
        else: z.append([x])
    niv = [sum(g) / len(g) for g in z if sum(g) / len(g) <= precio * 1.005]
    return bool(niv) and precio <= max(niv) * 1.03


def sig_tecnico(df):
    c = df["close"]; mx = df["high"].shift(1).rolling(20).max(); mn = df["low"].shift(1).rolling(20).min()
    q = (c > mx) & (sma(c, 20) > sma(c, 50))
    cand = (rsi14(c) <= 32) & ~q & ~(c < mn)
    s = np.zeros(len(df), bool); lo, cc = df["low"].to_numpy(), c.to_numpy()
    for i in np.flatnonzero(cand.to_numpy()):
        if i >= 130: s[i] = hay_soporte(lo[i - 120:i], cc[i])
    return {"tecnico_quiebre": q, "tecnico_soporte": pd.Series(s, df.index)}


def sig_historia(df):
    x = df["close"].to_numpy(); T = len(x); a, b = np.zeros(T, bool), np.zeros(T, bool)
    if T > 300:
        W = np.lib.stride_tricks.sliding_window_view(x, 20); sd = W.std(1)
        Z = (W - W.mean(1, keepdims=True)) / np.where(sd > 0, sd, np.inf)[:, None]  # fila k = termina en k+19
        for t in range(270, T):
            e = np.arange(t - 270 + 19, t - 40)
            e = e[Z[e - 19] @ Z[t - 19] / 20 >= .85]
            if len(e) < 8: continue
            el = [e[0]]
            for y in e[1:]:
                if y - el[-1] >= 10: el.append(y)
            if len(el) < 8: continue
            el = np.array(el); r10, r20 = x[el + 10] / x[el] - 1, x[el + 20] / x[el] - 1
            a[t] = (r10 > 0).mean() >= .6 and r10.mean() > 0
            b[t] = (r20 > 0).mean() >= .65 and r20.mean() >= .03
    return {"historiador": pd.Series(a, df.index), "historia_acompana": pd.Series(b, df.index)}


def sig_caidas(df):
    c, v = df["close"], df["volume"]; m20 = c / c.shift(20) - 1
    vr = sma(v, 20) / v.shift(20).rolling(40).mean()
    d = c.diff().fillna(0); em = lambda s: s.ewm(alpha=2 / 28, adjust=False).mean()
    up, dn = em(d.clip(lower=0)), em(-d.clip(upper=0)); rs = 100 * up / (up + dn).clip(lower=1e-15)
    n = np.arange(len(df))
    return {"rebote": (c / c.rolling(60).max() - 1 <= -.30) & (m20 <= -.15), "panico": (n >= 61) & m20.between(-.60, -.10) & vr.between(1.5, 10),
            "retroceso": (n >= 220) & (c > sma(c, 200)) & (rs < 30) & (rs.shift(1) >= 30)}


def sig_wallstreet(C, spy, vix, tnx):
    cl = np.where(spy > spy.rolling(200).mean(), .5, -.5) + np.where(vix >= 30, -.3, np.where(vix <= 16, .2, 0)) - np.where(tnx - tnx.shift(20) >= .25, .2, 0)
    mom = C.shift(21) / C.shift(252) - 1; corte = mom.quantile(.7, axis=1)
    s = (C > C.rolling(200).mean()) & mom.ge(corte, axis=0)
    return s & pd.DataFrame(np.repeat((cl > -.4)[:, None], C.shape[1], 1), C.index, C.columns)


# ---------- Anticipador ARG rehecho ----------
def ult(serie, idx, n=5):
    s = pd.Series(serie).sort_index(); s = s[s > 0]
    return (s / s.shift(n) - 1).reindex(s.index.union(idx)).ffill().reindex(idx).fillna(0), s.reindex(s.index.union(idx)).ffill().reindex(idx)


def sig_anticipador(D, merv, rp, ccl, cal, h=20, meta=.12):
    Xs, Ys, F, K = [], [], [], []
    for t, df in D.items():
        c, v = df["close"], df["volume"]; rg = (df["high"] - df["low"]) / c
        d = c.diff(); a, b = d.clip(lower=0).rolling(14).sum(), (-d.clip(upper=0)).rolling(14).sum()
        X = pd.DataFrame({0: c / c.shift(1) - 1, 1: c / c.shift(5) - 1, 2: c / c.shift(20) - 1, 3: np.log((sma(v, 3) + 1) / (sma(v, 20).replace(0, 1) + 1)),
                          4: sma(rg, 5) / sma(rg, 20).replace(0, 1e-9), 5: c / c.rolling(20).max() - 1, 6: c / sma(c, 50) - 1, 7: (a / (a + b)).where(b > 0, 1.0),
                          8: ult(merv, df.index)[0], 9: ult(rp, df.index)[1] / 30, 10: ult(ccl, df.index)[0]})
        mx = c[::-1].rolling(h).max()[::-1].shift(-1)
        y = (mx / df["open"].shift(-1) - 1 >= meta).astype(float).where(mx.notna())
        q = np.arange(len(df)) >= 80
        Xs.append(X[q].to_numpy()); Ys.append(y[q].to_numpy()); F += list(df.index[q]); K += [t] * int(q.sum())
    X, y = np.vstack(Xs), np.concatenate(Ys); pos = {f: i for i, f in enumerate(cal)}
    d = np.array([pos.get(f, -1) for f in F]); K = np.array(K); S = pd.DataFrame(False, index=cal, columns=list(D))
    q = (d >= 0) & np.isfinite(X).all(1); X, y, d, K = X[q], y[q], d[q], K[q]
    for ini in range(750, len(cal), 250):
        tr = (d < ini - h - 1) & np.isfinite(y); te = (d >= ini) & (d < ini + 250)
        if tr.sum() < 2000 or not te.any(): continue
        m, s = X[tr].mean(0), X[tr].std(0) + 1e-9
        def dis(M):
            z = np.clip((M - m) / s, -6, 6); return np.c_[np.ones(len(z)), z, z * z]
        A, w = dis(X[tr]), np.zeros(23)
        for _ in range(500):
            g = A.T @ (1 / (1 + np.exp(-A @ w)) - y[tr]); g[1:] += w[1:]; w -= .5 * g / tr.sum()
        pt = dis(X[te]) @ w; el = pt >= np.quantile(A @ w, .9)
        for a_, b_ in zip(d[te][el], K[te][el]): S.iat[a_, S.columns.get_loc(b_)] = True
    return S


# ---------- compras ----------
class Mercado:
    def __init__(s, D, cal, entrada, monto):
        s.cal, s.tks = cal, sorted(D); M = lambda k: pd.DataFrame({t: D[t][k] for t in s.tks}).reindex(cal)
        c = M("close"); s.C = c.ffill(); s.O = M("open").where(c.notna(), s.C); s.V = M("volume").where(c.notna(), 0).fillna(0)
        s.E = s.O if entrada == "open" else s.C
        ok = (s.V > 0).rolling(20).sum() >= 15
        if monto: ok &= (s.C * s.V).rolling(20).mean() >= monto
        s.ok = ok & (s.V.shift(-1) > 0) & s.C.notna()

    def ret(s, h, demora=0):
        r = (s.C.shift(-h - demora) / s.E.shift(-1 - demora) - 1) * 100
        return r.where(s.ok)


def compras(S, R, h, desde):
    """[(día, papel, ganancia bruta)] sin repetir un papel que sigue abierto."""
    A, B = S.to_numpy(bool), R.to_numpy(); out = []
    for j in range(A.shape[1]):
        libre = desde
        for i in np.flatnonzero(A[:, j] & np.isfinite(B[:, j])):
            if i >= libre: out.append((i, j, B[i, j])); libre = i + h
    return out


def t_trim(x, fechas):
    """t de la media con errores agrupados por trimestre (las compras de un mismo trimestre se mueven juntas)."""
    x = np.asarray(x, float); q = pd.Series(x - x.mean()).groupby([f"{f[:4]}-{(int(f[5:7]) - 1) // 3}" for f in fechas]).sum(); G = len(q)
    se = np.sqrt((q ** 2).sum() * G / max(G - 1, 1)) / len(x)
    return round(float(x.mean() / se), 2) if se > 0 else None, G


def medir(nombre, M, S, h, orig, tol=(.05, .5), desde=INI):
    S = S.reindex(index=M.cal, columns=M.tks).fillna(False).astype(bool); R = M.ret(h); Rc = R.clip(-80, 150); T = len(M.cal)
    co = compras(S, R, h, desde)
    if len(co) < 20: return p("@@", regla=nombre, compras=len(co), sin="menos de 20 compras")
    d, j, g = (np.array(z) for z in zip(*co)); f = [M.cal[i] for i in d]
    gr = R.mean(axis=1).to_numpy(); neto = g - CI; ex = neto - gr[d]; corte = desde + int((T - desde) * .7); fin = d >= corte; ini = d + h < corte
    t, G = t_trim(ex, f); tb = t_trim(g - gr[d], f)[0]; R1 = M.ret(h, 1).to_numpy()[d, j]
    gc = Rc.to_numpy()[d, j]; o = np.sort(ex)
    m = lambda z: round(float(np.nanmean(z)), 2) if len(z) else None
    out = dict(regla=nombre, plazo=h, compras=len(co), bruto=m(g), neto=m(neto), neto_doble=m(g - 2 * CI), mediana_neta=round(float(np.median(neto)), 2), ganan=round(float((neto > 0).mean() * 100)),
               exceso=m(ex), exceso_bruto=m(g - gr[d]), t=t, t_bruto=tb, trimestres=G, exceso_sin_5_mejores=m(o[:-5]), un_dia_despues=m(R1 - CI),
               neto_primero=m(neto[ini]), neto_final=m(neto[fin]), exceso_primero=m(ex[ini]), exceso_final=m(ex[fin]), n=[int(ini.sum()), int(fin.sum())],
               desde_nov26=[int(sum(x >= "2026-11-01" for x in f)), m(neto[np.array(f) >= "2026-11-01"])])
    a = orig.get(nombre)
    if a and a.get("neto_primero") is not None:
        n = a["compras"]; mio = [m(gc[ini] - CI), m(gc[fin] - CI)]; suyo = [a["neto_primero"], a["neto_final"]]
        w = np.array(n) / sum(n); dif = float(np.dot(w, mio) - np.dot(w, suyo)); dn = abs(ini.sum() + fin.sum() - sum(n)) / sum(n)
        out.update(original={"n": n, "neto": suyo}, mio_igual_medida=mio, dif_neto=round(dif, 2), dif_compras_pct=round(dn * 100, 1), se_repite=bool(abs(dif) <= tol[1] and dn <= tol[0]))
    elif a: out["original"] = a
    out["ventaja"] = "probada" if (t or 0) >= 3 and out["neto_final"] > 0 else "indicio" if (t or 0) >= 2 and out["neto_final"] > 0 else "sin probar"
    p("@@", **out)


def leer_original(g):
    r = {}
    for l in open(f"scripts/resultados/esceptico_original_{g}.txt", encoding="utf-8"):
        if l.startswith(f"@@ {g} "): x = json.loads(l.split(" ", 2)[2]); r[x["regla"]] = x
        elif l.startswith(f"@@ DESPUES {g} "): x = json.loads(l.split(" ", 3)[3]); r[x["regla"]] = x
    return r


# ---------- examen de futuro sobre el código ORIGINAL ----------
def ensuciar(P, t):
    Q = {k: v.copy() for k, v in P.items()}; n = P["C"][t + 1:].shape
    r = np.exp(np.cumsum(RNG.normal(0, .05, n), 0))
    for k in "OHLC": Q[k][t + 1:] *= r
    Q["V"][t + 1:] *= np.exp(RNG.normal(0, 1, n))
    return Q


def futuro(fn, P, cortes, reglas=None):
    base = fn(P); mal = {k: 0 for k in base}; n = {k: 0 for k in base}
    for t in cortes:
        x = fn(ensuciar(P, t))
        for k in base:
            a, b = (z[k][0] if isinstance(z[k], tuple) else z[k] for z in (base, x))
            mal[k] += int((a[:t + 1] != b[:t + 1]).sum()); n[k] += int(a[:t + 1].sum())
    for k in base: p("@F", regla=k, cortes=len(cortes), senales_miradas=n[k], cambiaron=mal[k], mira_futuro=mal[k] > 0)


def correr(g):
    import probar_cuatro_controles as CC, probar_permutacion as PP
    from mesa.nucleo import calc
    uni = PP.universo("acciones" if g == "arg" else "cedears"); orig = leer_original(g)
    if g == "cedears":
        D = {t: sin_rotos(v) for t, v in varias(uni).items()}; D = {t: v for t, v in D.items() if len(v) > 300}
        spy = velas("SPY"); cal = list(spy.index); M = Mercado(D, cal, "open", 0)
        fr = (pd.DataFrame({t: v["close"] / v["close"].shift(126) - 1 for t, v in D.items()}).reindex(cal)).rank(axis=1, pct=True)
        S = {}
        for t, v in D.items():
            for k, s in {**sig_cazador(v, fr[t]), **sig_historia(v), **sig_tecnico(v), **sig_caidas(v)}.items(): S.setdefault(k, {})[t] = s
        S = {k: pd.DataFrame(x) for k, x in S.items()}
        ix = lambda q: velas(q)["close"].reindex(cal).ffill()
        vx, tn = ix("^VIX"), ix("^TNX"); S["wallstreet"] = sig_wallstreet(M.C, spy["close"], vx, tn)
        p("@I", grupo=g, papeles=len(D), desde=cal[0], hasta=cal[-1])
        medir("wallstreet", M, S["wallstreet"], 60, orig)
        for k in ("cazador_gap", "cazador_tendencia", "cazador_maximo52", "cazador_contraccion"):
            medir(k, M, S[k], 20, orig); orig[k + "@60"] = orig.get(k + " a 60"); medir(k + "@60", M, S[k], 60, orig)
        medir("historia_acompana", M, S["historia_acompana"], 40, orig)
        medir("panico_gana", M, con_ganancia(S["panico"], M), 63, orig, (.10, 1.0))
        medir("azar", M, pd.DataFrame(RNG.random(M.C.shape) < .01, cal, M.tks), 20, {})
        # la misma regla que usa la mesa
        from mesa.agentes import ganadores as GA, wallstreet as WS
        dicc = {t: [dict(fecha=f, o=a, h=b, l=c_, c=e, v=q) for f, a, b, c_, e, q in v.reset_index().itertuples(index=False)] for t, v in D.items()}
        dis = tot = si = 0; nom = {"tendencia": "cazador_tendencia", "maximo_52": "cazador_maximo52", "gap": "cazador_gap", "contraccion": "cazador_contraccion"}
        for t in RNG.choice(list(D), min(60, len(D)), replace=False):
            ii = [i for i in range(261, len(D[t]))]; hot = [i for i in ii if S["cazador_gap"][t].reindex(D[t].index).iloc[i] == True]
            for i in list(RNG.choice(ii, min(25, len(ii)), replace=False)) + hot[:10]:
                f = dicc[t][i]["fecha"]; ev = GA.evaluar_dia(dicc[t], i, None if pd.isna(fr[t].get(f, np.nan)) else fr[t][f])
                for a, b in nom.items(): m_, s_ = a in ev, bool(S[b][t][f] == True); tot += 1; dis += m_ != s_; si += m_
        p("@M", regla="cazador", comparados=tot, con_senal=si, distintos=dis)
        pr = {t: [[f, x] for f, x in v["close"].items()] for t, v in D.items()}; ind = {"SPY": [[f, x] for f, x in spy["close"].items()], "^VIX": [[f, x] for f, x in vx.items()], "^TNX": [[f, x] for f, x in tn.items()]}
        dis = tot = si = 0
        for i in RNG.choice(range(300, len(cal)), 12, replace=False):
            f = cal[i]; el = {s.ticker for s in WS.senales_en(pr, WS.clima(ind, f), f) if s.direccion > 0}
            for t in D:
                if f in D[t].index and D[t].index.get_loc(f) >= 260: a, b = t in el, bool(S["wallstreet"].at[f, t]); tot += 1; dis += a != b; si += a
        p("@M", regla="wallstreet", comparados=tot, con_senal=si, distintos=dis)
        ser = {t: [dict(fecha=f, o=a, h=b, l=c_, c=e, v=q) for f, a, b, c_, e, q in v.reset_index().itertuples(index=False)] for t, v in list(D.items())[::4]}
        P, _ = PP.panel(ser, cal); n = lambda s: s.to_numpy(float)
        cor = [900, 1500, 2100]
        futuro(lambda Q: CC.reglas_cazador(Q), P, cor); futuro(lambda Q: CC.reglas_comunes(Q), P, cor); futuro(lambda Q: {"panico": PP.s_panico(Q), "trampa (control: tiene que saltar)": PP.atras(Q["C"][::-1], 5)[::-1] > Q["C"]}, P, cor)
        futuro(lambda Q: {"wallstreet": CC.regla_wallstreet(Q, n(spy["close"]), n(vx), n(tn))}, P, cor)
        prueba_calc(D, S, calc)
    else:
        B = {t: sin_rotos(v) for t, v in varias(uni, ".BA").items()}
        ser = lambda u, c: {x["fecha"]: float(x[c]) for x in baja_json("https://api.argentinadatos.com/v1/" + u) if x.get(c) is not None and x["fecha"] >= "2016-12-01"}
        ccl, rp = ser("cotizaciones/dolares/contadoconliqui", "venta"), ser("finanzas/indices/riesgo-pais", "valor")
        cs = pd.Series(ccl).sort_index()
        def usd(v):
            k = cs.reindex(cs.index.union(v.index)).ffill().reindex(v.index); x = v.copy()
            for q in ("open", "high", "low", "close"): x[q] = v[q] / k
            return x[k.notna()]
        D = {t: usd(v) for t, v in B.items()}; D = {t: v for t, v in D.items() if len(v) > 300}
        cu = pd.Series([f for v in D.values() for f in v.index]).value_counts(); cal = sorted(cu[cu >= .4 * len(D)].index)
        M = Mercado(D, cal, "close", 1e5); mv = velas("%5EMERV"); merv = dict(usd(mv)["close"]) if mv is not None else {}
        S, SP = {}, {}
        for t in D:
            for k, s in {**sig_historia(D[t]), **sig_tecnico(D[t]), **sig_caidas(D[t])}.items(): S.setdefault(k, {})[t] = s
            for k, s in {**sig_historia(B[t]), **sig_tecnico(B[t])}.items(): SP.setdefault(k, {})[t] = s
        S, SP = ({k: pd.DataFrame(x) for k, x in z.items()} for z in (S, SP))
        p("@I", grupo=g, papeles=len(D), desde=cal[0], hasta=cal[-1], merval_hasta=max(merv) if merv else None)
        medir("anticipador_arg", M, sig_anticipador(D, merv, rp, ccl, cal), 20, orig, (.10, 1.0), 750)
        # DESPUES de la primera corrida (no cambia el veredicto): ¿por qué no se repite? El original entrena también con las divisiones mal cargadas
        crudo = varias(uni, ".BA"); rotos = {t: int((np.abs(np.log(v["close"]).diff()) > 1.1).sum()) for t, v in crudo.items()}
        p("@D", papeles_con_salto_roto={t: n for t, n in rotos.items() if n})
        U = {t: usd(v) for t, v in crudo.items()}; U = {t: v for t, v in U.items() if len(v) > 300}
        sa = sig_anticipador(U, merv, rp, ccl, cal); medir("anticipador_arg con saltos rotos en el entrenamiento", M, sa, 20, {"anticipador_arg con saltos rotos en el entrenamiento": orig["anticipador_arg"]}, (.10, 1.0), 750)
        for k in (3, 10, 21, 63, 125):  # la misma regla, reentrenada empezando k ruedas después: ¿el resultado aguanta?
            sa = sig_anticipador(D, merv, rp, ccl, cal[k:]).reindex(cal).fillna(False); medir(f"anticipador_arg corrido {k} ruedas", M, sa, 20, {}, desde=750 + k)
        for k, h in (("tecnico_quiebre", 10), ("tecnico_soporte", 10), ("historiador", 10), ("historia_acompana", 40)):
            medir(k, M, S[k], h, orig); medir(k + " (señal en pesos, como la mesa)", M, SP[k], h, {})
        for k in ("rebote", "panico", "retroceso"): medir(k, M, S[k], 63, orig)
        medir("azar", M, pd.DataFrame(RNG.random(M.C.shape) < .01, cal, M.tks), 20, {})
        acc = {t: [dict(fecha=f, o=a, h=b, l=c_, c=e, v=q) for f, a, b, c_, e, q in v.reset_index().itertuples(index=False)] for t, v in D.items()}
        P, tk = PP.panel(acc, cal); cor = [1100, 1700, 2200]
        futuro(lambda Q: CC.reglas_comunes(Q), P, cor)
        futuro(lambda Q: {"rebote": PP.s_rebote(Q), "retroceso": PP.s_retroceso(Q), "panico": PP.s_panico(Q), "trampa (control: tiene que saltar)": PP.atras(Q["C"][::-1], 5)[::-1] > Q["C"]}, P, cor)
        base = CC.anticipador_arg(acc, merv, rp, ccl, cal, tk); mal = 0; cor2 = [999, 1749]; R2 = np.random.default_rng(5)
        for t in cor2:
            lim = cal[t]; su = lambda s: {f: v * (np.exp(R2.normal(0, .2)) if f > lim else 1) for f, v in s.items()}
            sucio = {k: [x if x["fecha"] <= lim else {**x, **{q: x[q] * z for q in "ohlc"}} for x in f for z in [float(np.exp(R2.normal(0, .1)))]] for k, f in acc.items()}
            mal += int((CC.anticipador_arg(sucio, su(merv), su(rp), su(ccl), cal, tk)[:t + 1] != base[:t + 1]).sum())
        p("@F", regla="anticipador_arg", cortes=len(cor2), senales_miradas=int(base[:1750].sum()), cambiaron=mal, mira_futuro=mal > 0)
        prueba_calc(B, SP, calc)


def prueba_calc(D, S, calc):
    """Técnico, Historiador y «La historia acompaña»: mis señales contra las funciones de la mesa, mitad de los casos con señal."""
    r = {k: [0, 0, 0] for k in ("tecnico_quiebre", "tecnico_soporte", "historiador", "historia_acompana")}
    for t in list(D)[:: max(1, len(D) // 25)]:
        v = D[t]; n = len(v)
        if n < 400: continue
        W = [dict(cierre=c, maximo=h, minimo=l) for c, h, l in zip(v["close"], v["high"], v["low"])]
        ii = set(RNG.choice(range(300, n), 15, replace=False))
        for k in r: ii |= set(np.flatnonzero(S[k][t].reindex(v.index).fillna(False).to_numpy(bool)[300:])[:6] + 300)
        for i in map(int, ii):
            vs, u = W[i - 270:i], W[i]["cierre"]; c = [x["cierre"] for x in vs] + [u]
            q = u > max(x["maximo"] for x in vs[-20:]) and calc.sma(c, 20) > calc.sma(c, 50); per = u < min(x["minimo"] for x in vs[-20:])
            so = calc.soporte_cercano(vs, u); a = calc.patrones_parecidos(c, 20, .85, (5, 10, 20)); h1, h2 = a["horizontes"].get(10), a["horizontes"].get(20); m = a["casos"]
            mesa = {"tecnico_quiebre": q, "tecnico_soporte": bool(not q and not per and calc.rsi(c) <= 32 and so and u <= so["nivel"] * 1.03),
                    "historiador": bool(m >= 8 and h1["subas"] / m >= .6 and h1["promedio_pct"] > 0), "historia_acompana": bool(m >= 8 and h2["subas"] / m >= .65 and h2["promedio_pct"] >= 3)}
            for k in r: b = bool(S[k][t].get(v.index[i]) == True); r[k][0] += 1; r[k][1] += mesa[k]; r[k][2] += mesa[k] != b
    for k, x in r.items(): p("@M", regla=k, comparados=x[0], con_senal=x[1], distintos=x[2])


def con_ganancia(S, M):
    """Pánico solo si la empresa ganó plata en 12 meses, según lo que ya había presentado a la SEC ese día (cuenta propia: ganancia neta total)."""
    H = {"User-Agent": "MesaDeDinero research bot (uso personal, sin fines comerciales)"}
    ck = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in (baja_json("https://www.sec.gov/files/company_tickers.json", h=H) or {}).values()}
    S = S.reindex(index=M.cal, columns=M.tks).fillna(False).astype(bool); out = pd.DataFrame(False, S.index, S.columns); con = 0; dn = lambda a, b: (pd.Timestamp(b) - pd.Timestamp(a)).days
    for t in S.columns[S.any()]:
        if t not in ck: continue
        time.sleep(.15); j = baja_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{ck[t]}.json", h=H); G = ((j or {}).get("facts") or {}).get("us-gaap") or {}
        xs = [x for k in ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic") for u, y in ((G.get(k) or {}).get("units") or {}).items() if u == "USD" for x in y if x.get("start") and x.get("filed")]
        if not xs: continue
        con += 1; xs = [(x["filed"], x["start"], x["end"], dn(x["start"], x["end"]), x["val"]) for x in xs]
        for f in S.index[S[t]]:
            v = {}
            for a, s, e, n, val in sorted(z for z in xs if z[0] <= f): v[(s, e)] = (n, val)
            an = [(e, s, val) for (s, e), (n, val) in v.items() if 340 <= n <= 380]
            if not an: continue
            e, s, tot = max(an); par = [(e2, s2, n, val) for (s2, e2), (n, val) in v.items() if 0 <= dn(e, s2) <= 10 and n < 300]
            if par:
                e2, s2, n, val = max(par); prev = [w for (s3, e3), (n3, w) in v.items() if abs(dn(s, s3)) <= 10 and abs(n3 - n) <= 12]
                if prev: tot += val - prev[0]; e = e2
            if dn(e, f) <= 250: out.at[f, t] = tot > 0
    p("@I", balances=con)
    return out


if __name__ == "__main__":
    t0 = time.time(); correr(sys.argv[1]); print("segundos", round(time.time() - t0))
