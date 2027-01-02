"""2/1/2027 (Clau, por un tweet de @fff_tt3 sobre TradeGrad, arXiv 2610.03128: «Hacelo con acc argentinas»). ¿Conviene elegir una regla por sus PEORES años en vez de por el promedio?
SOLO PRUEBA. NO mezclar en main. Yahoo y data912: sin IOL, sin IA, sin la base de la mesa ni secretos.

Escrito ANTES de mirar los datos argentinos (en el S&P desde 1928 ya había dado que no).
DATOS: acciones argentinas de Yahoo (.BA) desde 2000, en dólares (GGAL en Buenos Aires contra su ADR x10). Saltos de más de 65% en un día se borran y la serie se encadena (divisiones mal cargadas).
REGLAS: cruces de medias, subir en N ruedas y comprar caídas; adentro o afuera, sin vender en corto (acá no se puede). Se decide al cierre y se opera al cierre siguiente. La plata afuera queda en dólares sin interés.
ELEGIR: se miran 6 años y se usa la elegida los 2 siguientes (examen 2007-08 a 2025-26, 10 tramos). Formas de elegir, con la nota del paper (ganancia y peor caída) salvo aclaración:
  peores2 (promedio de los 2 peores años, lo del paper), promedio (de los 6 años), junto (los 6 años de corrido), sharpe, peores2_gan y promedio_gan (lo mismo mirando solo la ganancia anual).
  Comparación sin elegir: todas las reglas por igual, mantener, y mitad en acciones y mitad en dólares.
MINIMO DE OPERACIONES (agregado después de probar con precios inventados y ANTES de ver un dato real: sin esto, elegir por los peores años premiaba no operar): como el paper, la nota para elegir se
  multiplica por min(1, operaciones por año / piso), con piso = un cuarto de las que hace la regla inicial del paper (media 5>20) en esos 6 años. La nota del examen va sin ese ajuste, también como el paper.
DOS NIVELES: A) una sola regla para todo el grupo de acciones; B) una regla para cada acción.
COSTO: 0,6% por punta (decide) y 0,1% por punta (el del paper, informa).
VARA: peores2 SIRVE si, con 0,6% por punta y en los DOS niveles, contra promedio: o gana más (rango 95% arriba de cero), o cae menos (rango 95% a favor) sin resignar más de 1 punto por año; y además su nota no queda debajo de «mitad».
  Rango: remuestreo de tramos (todas las acciones de un tramo van juntas).
INFORMA: exámenes de 1 año (20 tramos), por época, y la nota con referencias argentinas (peor caída 30% en vez de 15%), porque con la del paper casi todo puede quedar cerca de cero.
LÍMITES: solo papeles que hoy existen (faltan las que quebraron), sin dividendos, pocas acciones antes de 2010."""
import os, sys, json, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
r2 = lambda x, n=2: None if x is None or not np.isfinite(x) else round(float(x), n)
dice = lambda *a: print(*[json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else x for x in a], flush=True)


def nota(a, m, ref=15.):
    return 100 * np.sqrt(1 / (1 + np.exp(-.11 * (a - 20))) / (1 + np.exp(.22 * (m - ref))))


def mide(x):
    """x (dias, k) retornos -> ganancia anual %, peor caida % (como positivo)"""
    e = np.cumprod(1 + x, axis=0); a = (np.maximum(e[-1], 1e-9) ** (245 / len(x)) - 1) * 100
    return a, (1 - e / np.maximum(np.maximum.accumulate(e, axis=0), 1)).max(axis=0) * 100


def reglas(c):
    """c: precios (fechas x papeles) -> {nombre: 1 adentro, 0 afuera}"""
    o = {}; m = {n: c.rolling(n, min_periods=n).mean() for n in (1, 5, 10, 20, 50, 100, 150, 200, 250)}
    for f in (1, 5, 10, 20, 50):
        for s in (20, 50, 100, 150, 200, 250):
            if f < s: o[f"media {f}>{s}"] = m[f] > m[s]
    for s in (20, 50, 100, 200, 250): o[f"subio en {s}"] = c > c.shift(s)
    for s in (2, 5, 10, 20):
        for l in (.05, .10, .15):
            for h in (5, 20): o[f"cayo {l:.0%} en {s}, {h} ruedas"] = (c / c.shift(s) - 1 < -l).astype(float).rolling(h, min_periods=1).max() > 0
    return o


def armar(ser):
    """ser {papel: serie de cierre en dolares} -> retornos limpios, habilitado"""
    C = pd.DataFrame(ser).sort_index(); n = C.notna().sum(axis=1); C = C[n >= 5]; hay = C.notna(); C = C.ffill(limit=10)
    r = C.pct_change(fill_method=None); r = r.where((1 + r > 1 / 1.65) & (1 + r < 1.65)); c = (1 + r.fillna(0)).cumprod().where(C.notna())
    return c, r.fillna(0), (hay.rolling(60, min_periods=60).sum() >= 45) & C.notna()


def elegir(N, G, tr, ref, gt):
    """N (anios,k) notas ya ajustadas; G (anios,k) ganancias; tr (dias,k) retornos del tramo; gt (k) ajuste de los 6 anios"""
    a, m = mide(tr); sd = tr.std(0); sh = np.where(sd > 0, tr.mean(0) / np.where(sd > 0, sd, 1), -9)
    return {"peores2": np.sort(N, 0)[:2].mean(0).argmax(), "promedio": N.mean(0).argmax(), "junto": (nota(a, m, ref) * gt).argmax(), "sharpe": sh.argmax(),
            "peores2_gan": np.sort(G, 0)[:2].mean(0).argmax(), "promedio_gan": G.mean(0).argmax()}


def examen(X, H, an, y0, te, ref, nom, W):
    """X (dias,k) retornos netos de cada regla; H (dias) mantener; an anio de cada dia"""
    N, G = [], []; e6 = (an >= y0) & (an < y0 + 6); piso = W[e6][:, nom_r.index("media 5>20")].sum() / 2 / 6 / 4; gate = lambda w, k: np.minimum(1, w.sum(0) / 2 / k / max(piso, 1e-9))
    for y in range(y0, y0 + 6): a, m = mide(X[an == y]); N.append(nota(a, m, ref) * gate(W[an == y], 1)); G.append(a)
    q = elegir(np.array(N), np.array(G), X[e6], ref, gate(W[e6], 6)); z = (an >= y0 + 6) & (an < y0 + 6 + te); E = X[z]; o = {k: E[:, i] for k, i in q.items()}
    o["todas"] = E.mean(1); o["mantener"] = H[z]; o["mitad"] = H[z] / 2; M = np.stack(list(o.values()), 1); a, m = mide(M); b, d = mide(E); nt = nota(b, d, ref)
    return [{"tramo": y0 + 6, "quien": nom, "forma": k, "gana": a[i], "cae": m[i], "nota": nota(a[i], m[i], ref), "puesto": (nt < nt[q[k]]).mean() * 100 if k in q else np.nan, "regla": nom_r[q[k]] if k in q else "", "adentro": (np.abs(M[:, i]) > 0).mean() * 100} for i, k in enumerate(o)]


nom_r = []


def juntar(f, et):
    D = pd.DataFrame(f); t = D.groupby(["tramo", "forma"])[["gana", "cae", "nota", "puesto", "adentro"]].mean().reset_index(); R = np.random.default_rng(1); s = {}
    for k, g in t.groupby("forma"): s[k] = {c: r2(g[c].mean()) for c in ("gana", "cae", "nota", "puesto", "adentro")}
    for k in sorted(s, key=lambda k: -s[k]["gana"]): dice(et, k, s[k])
    o = {}
    for k in ("promedio", "junto", "sharpe", "todas", "mitad", "mantener"):
        o[k] = {}
        for c in ("gana", "cae", "nota"):
            p = t.pivot(index="tramo", columns="forma", values=c); d = (p["peores2"] - p[k]).to_numpy(); b = d[R.integers(0, len(d), (10000, len(d)))].mean(1); o[k][c] = [r2(d.mean()), r2(np.percentile(b, 2.5)), r2(np.percentile(b, 97.5))]
        dice(et, "peores2 contra", k, o[k])
    p = t.pivot(index="tramo", columns="forma", values="gana"); d = p["peores2_gan"] - p["promedio_gan"]; b = d.to_numpy()[R.integers(0, len(d), (10000, len(d)))].mean(1); dice(et, "solo ganancia: peores2 contra promedio", [r2(d.mean()), r2(np.percentile(b, 2.5)), r2(np.percentile(b, 97.5))])
    dice(et, "gana por tramo", {str(i): {k: r2(p.loc[i, k], 1) for k in ("peores2", "promedio", "junto", "mitad", "mantener")} for i in p.index}); dice(et, "casos", int(len(D) / D.forma.nunique()), "tramos", int(t.tramo.nunique()))
    a = o["promedio"]; return bool((a["gana"][1] > 0 or (a["cae"][2] < 0 and a["gana"][0] >= -1)) and o["mitad"]["nota"][0] >= 0)


def correr(nom, ser, y0=2001, y1=2026):
    global nom_r
    c, r, ok = armar(ser); S = reglas(c); nom_r = list(S); an = np.array([int(str(x)[:4]) for x in c.index]); K, n = len(S), c.shape[1]; rr, okk = r.to_numpy(), ok.to_numpy()
    dice(nom, "DATOS", {"papeles": n, "ruedas": len(c), "desde": str(c.index[0]), "hasta": str(c.index[-1]), "reglas": K, "habilitados_por_anio": {str(y): r2(ok[an == y].sum(axis=1).median(), 0) for y in range(y0, y1 + 1) if (an == y).any()}})
    P = np.stack([s.astype(float).where(c.notna(), 0).shift(2).fillna(0).to_numpy() for s in S.values()], 2).astype("float32"); hab = pd.DataFrame(okk).shift(1).fillna(False).to_numpy(bool); P *= hab[:, :, None]; cam = np.abs(np.diff(P, axis=0, prepend=0)); ver = {}
    for costo, ref, et in ((.006, 15., "0,6% por punta"), (.001, 15., "0,1% por punta"), (.006, 30., "0,6% y caida de referencia 30%")):
        X = P * rr[:, :, None] - cam * costo; cuantos = np.maximum(hab.sum(1), 1); XA = X.sum(1) / cuantos[:, None]; HA = (rr * hab).sum(1) / cuantos; WA = cam.sum(1) / cuantos[:, None]
        for te in ((2, 1) if ref == 15. and costo == .006 else (2,)):
            fa, fb = [], []
            for y in range(y0, y1 - 6 - te + 2, te):
                fa += examen(XA, HA, an, y, te, ref, "grupo", WA)
                for j in range(n):
                    if all(hab[an == q, j].mean() >= .8 for q in range(y, y + 6 + te)): fb += examen(X[:, j], rr[:, j], an, y, te, ref, c.columns[j], cam[:, j])
            e = f"{nom} | {et} | examen {te}a"; va = juntar(fa, e + " | A grupo")
            if te == 2 and ref == 15.: dice(e, "elegidas A", {str(x["tramo"]): x["regla"] for x in fa if x["forma"] == "peores2"}, {str(x["tramo"]): x["regla"] for x in fa if x["forma"] == "promedio"})
            vb = juntar(fb, e + " | B por accion") if fb else False; ver[e] = {"A": va, "B": vb}
    dice(nom, "CUMPLE LA VARA", ver)


def main():
    from mesa.datos import gratis as G
    xs = {str(x["symbol"]).upper() for x in G._S.get("https://data912.com/live/arg_stocks", timeout=30).json()}; xs = sorted({t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)} - {"TECOD", "TGN4D", "TGSUD"})
    baja = lambda t: {x["fecha"]: x["c"] for x in G.yahoo_ohlcv(t, "max") if x["c"] > 0 and x["fecha"] < "2027"}
    with ThreadPoolExecutor(6) as e: loc = {t: v for t, v in zip(xs, e.map(lambda t: baja(t + ".BA"), xs)) if len(v) > 400}
    ny = baja("GGAL"); dol = pd.Series({f: loc["GGAL"][f] / ny[f] * 10 for f in loc["GGAL"] if f in ny}).sort_index(); dol = dol.where((dol / dol.rolling(11, center=True, min_periods=3).median()).between(.8, 1.25)).ffill()
    dice("DOLAR", {str(y): r2(v) for y, v in dol.groupby(dol.index.str[:4]).last().items()}); dice("PRIMERA FECHA", {t: min(v) for t, v in loc.items()})
    correr("ARGENTINAS", {t: (pd.Series(v) / dol).dropna() for t, v in loc.items()})


def inventado():
    """azar puro, y con una regla plantada (la tendencia de 50 ruedas sigue): en el segundo las formas de elegir tienen que encontrarla"""
    R = np.random.default_rng(4); fe = [str(x)[:10] for x in pd.bdate_range("2000-01-01", "2026-12-30")]; T, n = len(fe), 20
    for pl in (0, 1):
        g = R.normal(.0003, .012, (T, 1)); x = g + R.normal(0, .022, (T, n))
        if pl:
            l = np.cumsum(x, 0)
            for t in range(52, T): x[t] += .0025 * np.sign(l[t - 2] - l[t - 52]); l[t] = l[t - 1] + x[t]
        correr(("AZAR", "PLANTADO")[pl], {f"P{i}": pd.Series(100 * np.exp(np.cumsum(x[:, i])), fe) for i in range(n)})


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
