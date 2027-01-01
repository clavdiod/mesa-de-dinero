"""1/1/2027 (Clau: "es algo importante esto, veamos más datos históricos"). El ranking argentino en 21 años. SOLO PRUEBA. NO mezclar en main. Yahoo y argentinadatos: sin IOL, sin IA, sin la base.
Escrito ANTES de mirar; no se ajusta. Mismas pistas y mismo modelo que probar_predecir_2.py, sin tocar nada: reentrenado cada año solo con el pasado (primer año de examen, 2006, con lo aprendido desde 2001).

EXAMEN NUEVO: 2006-2018. El modelo nunca se probó ahí (algunas pistas sí se habían mirado de a una). 2019-2026 se repite solo para comparar.
  CONFIRMA si en 2006-2018, a 20 ruedas, los 5 mejores ganan al grupo y los 5 peores pierden, cada uno con t de 2,5 o más, y mejores menos peores da a favor en 10 de 13 años.
PAPELES QUE SE FUERON: se agregan APBR (Petrobras) y TS (Tenaris) hasta 2018, armados con su precio en Nueva York x el dólar implícito de GGAL. Faltan las chicas que quebraron.
REGLA SIMPLE, sin aprender nada: promedio de puestos de cuatro pistas de vuelta (contra el sector 5, subió 5, subió 20, atraso 5). Si anda parecido al modelo, es más confiable que los árboles.
DUREZA (informa): quintos del 1 al 5; entrar 3 ruedas más tarde; mitad más operada y menos operada del grupo; cuando el grupo sube o baja en las 20 ruedas siguientes; otras dos semillas; a 60 ruedas.
CARTERAS, 0,6% por punta, cada 20 ruedas, promedio de todos los arranques: A) 5 mejores (sigue si está entre los 12 primeros). B) CALMA: 10 papeles, sigue mientras esté entre los 20 primeros. C) SIN LOS 5 PEORES: todo el grupo menos esos.
  Cada una contra el grupo entero que se reacomoda igual y paga la misma comisión. SIRVE si el rango 95% de la ventaja anual queda sobre cero en 2006-2018 Y en 2019-2026.
OTROS PAÍSES, la misma máquina: Chile, México, Turquía y Polonia, examen 2010-2026. GENERAL si en 3 de 4 mejores menos peores tiene t de 2,5 o más. (Brasil ya dio que no.)
Testigo: blancos mezclados.
CORRECCIÓN, agregada después de probar con precios inventados y ANTES de ver un solo dato real: con azar puro una corrida dio t de -3,6, así que el t exagera. El t pasa a mirar 60 ruedas de arrastre (antes 23) y --nulo mide
  en 40 mercados inventados cuánto se dispersa. Los t de la vara se dividen por esa dispersión. Los t de las dos pruebas anteriores de hoy tienen la misma exageración.
SEGUNDA CORRIDA, escrita después de ver que el ranking NO se confirmó en 2006-2018 (diferencia +0,16): ¿faltaba historia para aprender o cambió el mercado? Se aprende de 2019-2026 y se examina 2006-2018, y se aprende de 2006-2013 y
  se examina 2014-2018. Si al revés anda (t 2,5 o más), la relación existía y faltaban datos; si no, el mercado cambió y nada asegura que siga. No cambia la vara, que ya dio NO. La primera corrida quedó en ranking_largo_salida_1.txt."""
import json, os, sys, warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import probar_predecir_2 as P2
import probar_volumen_corto as V
r2, dice = V.r2, V.dice
TR = "AKBNK GARAN ISCTR YKBNK HALKB VAKBN SKBNK TSKB ALBRK THYAO PGSUS TAVHL TUPRS PETKM AYGAZ EREGL KRDMD KCHOL SAHOL SISE TCELL TTKOM ARCLK VESTL FROTO TOASO OTKAR DOAS TTRAK ASELS BIMAS MGROS SOKM ULKER AEFES CCOLA ENKAI TKFEN EKGYO ISGYO HEKTS GUBRF BAGFS AKSEN ZOREN ODAS AKSA SASA ALARK DOHOL ECILC NETAS LOGO GOODY BRISA CIMSA AKCNS ANACM TRKCM IPEKE KOZAL KOZAA KARSN GSDHO IHLAS FENER GSRAY BJKAS".split()
PO = "PKO PEO SPL PZU KGH PKN PGE TPE ENA LPP CCC CDR CPS OPL ALR MBK BHW ING MIL ACP KTY KER JSW LWB DVL GTC EUR BDX CAR ATT PXM TRK RBW FTE AMC NEU CIE EAT STX AGO BRS COG APT ABC MRC PLW TEN 11B DOM ECH WWL SNK GPW KRU XTB LBW PCR ZEP".split()


def puntaje(D, F, h, y0, mezcla=False, semilla=1, reves=None):
    from sklearn.ensemble import HistGradientBoostingRegressor as HR
    X = pd.DataFrame({k: (x if k.endswith("*") else x.rank(axis=1, pct=True)).stack(future_stack=True) for k, x in F.items()}).astype("float32"); X = X[D["ok"].stack(future_stack=True).reindex(X.index)]; fe = D["c"].index; pos = {f: i for i, f in enumerate(fe)}
    dia = X.index.get_level_values(0); di = np.array([pos[f] for f in dia]); an = dia.str[:4].astype(int); Y = P2.simple(D, h)[0].rank(axis=1, pct=True).stack(future_stack=True).reindex(X.index).to_numpy().copy(); z = np.isfinite(Y); p = np.full(len(X), np.nan)
    if mezcla: Y[z] = np.random.default_rng(7).permutation(Y[z])
    if reves:
        (a, b), (c_, d_) = reves; te = (an >= c_) & (an < d_); tr = (an >= a) & (an < b) & z; lej = di[te].max() + h + 3 if a > c_ else 0; tr &= di > lej
        p[te] = HR(max_iter=200, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=5., random_state=1).fit(X[tr], Y[tr]).predict(X[te]); return pd.Series(p, index=X.index).unstack().reindex(index=fe, columns=D["c"].columns)
    for y in range(y0, 2027):
        te = an == y
        if te.any(): tr = (di < di[te].min() - h - 3) & z; p[te] = HR(max_iter=200, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=5., random_state=semilla, max_features=1.0 if semilla == 1 else .5).fit(X[tr], Y[tr]).predict(X[te])
    return pd.Series(p, index=X.index).unstack().reindex(index=fe, columns=D["c"].columns)


def tarde(D, h, k):
    f = (D["c"].shift(-h - k) / D["c"].shift(-k) - 1) * 100; f = f.where(D["ok"] & (f.abs() < 150)); return f.sub(f.mean(axis=1), axis=0)


def fila(x, s, m, h, anios=False):
    y = x.where(s)[m].mean(axis=1); a, t, _ = V.nw(y, max(h, 60)); o = [r2(a), r2(t)]; return (o, {k: r2(v) for k, v in y.groupby(y.index.str[:4]).mean().items()}) if anios else o


def medir(nom, D, S, epocas, h=20, dureza=True, m=5):
    fe = D["c"].index; x = P2.simple(D, h)[0]; S = S.where(D["ok"]); k = S.rank(axis=1, ascending=False, method="first"); n = S.notna().sum(axis=1); hay = n >= 3 * m; k = k[hay].reindex(fe); mej, peo = k.le(m), k.gt(n - m, axis=0) & k.notna(); res = {}
    for a, b in epocas:
        e = (fe >= a) & (fe < b); A, ya = fila(x, mej, e, h, True); B, yb = fila(x, peo, e, h, True); d = x.where(mej)[e].mean(axis=1) - x.where(peo)[e].mean(axis=1); g, t, _ = V.nw(d, max(h, 60)); ya = {y: r2((ya[y] or 0) - (yb[y] or 0)) for y in ya if ya[y] is not None and ya[y] == ya[y]}
        gan = x[e].where(mej).stack().dropna(); pier = x[e].where(peo).stack().dropna(); res[a] = {"mejores": A, "peores": B, "diferencia": [r2(g), r2(t)], "a_favor": f"{sum(v > 0 for v in ya.values())} de {len(ya)}", "mejores_gana_al_grupo_pct": r2((gan > 0).mean() * 100), "peores_pierde_pct": r2((pier < 0).mean() * 100), "un_papel_cualquiera_gana_pct": r2((x[e].stack().dropna() > 0).mean() * 100), "por_dia": r2(n[e].median())}
        dice(nom, h, f"{a}-{b}", {**res[a], "diferencia_por_anio": ya})
    if dureza:
        q = S.rank(axis=1, pct=True); med = D["med"].where(D["ok"]).rank(axis=1, pct=True); gr = P2.simple(D, h)[1].mean(axis=1)
        for a, b in epocas:
            e = (fe >= a) & (fe < b); o = {"quintos_del_peor_al_mejor": [fila(x, (q > i / 5) & (q <= (i + 1) / 5), e, h) for i in range(5)]}; xt = tarde(D, h, 4); o["entrando_3_ruedas_despues"] = {"mejores": fila(xt, mej, e, h), "peores": fila(xt, peo, e, h)}
            for s, c in (("mas_operadas", med > .5), ("menos_operadas", med <= .5)): Sc = S.where(c); kk = Sc.rank(axis=1, pct=True); xx = x.where(c).sub(x.where(c).mean(axis=1), axis=0); o[s] = {"tercio_mejor": fila(xx, kk > 2 / 3, e, h), "tercio_peor": fila(xx, kk <= 1 / 3, e, h)}
            for s, c in (("grupo_sube", gr > 0), ("grupo_baja", gr <= 0)): ec = e & c.to_numpy(); o[s] = {"mejores": r2(x.where(mej)[ec].mean(axis=1).mean()), "peores": r2(x.where(peo)[ec].mean(axis=1).mean())}
            dice(nom, "DUREZA", h, f"{a}-{b}", o)
    return res


def carteras(nom, D, S, epocas, h=20, cost=.6):
    c = D["c"]; fe = c.index; T = len(fe); rr = c.pct_change(fill_method=None).where(D["e"].notna()).clip(-.5, .8).fillna(0).to_numpy(); ok, op, K = D["ok"].to_numpy(), D["M"].notna().to_numpy(), S.where(D["ok"]).rank(axis=1, ascending=False, method="first").to_numpy(); ini = int(np.searchsorted(fe, epocas[0][0])); R = np.random.default_rng(5)
    def corre(m, sigue, menos=0):
        out, rot = np.zeros((h, T)), []
        for a0 in range(h):
            ten = {}
            for t in range(ini, T - 1):
                costo = 0
                if (t - ini) % h == a0 or t == ini:
                    k = K[t - 1]; hay = np.flatnonzero(np.isfinite(k)); n = len(hay); mm, ss = (n - menos, n - menos) if m is None else (m, sigue)
                    if n >= 12: orden = hay[np.argsort(k[hay])]; q = [j for j in ten if np.isfinite(k[j]) and k[j] <= ss]; nue = (sorted(q, key=lambda j: k[j]) + [j for j in orden if j not in ten and op[t, j]])[:mm]; cam = sum(abs((1 / len(nue) if j in nue else 0) - ten.get(j, 0)) for j in set(nue) | set(ten)); ten = {j: 1 / len(nue) for j in nue}; costo = cam * cost / 100; rot.append(cam / 2)
                out[a0, t + 1] = sum(w * rr[t + 1, j] for j, w in ten.items()) - costo
        return pd.Series(out.mean(0) * 100, fe), np.mean(rot) * 100
    base, rb = corre(None, None, 0)
    for n_, (m, s, me) in {"A 5 mejores": (5, 12, 0), "B calma, 10 papeles": (10, 20, 0), "C sin los 5 peores": (None, None, 5)}.items():
        x, ro = corre(m, s, me); d = x - base; o = {"rota_pct": r2(ro), "rota_grupo_pct": r2(rb)}; si = []
        for a, b in epocas: z = d[(fe > max(a, fe[ini])) & (fe < b)]; M = z.groupby(z.index.str[:7]).sum().to_numpy(); q = np.percentile(M[R.integers(0, len(M), (5000, len(M)))].mean(1) * 12, [2.5, 97.5]); y = z.groupby(z.index.str[:4]).sum(); o[f"{a}-{b}"] = {"ventaja_anual": r2(M.mean() * 12), "rango95": [r2(u) for u in q], "a_favor": f"{int((y > 0).sum())} de {len(y)}", "por_anio": {i: r2(u) for i, u in y.items()}}; si.append(q[0] > 0)
        dice(nom, "CARTERA", n_, {**o, "SIRVE": bool(all(si))})


def simple_regla(F):
    """promedio de puestos de las cuatro vueltas (las que haya ese día para ese papel)"""
    q = [(s * F[k].rank(axis=1, pct=True)).stack(future_stack=True) for k, s in (("vuelta contra el sector 5", 1), ("subio 5", -1), ("subio 20", -1), ("atraso 5 contra lideres", 1)) if k in F]
    u = [x + 1 if x.max() <= 0 else x for x in q]; return pd.concat(u, axis=1).mean(axis=1).unstack()


def juzgar(nom, D, F, epocas, y0, cart=True):
    S = puntaje(D, F, 20, y0); r = medir(f"{nom} MODELO", D, S, epocas); medir(f"{nom} REGLA SIMPLE", D, simple_regla(F), epocas, dureza=False)
    if cart: carteras(f"{nom} MODELO", D, S, epocas); carteras(f"{nom} REGLA SIMPLE", D, simple_regla(F), epocas)
    return S, r


def main():
    from mesa.datos import gratis as G
    xs = {str(x["symbol"]).upper() for x in G._S.get("https://data912.com/live/arg_stocks", timeout=30).json()}; xs = sorted({t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"}); baja = lambda t: [x for x in G.yahoo_ohlcv(t, "max") if x["c"] > 0]
    with ThreadPoolExecutor(6) as e: loc = {t: v for t, v in zip(xs, e.map(lambda t: baja(t + ".BA"), xs)) if len(v) > 400}; ny = {t: v for t, v in zip(V.ADR, e.map(lambda t: baja(V.ADR[t]), V.ADR)) if len(v) > 400}
    a, b = ({x["fecha"]: x["c"] for x in y} for y in (loc["GGAL"], ny["GGAL"])); dol = {f: a[f] / b[f] for f in a if f in b}; abre = set(a)
    for t, s in (("APBR", "PBR"), ("TS", "TS")): loc[t + "_NY"] = [{"fecha": x["fecha"], **{k: x[k] * dol[x["fecha"]] for k in "ohlc"}, "v": x["v"] * 3.} for x in baja(s) if x["fecha"] in dol and x["fecha"] < "2019"]
    cu = pd.Series([x["fecha"] for v in loc.values() for x in v if x["v"] > 0]).value_counts(); fe = sorted(cu[cu >= 8].index); D = V.preparar(V.panel(loc, fe), 30); N = V.panel({t: v for t, v in ny.items() if t in loc}, fe)
    lr = lambda t: np.log(pd.Series({x["fecha"]: x["c"] for x in baja(t)}).sort_index()).diff().clip(-.3, .3); rp = pd.Series({x["fecha"]: float(x["valor"]) for x in G._json("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais") if x.get("valor")}).sort_index(); rp = np.log(rp.reindex(sorted(set(rp.index) | set(fe))).ffill().reindex(fe)).diff().clip(-.3, .3)
    fac = {"riesgo pais": rp, "petroleo": lr("CL=F"), "Brasil": lr("EWZ"), "S&P": lr("SPY"), "dolar": (D["r"]["GGAL"] - np.log(N["c"]["GGAL"] / N["c"]["GGAL"].shift())).clip(-.2, .2)}; F = {**V.pistas(D, N), **P2.nuevas(D, fac)}; ep = (("2006", "2019"), ("2019", "2027"))
    dice("DATOS", {"papeles": len(loc), "pistas": len(F), "en_el_grupo": {k: int(v) for k, v in D["ok"].sum(axis=1).groupby(pd.Index(fe).str[:4]).median().items()}})
    medir("ARG AL REVES aprende 2019-2026", D, puntaje(D, F, 20, 0, reves=((2019, 2027), (2006, 2019))), (("2006", "2019"), ("2006", "2013"), ("2013", "2019")), 20, False)
    medir("ARG aprende 2006-2013", D, puntaje(D, F, 20, 0, reves=((2006, 2014), (2014, 2019))), (("2014", "2019"),), 20, False); medir("ARG aprende 2001-2018 de una vez", D, puntaje(D, F, 20, 0, reves=((2001, 2019), (2019, 2027))), (("2019", "2027"),), 20, False)
    medir("ARG REGLA SIMPLE", D, simple_regla(F), (("2003", "2006"), ("2006", "2010"), ("2010", "2014"), ("2014", "2018"), ("2018", "2022"), ("2022", "2027"), ("2003", "2027")), 20)
    S = puntaje(D, F, 20, 2006)
    medir("ARG mezclado", D, puntaje(D, F, 20, 2006, True), ep, 20, False); sin = [t for t in D["c"].columns if not t.endswith("_NY")]; medir("ARG sin APBR ni TS", {k: (v[sin] if isinstance(v, pd.DataFrame) else v) for k, v in D.items()}, S[sin], ep, 20, False)
    ok = 0
    for nom, ts, suf, g in (("CHILE", P2.CL, ".SN", 30), ("MEXICO", P2.MX, ".MX", 35), ("TURQUIA", TR, ".IS", 50), ("POLONIA", PO, ".WA", 45)):
        try: Dx = P2.mercado(G, ts, suf, g); dice(nom, "DATOS", {"papeles": Dx["c"].shape[1], "desde": Dx["c"].index[0]}); _, q = juzgar(nom, Dx, {**V.pistas(Dx), **P2.nuevas(Dx, {"petroleo": fac["petroleo"], "S&P": fac["S&P"]}, False)}, (("2010", "2019"), ("2019", "2027"), ("2010", "2027")), 2010, False); ok += (q["2010"]["diferencia"][1] or 0) >= 2.5
        except Exception as ex: dice(nom, "ERROR", type(ex).__name__, str(ex)[:150])
    dice("VARA PAISES", {"pasan": int(ok), "GENERAL": ok >= 3})


def _nulo(seed):
    R = np.random.default_rng(seed); fe = [str(x)[:10] for x in pd.bdate_range("2001-01-01", "2026-12-30")]; T, n = len(fe), 32; tk = list(P2.SECT)[:n]; a = R.normal(0, .022, (T, n)); v = np.exp(R.normal(0, .5, (T, n)) + 12 + 12 * np.abs(a)); c = 100 * np.exp((a + R.normal(.0005, .015, (T, 1))).cumsum(0)); f = lambda x: pd.DataFrame(x, fe, tk)
    D = V.preparar({"o": f(c), "c": f(c), "h": f(c * 1.005), "l": f(c * .995), "v": f(v / c)}, 30); F = {**V.pistas(D), **P2.nuevas(D, {"S&P": pd.Series(R.normal(0, .01, T), fe)})}; x = P2.simple(D, 20)[0]; out = []; ii = np.array(fe)
    for S in (puntaje(D, F, 20, 2006), simple_regla(F)):
        S = S.where(D["ok"]); k = S.rank(axis=1, ascending=False, method="first"); N = S.notna().sum(axis=1); A, B = x.where(k.le(5)).mean(axis=1), x.where(k.gt(N - 5, axis=0) & k.notna()).mean(axis=1)
        for a_, b_ in (("2006", "2019"), ("2019", "2027")): m = (ii >= a_) & (ii < b_); q = [V.nw(y[m], L) for y in (A, B, A - B) for L in (20, 60)]; out.append([q[1][0], q[3][0], q[5][0], q[4][1], q[1][1], q[3][1], q[5][1]])
    return out


def nulo(n=40):
    from multiprocessing import Pool
    with Pool(4) as p: r = np.array(p.map(_nulo, range(100, 100 + n)))
    for i, k in enumerate(("modelo 2006-2018", "modelo 2019-2026", "regla simple 2006-2018", "regla simple 2019-2026")):
        z = r[:, i]; dice("NULO", k, {"mercados": n, "diferencia_media": r2(z[:, 2].mean()), "dispersion": {"mejores": r2(z[:, 0].std()), "peores": r2(z[:, 1].std()), "diferencia": r2(z[:, 2].std())}, "dispersion_t_diferencia_corto": r2(z[:, 3].std()), "dispersion_t_largo": {"mejores": r2(z[:, 4].std()), "peores": r2(z[:, 5].std()), "diferencia": r2(z[:, 6].std())}, "max_diferencia": r2(np.abs(z[:, 2]).max())})


def inventado():
    R = np.random.default_rng(3); fe = [str(x)[:10] for x in pd.bdate_range("2001-01-01", "2026-12-30")]; T, n = len(fe), 32; tk = list(P2.SECT)[:n]
    for plan in (0, 1):
        a = R.normal(0, .022, (T, n)); v = np.exp(R.normal(0, .5, (T, n)) + 12 + 12 * np.abs(a))
        if plan:
            for t in range(21, T): a[t] -= .012 * a[t - 20:t].sum(0)
        c = 100 * np.exp((a + R.normal(.0005, .015, (T, 1))).cumsum(0)); f = lambda x: pd.DataFrame(x, fe, tk); D = V.preparar({"o": f(c), "c": f(c), "h": f(c * 1.005), "l": f(c * .995), "v": f(v / c)}, 30); juzgar(("AZAR", "PLANTADO")[plan], D, {**V.pistas(D), **P2.nuevas(D, {"S&P": pd.Series(R.normal(0, .01, T), fe)})}, (("2006", "2019"), ("2019", "2027")), 2006)


if __name__ == "__main__": nulo() if "--nulo" in sys.argv else inventado() if "--inventado" in sys.argv else main()
