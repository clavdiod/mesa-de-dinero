"""Cuentas del ranking argentino (1/1/2027). Copiadas SIN CAMBIOS de las pruebas con la historia (rama claude/prueba-ranking-largo) para que la sombra mida lo mismo que se probó.
Si se toca algo acá, subir VERSION en scripts/ranking_arg_sombra.py: la cuenta empieza de cero."""
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ADR = {"GGAL": "GGAL", "YPFD": "YPF", "PAMP": "PAM", "BMA": "BMA", "CEPU": "CEPU", "TGSU2": "TGS", "SUPV": "SUPV", "LOMA": "LOMA", "TECO2": "TEO", "CRES": "CRESY", "EDN": "EDN", "IRSA": "IRS", "BBAR": "BBAR"}
SEC = {"banco": "GGAL BMA BBAR SUPV BHIP VALO BYMA BPAT", "energia": "PAMP CEPU EDN TRAN TGSU2 TGNO4 METR CGPA2 ECOG GBAN CAPX DGCU2 DGCE AUSO", "petroleo": "YPFD CAPX CARC", "material": "ALUA TXAR LOMA HARG FERR", "campo": "CRES AGRO MORI SAMI SEMI LEDE MOLI MOLA INAG PATA INVJ", "inmueble": "IRSA IRCP CTIO RAGH CADO GCDI DYCA", "telecom": "TECO2 CVH GCLA", "industria": "MIRG COME BOLT LONG RIGO FIPL GAMI GRIM ROSE CELU INTR DOME"}


SECT = {t: k for k, v in SEC.items() for t in v.split()}


def panel(s, fe):
    P = {k: pd.DataFrame({t: pd.Series({x["fecha"]: x[k] for x in v}, dtype=float) for t, v in s.items()}).reindex(fe) for k in "ohlcv"}
    P["v"] = P["v"].where(P["c"].notna()).fillna(0); hay = P["c"].notna(); P["c"] = P["c"].ffill(limit=10)
    for k in "ohl": P[k] = P[k].where(hay, P["c"])
    return P


def preparar(P, n, minimo=55):
    c, M = P["c"], P["c"] * P["v"]; r = np.log(c / c.shift()); M = M.where(M > 0)
    med = M.fillna(0).rolling(60).median().shift(); op = (M.notna()).rolling(60).sum().shift()
    ok = (op >= minimo) & (med.where(op >= minimo).rank(axis=1, ascending=False) <= n); g = r.where(ok).clip(-.3, .3).mean(axis=1)
    e = r.sub(g, axis=0); roto = e.abs() > .45; e = e.mask(roto).clip(-.35, .35); ok &= ~roto
    return {"r": r, "e": e, "g": g, "M": M, "ok": ok, "med": med, **P}


def pistas(D, N=None):
    e, M, ok, c, h, l = (D[k] for k in ("e", "M", "ok", "c", "h", "l")); lv = np.log(M); s = e.rolling(60, min_periods=50).std().shift(); m60 = lv.rolling(60, min_periods=45).mean().shift()
    S = lambda k: e.rolling(k, min_periods=k).sum(); v1 = lv - m60; v5 = lv.rolling(5, min_periods=4).mean() - m60.shift(4); e1, e5 = e / s, S(5) / s / 5 ** .5; F = {}
    F["vol dia"] = v1; F["vol semana"] = v5; F["vol acelera"] = lv.rolling(3).mean() - lv.rolling(10, min_periods=8).mean(); F["vol puesto en 50"] = lv.rolling(50, min_periods=40).rank(pct=True)
    F["subio 1"] = e1; F["subio 5"] = e5; F["subio 20"] = S(20) / s
    d = lambda x, k: x.where(k).clip(-3, 3)  # con signo: +, subió
    F["subio 1 con vol x2 *"] = d(e1, v1 > np.log(2)); F["subio 1 sin vol *"] = d(e1, v1 < -np.log(1.5)); F["subio 5 con vol *"] = d(e5, v5 > np.log(1.5)); F["subio 5 sin vol *"] = d(e5, v5 < -np.log(1.3))
    uno = lambda k: k.astype(float).where(k)
    F["vol x2.5 sin moverse *"] = uno((v1 > np.log(2.5)) & (e1.abs() < .5)); F["vol seco y quieto *"] = uno((v5 < -np.log(1.5)) & (e.rolling(10).std() / s < .7))
    F["maximo de 20 con vol x2 *"] = uno((c >= c.rolling(20).max()) & (v1 > np.log(2))); F["minimo de 20 con vol x2 *"] = uno((c <= c.rolling(20).min()) & (v1 > np.log(2)))
    rg = (h - l).where(h > l); clv = ((2 * c - h - l) / rg).clip(-1, 1); mf = M.fillna(0)
    F["cierre en el rango"] = clv; F["cierre en el rango x vol"] = clv * np.exp(v1.clip(-2, 2)); F["flujo 5"] = (clv.fillna(0) * mf).rolling(5).sum() / mf.rolling(5).sum()
    sg = np.sign(e).fillna(0); ob = (sg * mf).rolling(20).sum() / mf.rolling(20).sum(); F["plata neta 20"] = ob; F["plata neta contra precio"] = ob.where(ok).rank(axis=1, pct=True) - S(20).where(ok).rank(axis=1, pct=True)
    am = np.log((D["r"].abs() + 1e-4) / M); F["mueve facil"] = am.rolling(5, min_periods=4).mean() - am.rolling(60, min_periods=45).mean()
    pu = D["med"].where(ok).rank(axis=1, ascending=False); lid = D["r"].where(pu <= 10).mean(axis=1)
    for k in (1, 5): F[f"atraso {k} contra lideres"] = (-(D["r"].rolling(k).sum().sub(lid.rolling(k).sum(), axis=0))).where(pu > 10)
    if N is not None:
        ra = np.log(N["c"] / N["c"].shift()); ra = ra.where(N["v"] > 0); nl = np.log((N["c"] * N["v"]).where(N["v"] > 0)); nv = nl - nl.rolling(60, min_periods=45).mean().shift(); rl = D["r"][ra.columns]; j = ra.notna() & rl.notna()
        q = lambda x: x.where(j).sub(x.where(j).mean(axis=1), axis=0); F["NY subio mas que aca"] = (q(ra) - q(rl)).where(j.sum(axis=1) >= 5).reindex(columns=e.columns); F["vol NY contra vol aca"] = (nv - v1[ra.columns]).reindex(columns=e.columns)
        F["NY subio con vol x1.5 *"] = (q(ra) / s[ra.columns]).clip(-3, 3).where(nv > np.log(1.5)).reindex(columns=e.columns)
    return {k: x.where(ok) for k, x in F.items()}


def simple(D, h):
    c, ok = D["c"], D["ok"]; roto = (D["e"].isna() & ok).rolling(h).sum().shift(-h - 1) > 0; f = (c.shift(-h - 1) / c.shift(-1) - 1) * 100
    f = f.where(ok & D["M"].notna().shift(-1).fillna(False) & ~roto & (f.abs() < 150)); return f.sub(f.mean(axis=1), axis=0), f


def nuevas(D, fac, sect=True):
    e, r, g, ok, c, M = (D[k] for k in ("e", "r", "g", "ok", "c", "M")); F = {}; S = lambda x, k: x.rolling(k, min_periods=k).sum(); s = e.rolling(60, min_periods=50).std().shift(); lv = np.log(M)
    v5 = lv.rolling(5, min_periods=4).mean() - lv.rolling(60, min_periods=45).mean().shift(5); e5 = S(e, 5) / s / 5 ** .5
    if sect:
        sc = pd.DataFrame(index=c.index, columns=c.columns, dtype=float)
        for k in SEC:
            t = [x for x in c.columns if SECT.get(x) == k]; z = e[t].where(ok[t]); n = z.notna().sum(axis=1); m = z.mean(axis=1).where(n >= 3)
            for x in t: sc[x] = m
        F["vuelta contra el sector 5"] = -(S(e.where(sc.notna()), 5) - S(sc, 5)) / s; F["sector fuerte 5"] = S(sc, 5); F["sector fuerte 20"] = S(sc, 20)
    me = pd.Index(c.index.str[:7]); mm = e.fillna(0).groupby(me).sum().where(ok.groupby(me).sum() >= 10); mes = {}
    for y in mm.index:
        prev = [f"{int(y[:4]) - k}{y[4:]}" for k in range(1, 21)]; q = mm.reindex(prev); mes[y] = q.mean().where(q.notna().sum() >= 4)
    sig = pd.Series(c.index, c.index).shift(-6).fillna(pd.Series(c.index, c.index)).str[:7]; F["mismo mes otros anios"] = pd.DataFrame({f: mes.get(m, mes[mm.index[-1]]) for f, m in sig.items()}).T.reindex(columns=c.columns).astype(float)
    F["mayor suba diaria de 20"] = e.rolling(20, min_periods=15).max(); F["nervioso 60"] = s; lc = np.log(c); F["cerca del maximo del anio"] = lc - lc.rolling(250, min_periods=200).max(); F["subio 12 meses menos 1"] = S(e.fillna(0), 250).shift(20).where(e.notna().rolling(250).sum() >= 200)
    def sens(x):  # sensibilidad de e al factor x
        x = x.reindex(c.index).fillna(0); mx = e.mul(x, axis=0).rolling(250, min_periods=180).mean() - e.rolling(250, min_periods=180).mean().mul(x.rolling(250, min_periods=180).mean(), axis=0); return mx.div(x.rolling(250, min_periods=180).var(), axis=0).shift()
    F["amplifica x mercado 5"] = sens(g).mul(S(g.fillna(0), 5), axis=0) - .0 * e
    for k, x in fac.items(): x = x.reindex(c.index).fillna(0); F[f"le toca por {k}"] = sens(x).mul(S(x, 5), axis=0) - S(e, 5)
    F["tamano"] = np.log(D["med"]); F["facil de mover"] = np.log((r.abs() + 1e-4) / M).rolling(60, min_periods=45).mean(); F["despegue por falta de volumen"] = e5 * (-v5).clip(0, 2); return {k: x.where(ok) for k, x in F.items()}


def simple_regla(F):
    """promedio de puestos de las cuatro vueltas (las que haya ese día para ese papel)"""
    q = [(s * F[k].rank(axis=1, pct=True)).stack(future_stack=True) for k, s in (("vuelta contra el sector 5", 1), ("subio 5", -1), ("subio 20", -1), ("atraso 5 contra lideres", 1)) if k in F]
    u = [x + 1 if x.max() <= 0 else x for x in q]; return pd.concat(u, axis=1).mean(axis=1).unstack()
