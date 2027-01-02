"""2/1/2027 (Clau: «Y si elegís las mejores de acciones y CEDEARs»). ¿Comprar los papeles que mejor venían le gana al grupo? ¿Y las reglas andan mejor en esos papeles?
SOLO PRUEBA. NO mezclar en main. Yahoo y data912: sin IOL, sin IA, sin la base ni secretos. Escrito ANTES de mirar los resultados.

DATOS: acciones argentinas en dólares (igual que probar_peores_anios.py) y las empresas de los CEDEARs en Nueva York, desde 2000.
ELEGIR 10 PAPELES con los 6 años anteriores (nunca con lo que pasó después), de cuatro formas: los que más ganaron en 6 años, los que más ganaron en el último año, los de mejor ganancia por riesgo (Sharpe),
  y los de mejores «2 peores años» (la idea del paper, aplicada a papeles). Se compran en partes iguales y se mantienen todo el examen, sin reacomodar. 0,6% por punta.
CONTRA: el grupo entero comprado igual, mitad del grupo y mitad en dólares, y 2.000 sorteos de 10 papeles (en qué puesto queda de cada 100).
REGLAS: en los 10 que más ganaron en 6 años, una regla por papel elegida por los 2 peores años o por el promedio, contra simplemente mantener esos 10. Con el mínimo de operaciones del paper.
DIARIO DEL LUNES: los 10 que más subieron durante el examen. Es trampa y va solo para mostrar cuánto engaña.
VARA: una forma SIRVE si le gana al grupo con el rango 95% arriba de cero en exámenes de 1 año (20, 2007-2026) y también gana en los de 2 años (10), en acciones Y en CEDEARs. Son cuatro formas: una que pase raspando puede ser suerte.
INFORMA: 5 y 20 papeles; mitades 2007-2016 y 2017-2026.
LÍMITES: solo papeles que hoy existen o que hoy son CEDEAR: las listas de hoy ya incluyen a los que terminaron ganando, lo que favorece a elegir ganadores. Sin dividendos."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_peores_anios as Q
from probar_peores_anios import np, pd, r2, dice, mide, nota, reglas, armar
FORMAS = ("ganaron 6 años", "ganaron 1 año", "ganancia por riesgo", "mejores peores 2 años")
CO = .006


def rango(d, sem=1):
    d = np.asarray(d, float); b = d[np.random.default_rng(sem).integers(0, len(d), (10000, len(d)))].mean(1); return [r2(d.mean()), r2(np.percentile(b, 2.5)), r2(np.percentile(b, 97.5))]


def correr(nom, ser, miembros=None):
    c, r, ok = armar(ser); an = np.array([int(str(x)[:4]) for x in c.index]); rr = r.to_numpy(); hab = ok.shift(1).fillna(False).to_numpy(bool); S = reglas(c); nr = list(S); n = c.shape[1]; ib = nr.index("media 5>20")
    P = np.stack([s.astype(float).where(c.notna(), 0).shift(2).fillna(0).to_numpy() for s in S.values()], 2).astype("float32") * hab[:, :, None]; cam = np.abs(np.diff(P, axis=0, prepend=0)); X = P * rr[:, :, None] - cam * CO; G = np.random.default_rng(9)
    dice(nom, "DATOS", {"papeles": n, "hasta": str(c.index[-1]), "elegibles": {str(y): int((np.array([hab[an == q].mean(0) for q in range(y - 6, y)]).min(0) >= .8).sum()) for y in range(2007, 2027, 3)}}); res = {}
    for te in (1, 2):
        F, M, E = [], [], []
        for y in range(2007, 2028 - te, te):
            A = [an == q for q in range(y - 6, y)]; z = (an >= y) & (an < y + te); el = np.flatnonzero((np.array([hab[a].mean(0) for a in A]).min(0) >= .8) & hab[z][0] & (np.ones(n, bool) if miembros is None else np.array([t in miembros[y] for t in c.columns]))); a6 = (an >= y - 6) & (an < y)
            T = rr[a6][:, el]; ga = np.array([mide(rr[a][:, el])[0] for a in A]); pun = (mide(T)[0], ga[-1], T.mean(0) / np.maximum(T.std(0), 1e-9), np.sort(ga, 0)[:2].mean(0)); cu = np.cumprod(1 + rr[z][:, el], 0); cu = cu * (1 - CO); cu[-1] *= 1 - CO
            car = lambda i: mide(np.diff(np.r_[[1.], cu[:, i].mean(1)]) / np.r_[[1.], cu[:, i].mean(1)][:-1]); ga_ = lambda i: (cu[-1, i].mean() ** (1 / te) - 1) * 100
            f = {"tramo": y, "grupo": ga_(slice(None)), "mitad": (((cu[-1].mean() + 1) / 2) ** (1 / te) - 1) * 100}; m = {"grupo": car(slice(None))[1], "mitad": car(slice(None))[1] / 2}
            sor = np.array([cu[-1, G.permutation(len(el))[:10]].mean() for _ in range(2000)])
            for k, p in zip(FORMAS, pun):
                o = np.argsort(-p)
                for q in (5, 10, 20): f[f"{k}|{q}"] = ga_(o[:q])
                m[k] = car(o[:10])[1]; f["puesto|" + k] = (sor < cu[-1, o[:10]].mean()).mean() * 100
            f["diario del lunes"] = ga_(np.argsort(-cu[-1])[:10]); E.append(f); M.append(m)
            o = np.argsort(-pun[0])[:10]; w = {"peores2": [], "promedio": []}
            for j in el[o]:
                N = []
                piso = cam[a6, j, ib].sum() / 2 / 6 / 4
                for a in A: g_, d_ = mide(X[a, j]); N.append(nota(g_, d_) * np.minimum(1, cam[a, j].sum(0) / 2 / max(piso, 1e-9)))
                N = np.array(N); w["peores2"].append(np.sort(N, 0)[:2].mean(0).argmax()); w["promedio"].append(N.mean(0).argmax())
            for k, v in w.items(): e = np.cumprod(1 + X[z][:, el[o], v], 0).mean(1); f["regla " + k] = (e[-1] ** (1 / te) - 1) * 100; m["regla " + k] = mide(np.diff(np.r_[[1.], e]) / np.r_[[1.], e][:-1])[1]
        D = pd.DataFrame(E).set_index("tramo"); M = pd.DataFrame(M); t = f"{nom} | {te} año" + "s" * (te > 1)
        for k in ("grupo", "mitad"): dice(t, k, {"gana": r2(D[k].mean()), "cae": r2(M[k].mean())})
        for k in FORMAS:
            d = D[f"{k}|10"] - D["grupo"]; h = D.index < 2017
            dice(t, k, {"gana": r2(D[f"{k}|10"].mean()), "cae": r2(M[k].mean()), "contra_grupo": rango(d), "contra_mitad": rango(D[f"{k}|10"] - D["mitad"]), "tramos_a_favor": f"{int((d > 0).sum())}/{len(d)}", "puesto_entre_sorteos": r2(D["puesto|" + k].mean(), 0), "con_5": rango(D[f"{k}|5"] - D["grupo"]), "con_20": rango(D[f"{k}|20"] - D["grupo"]), "2007-16": r2(d[h].mean()), "2017-26": r2(d[~h].mean())}); res[(te, k)] = rango(d)
        for k in ("regla peores2", "regla promedio"): dice(t, k, "en los 10 que mas ganaron 6 años", {"gana": r2(D[k].mean()), "cae": r2(M[k].mean()), "contra_mantenerlos": rango(D[k] - D[FORMAS[0] + "|10"]), "contra_mitad": rango(D[k] - D["mitad"])})
        dice(t, "diario del lunes (trampa)", r2(D["diario del lunes"].mean())); dice(t, "por tramo", {str(i): {"grupo": r2(D.loc[i, "grupo"], 1), **{k: r2(D.loc[i, k + "|10"], 1) for k in FORMAS}} for i in D.index})
    return {k: bool(res[(1, k)][1] > 0 and res[(2, k)][0] > 0) for k in FORMAS}


def main():
    from mesa.datos import gratis as G
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.posiciones import APALANCADOS
    from mesa.agentes.fundamentos import NO_EMPRESA
    lista = lambda u: {str(x["symbol"]).upper() for x in G._S.get(f"https://data912.com/live/{u}", timeout=30).json()}; baja = lambda t: {x["fecha"]: x["c"] for x in G.yahoo_ohlcv(t, "max") if x["c"] > 0 and "2000" <= x["fecha"] < "2027"}
    def todos(xs, suf=""):
        with ThreadPoolExecutor(6) as e: return {t: v for t, v in zip(xs, e.map(lambda t: baja(t.replace(".", "-") + suf), xs)) if len(v) > 400}
    xs = lista("arg_stocks"); xs = sorted({t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"}); loc = todos(xs, ".BA"); ny = baja("GGAL"); dol = pd.Series({f: loc["GGAL"][f] / ny[f] * 10 for f in loc["GGAL"] if f in ny}).sort_index(); dol = dol.where((dol / dol.rolling(11, center=True, min_periods=3).median()).between(.8, 1.25)).ffill()
    a = correr("ARGENTINAS", {t: (pd.Series(v) / dol).dropna() for t, v in loc.items()})
    ys = lista("arg_cedears"); ys = sorted({t for t in ys if t.isalpha() and not (t[-1] in "DCB" and t[:-1] in ys)} - COBERTURAS - APALANCADOS - NO_EMPRESA); b = correr("CEDEARS", {t: pd.Series(v) for t, v in todos(ys).items()})
    dice("VARA", {k: {"argentinas": a[k], "cedears": b[k], "SIRVE": a[k] and b[k]} for k in FORMAS})


def inventado():
    """azar: nada tiene que ganar. Plantado: cada papel tiene su propia tendencia fija y elegir el pasado tiene que servir"""
    R = np.random.default_rng(4); fe = [str(x)[:10] for x in pd.bdate_range("2000-01-01", "2026-12-30")]; T, n = len(fe), 50
    for pl in (0, 1): x = R.normal(.0003, .012, (T, 1)) + R.normal(0, .022, (T, n)) + pl * R.normal(0, .0005, (1, n)); dice(correr(("AZAR", "PLANTADO")[pl], {f"P{i}": pd.Series(100 * np.exp(np.cumsum(x[:, i])), fe) for i in range(n)}))


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
