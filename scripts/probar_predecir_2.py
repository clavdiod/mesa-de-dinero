"""1/1/2027 (Clau: "que sigas buscando formas de predecir"). Tercera parte de probar_volumen_corto.py. SOLO PRUEBA. NO mezclar en main. Yahoo, data912 y argentinadatos: sin IOL, sin IA, sin la base.
Escrito ANTES de mirar; no se ajusta. Todo con ganancia simple, entrando al cierre SIGUIENTE, contra el promedio del grupo (las 30 más operadas).

A) ¿EL DESPEGUE SIN VOLUMEN ES GENERAL? La regla tal cual (subió 8% o más que el grupo en 5 ruedas, volumen de la semana igual o menor al normal) en mercados que nunca se miraron: Brasil, México y Chile, 2003-2026.
   PASA si a 10 ruedas el rango 99% queda bajo cero en Brasil (el de más papeles) y el promedio es negativo en los otros dos.
B) PISTAS NUEVAS (18), a 5, 10 y 20 ruedas. Escuela hasta 2018, t de 3,5 o más; examen 2019-2026, mismo signo y t de 2,5 o más = PREDICE. COBRA si el lado comprado gana más de 1,2 con t de 2.
   vuelta contra el sector; sector fuerte 5 y 20; mismo mes en años pasados; mayor suba diaria de 20; nerviosismo; lejos del máximo del año; momentum 12-1; cuánto amplifica al mercado x lo que hizo el mercado;
   lo que le toca por riesgo país, petróleo, Brasil, S&P y dólar (sensibilidad de 250 ruedas x lo que hizo el factor en 5) menos lo que ya se movió; tamaño; facilidad para moverlo; despegue por falta de volumen.
C) CALENDARIO del mercado entero (índice de ADR en dólares): día de la semana, cambio de mes, víspera de feriado local, mes del año. Vara: t de 3 en la escuela y de 2 en el examen, mismo signo.
D) ¿SE PUEDE COBRAR? CARTERA. Árboles con las pistas de las tres partes, reentrenados cada año solo con el pasado, blanco a 10 y a 20 ruedas. Cada 10 (20) ruedas se tienen los 5 mejores; el que ya está sigue mientras
   esté entre los 12 primeros; 0,6% por cada compra y cada venta. Contra tener el grupo entero (sin costo). Promedio de todos los días posibles de arranque. Testigo: blancos mezclados. 2019-2026.
   SIRVE si la ventaja anual neta tiene el rango 95% sobre cero y es positiva en 6 de 8 años. Se informa también con costo cero, con las 10 más operadas solas, y los 5 PEORES (para saber qué no comprar).
   La misma máquina en Brasil (sin los factores argentinos), como segundo examen.
Límites: solo papeles que hoy existen (en Brasil pesa más); el período 2019-2026 argentino ya se miró en las dos partes anteriores, por eso importa el examen de afuera."""
import json, os, sys, warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import probar_goma as GO
import probar_volumen_corto as V
r2, dice, CORTE = V.r2, V.dice, V.CORTE
SEC = {"banco": "GGAL BMA BBAR SUPV BHIP VALO BYMA BPAT", "energia": "PAMP CEPU EDN TRAN TGSU2 TGNO4 METR CGPA2 ECOG GBAN CAPX DGCU2 DGCE AUSO", "petroleo": "YPFD CAPX CARC", "material": "ALUA TXAR LOMA HARG FERR", "campo": "CRES AGRO MORI SAMI SEMI LEDE MOLI MOLA INAG PATA INVJ", "inmueble": "IRSA IRCP CTIO RAGH CADO GCDI DYCA", "telecom": "TECO2 CVH GCLA", "industria": "MIRG COME BOLT LONG RIGO FIPL GAMI GRIM ROSE CELU INTR DOME"}
SECT = {t: k for k, v in SEC.items() for t in v.split()}
BR = "PETR4 PETR3 VALE3 ITUB4 BBDC4 BBDC3 BBAS3 ABEV3 ITSA4 B3SA3 WEGE3 RENT3 SUZB3 GGBR4 GOAU4 CSNA3 USIM5 CMIG4 CPLE6 CPFE3 EGIE3 ENGI11 EQTL3 TAEE11 SBSP3 CSMG3 SAPR11 LREN3 MGLU3 RADL3 HYPE3 BRFS3 MRFG3 BEEF3 JBSS3 CYRE3 MRVE3 EZTC3 EVEN3 GFSA3 TCSA3 JHSF3 DIRR3 MULT3 IGTI11 TOTS3 VIVT3 TIMS3 OIBR3 CCRO3 ECOR3 RAIL3 GOLL4 AZUL4 EMBR3 POMO4 RAPT4 TUPY3 LEVE3 FESA4 UNIP6 BRKM5 KLBN11 KLBN4 DXCO3 UGPA3 VBBR3 CSAN3 SLCE3 SMTO3 AGRO3 ODPV3 FLRY3 QUAL3 YDUQ3 COGN3 PSSA3 BRSR6 ABCB4 SANB11 BPAC11 GRND3 ALPA4 GUAR3 VULC3 PRIO3 CIEL3 LIGT3 LOGN3 STBP3 KEPL3 MYPK3 FRAS3 ROMI3".split()
MX = "AMXB WALMEX GFNORTEO FEMSAUBD GMEXICOB CEMEXCPO BIMBOA TLEVISACPO KIMBERA ALFAA ASURB GAPB OMAB GRUMAB ORBIA PINFRA GCARSOA1 GFINBURO PE&OLES AC ALSEA LABB MEGACPO GENTERA BOLSAA CHDRAUIB LIVEPOLC-1 SORIANAB ICHB SIMECB HERDEZ VESTA CUERVO VOLARA LACOMERUBC RA BBAJIOO GCC ELEKTRA AXTELCPO KUOB CYDSASAA".split()
CL = "SQM-B FALABELLA CENCOSUD COPEC CMPC BSANTANDER CHILE BCI ENELCHILE ENELAM COLBUN AGUAS-A CCU ANDINA-B PARAUCO RIPLEY CAP LTM ENTEL SONDA VAPORES ITAUCL ECL CONCHATORO IAM SMU MALLPLAZA CENCOMALLS SALFACORP FORUS BESALCO HITES ILC ORO-BLANCO SECURITY".split()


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


def lados(w, x, m, h):
    w = w.where(x.notna())[m]; x = x[m]; a, b = w.clip(lower=0), (-w).clip(lower=0); W = lambda y: (y * x).sum(axis=1) / y.sum(axis=1).replace(0, np.nan); o = {}
    for k, y in (("junto", (w * x).sum(axis=1) / w.abs().sum(axis=1).replace(0, np.nan)), ("compra", W(a)), ("vende", W(b))): g, t, _ = V.nw(y, h); o[k] = [r2(g), r2(t)]
    return o


def examinar(nom, D, F):
    fe = D["c"].index; esc, exa = (fe < CORTE) & (fe >= "2001"), fe >= CORTE; X = {h: simple(D, h)[0] for h in (5, 10, 20)}
    for k, x in F.items():
        w = V.pesos(x, k)
        for h in X:
            a, b = lados(w, X[h], esc, h), lados(w, X[h], exa, h); ta, tb = a["junto"][1], b["junto"][1]; p = bool(ta and tb and abs(ta) >= 3.5 and np.sign(ta) == np.sign(tb) and abs(tb) >= 2.5); lc = "compra" if ta and ta > 0 else "vende"
            dice(nom, "PISTA", k, h, {"escuela": a, "examen": b, "PREDICE": p, "COBRA": bool(p and b[lc][0] > V.COM and b[lc][1] >= 2)})


def cartera(nom, D, F, sembrado=7):
    from sklearn.ensemble import HistGradientBoostingRegressor as HR
    X = pd.DataFrame({k: (x if k.endswith("*") else x.rank(axis=1, pct=True)).stack(future_stack=True) for k, x in F.items()}).astype("float32"); X = X[D["ok"].stack(future_stack=True).reindex(X.index)]; fe = D["c"].index; pos = {f: i for i, f in enumerate(fe)}; dia = X.index.get_level_values(0); di = np.array([pos[f] for f in dia]); an = dia.str[:4].astype(int); R = np.random.default_rng(sembrado)
    c = D["c"]; rr = c.pct_change(fill_method=None).where(D["e"].notna()).clip(-.5, .8).fillna(0).to_numpy(); ok = D["ok"].to_numpy(); op = D["M"].notna().to_numpy(); ini = int(np.searchsorted(fe, CORTE)); T = len(fe); pu = D["med"].where(D["ok"]).rank(axis=1, ascending=False).to_numpy()
    for h in (10, 20):
        bl = simple(D, h)[0].rank(axis=1, pct=True).stack(future_stack=True).reindex(X.index).to_numpy()
        for q in ("verdadero", "mezclado"):
            Y = bl.copy(); z = np.isfinite(Y); p = np.full(len(X), np.nan)
            if q == "mezclado": Y[z] = R.permutation(Y[z])
            for y in range(2019, 2027):
                te = an == y; tr = (di < di[te].min() - h - 3) & z; p[te] = HR(max_iter=200, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=300, l2_regularization=5., random_state=1).fit(X[tr], Y[tr]).predict(X[te])
            P = pd.Series(p, index=X.index).unstack().reindex(index=fe, columns=c.columns).to_numpy(); xs = simple(D, h)[0]; w = pd.DataFrame(P, fe, c.columns); k = w.rank(axis=1, ascending=False); n = w.notna().sum(axis=1)
            if q == "verdadero":
                for l, s in (("5 mejores", k.le(5)), ("5 peores", k.gt(n - 5, axis=0) & w.notna())): y_ = xs.where(s)[fe >= CORTE].mean(axis=1); a, t, _ = V.nw(y_, h); dice(nom, "SEÑAL", h, l, {"contra_grupo_sin_comision": r2(a), "t": r2(t), "por_anio": {y: r2(v) for y, v in y_.groupby(y_.index.str[:4]).mean().items()}})
            for var, tope, cost in (("todas", 99, .6), ("todas sin costo", 99, 0.), ("10 lideres", 10, .6)):
                if q == "mezclado" and var != "todas": continue
                dif = np.zeros((h, T)); rota = []
                for a0 in range(h):
                    ten = {}; val = 1.; 
                    for t in range(ini, T - 1):
                        # las decisiones del cierre t-1 se ejecutan al cierre t; el rendimiento corre desde t+1
                        if (t - ini) % h == a0 or t == ini:
                            sc = np.where(ok[t - 1] & (pu[t - 1] <= tope), P[t - 1], np.nan); orden = [j for j in np.argsort(-sc) if np.isfinite(sc[j])]; m = 5 if tope > 20 else 3; sigue = [j for j in ten if j in orden[:12 if tope > 20 else 5]]
                            nue = (sigue + [j for j in orden if j not in sigue and op[t, j]])[:m]
                            if nue: cam = sum(abs((1 / len(nue) if j in nue else 0) - ten.get(j, 0)) for j in set(nue) | set(ten)); ten = {j: 1 / len(nue) for j in nue}; rota.append(cam / 2); costo = cam * cost / 100
                            else: costo = 0
                        else: costo = 0
                        ca = sum(p_ * rr[t + 1, j] for j, p_ in ten.items()); dif[a0, t + 1] = ca - costo - rr[t + 1][ok[t]].mean()
                x = pd.Series(dif.mean(0)[ini + 1:] * 100, fe[ini + 1:]); mes = x.groupby(x.index.str[:7]).sum(); B = R.integers(0, len(mes), (5000, len(mes))); b = mes.to_numpy()[B].mean(1) * 12
                an_ = x.groupby(x.index.str[:4]).sum(); dice(nom, "CARTERA", h, q, var, {"ventaja_anual_neta": r2(mes.mean() * 12), "rango95": [r2(u) for u in np.percentile(b, [2.5, 97.5])], "por_anio": {y: r2(u) for y, u in an_.items()}, "anios_a_favor": int((an_ > 0).sum()), "rota_por_vez_pct": r2(np.mean(rota) * 100), "SIRVE": bool(np.percentile(b, 2.5) > 0 and (an_ > 0).sum() >= 6)})


def calendario(A, fe_local):
    g = A["g"] * 100; f = pd.to_datetime(g.index); loc = set(fe_local); d = pd.Series(f.to_period("M").astype(str), g.index); prim = d.ne(d.shift()).cumsum(); k = d.groupby(prim).cumcount(); u = d.groupby(prim).cumcount(ascending=False); H = {n: f.weekday == i for i, n in enumerate(("lunes", "martes", "miercoles", "jueves", "viernes"))}
    H["cambio de mes (ultima y 3 primeras)"] = ((k < 3) | (u == 0)).to_numpy(); H["NY opera y aca es feriado"] = np.array([x not in loc for x in g.index]); H["vispera de feriado local"] = np.r_[H["NY opera y aca es feriado"][1:], False] & ~H["NY opera y aca es feriado"]
    for m in range(1, 13): H[f"mes {m}"] = f.month == m
    for n, s in H.items():
        o = {}
        for e, m in (("escuela", (g.index < CORTE) & (g.index >= "2001")), ("examen", g.index >= CORTE)): y = (g - g[m].mean()).where(s & m).dropna(); o[e] = [r2(y.mean()), r2(y.mean() / (y.std() / len(y) ** .5)), len(y)] if len(y) > 20 else [None, None, len(y)]
        a, b = o["escuela"], o["examen"]; dice("CALENDARIO", n, {**o, "pasa": bool(a[1] and b[1] and abs(a[1]) >= 3 and abs(b[1]) >= 2 and a[1] * b[1] > 0)})


def mercado(G, ts, suf, n):
    with ThreadPoolExecutor(8) as ex: s = {t: v for t, v in zip(ts, ex.map(lambda t: [x for x in G.yahoo_ohlcv(t + suf, "max") if x["c"] > 0 and x["fecha"] >= "2002"], ts)) if len(v) > 400}
    cu = pd.Series([x["fecha"] for v in s.values() for x in v if x["v"] > 0]).value_counts(); fe = sorted(cu[cu >= max(5, len(s) * .25)].index); D = V.preparar(V.panel(s, fe), n); return D


def fuera(nom, D):
    dice(nom, "DATOS", {"papeles": D["c"].shape[1], "desde": D["c"].index[0], "en_el_grupo": r2(D["ok"].sum(axis=1).median())})
    for (k, h), o in GO.medir(D).items():
        if k in ("+8%", "+8% sin volumen", "+8% con volumen", "-8% con volumen", "-8%", "cualquier dia"): dice(nom, k, h, o)


def main():
    from mesa.datos import gratis as G
    gu = {}; V.examinar = lambda n, D, F, A=None, FA=None: gu.update(D=D, F=F, A=A); V.modelo = V.mercado = lambda *a: None; V.main(); D, F, A = gu["D"], gu["F"], gu["A"]
    lr = lambda t: np.log(pd.Series({x["fecha"]: x["c"] for x in G.yahoo_ohlcv(t, "max") if x["c"] > 0}).sort_index()).diff().clip(-.3, .3); rp = pd.Series({x["fecha"]: float(x["valor"]) for x in G._json("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais") if x.get("valor")}).sort_index(); fe = D["c"].index
    rp = np.log(rp.reindex(sorted(set(rp.index) | set(fe))).ffill().reindex(fe)).diff().clip(-.3, .3); ga, gn = D["r"]["GGAL"], A["r"]["GGAL"].reindex(fe); fac = {"riesgo pais": rp, "petroleo": lr("CL=F"), "Brasil": lr("EWZ"), "S&P": lr("SPY"), "dolar": (ga - gn).clip(-.2, .2)}
    N = nuevas(D, fac); dice("FACTORES", {k: [x.dropna().index[0], int(x.notna().sum())] for k, x in fac.items()}); examinar("ARG", D, N); calendario(A, fe)
    br = mercado(G, BR, ".SA", 60); fuera("BRASIL", br); fuera("MEXICO", mercado(G, MX, ".MX", 40)); fuera("CHILE", mercado(G, CL, ".SN", 35))
    cartera("ARG", D, {**F, **N}); cartera("BRASIL", br, {**V.pistas(br), **nuevas(br, {"petroleo": fac["petroleo"], "S&P": fac["S&P"]}, False)})


def inventado():
    R = np.random.default_rng(3); fe = [str(x)[:10] for x in pd.bdate_range("2008-01-01", "2026-12-30")]; T, n = len(fe), 34; tk = (list(SECT)[:n])
    for plan in (0, 1):
        a = R.normal(0, .022, (T, n)); v = np.exp(R.normal(0, .5, (T, n)) + 12 + 12 * np.abs(a))
        if plan:
            for t in range(6, T): a[t] -= .03 * a[t - 6:t - 1].sum(0)
        c = 100 * np.exp((a + R.normal(.0005, .015, (T, 1))).cumsum(0)); f = lambda x: pd.DataFrame(x, fe, tk); D = V.preparar({"o": f(c), "c": f(c), "h": f(c * 1.005), "l": f(c * .995), "v": f(v / c)}, 30); N = nuevas(D, {"S&P": pd.Series(R.normal(0, .01, T), fe)}); nom = ("AZAR", "PLANTADO")[plan]; examinar(nom, D, N); cartera(nom, D, {**V.pistas(D), **N})
    calendario({"g": pd.Series(R.normal(0, .02, T), fe)}, [f for i, f in enumerate(fe) if i % 40])


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
