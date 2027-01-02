"""2/1/2027 (pedido de Clau, por dos tweets: @NickDrendel, las 51 acciones que duplicaron en 2026; @TOT_podcast_, la regla 60/260 de Rishi Narang).
SOLO PRUEBA, fuentes públicas (Yahoo, data912, listas del S&P, base de Ken French): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Precios en dólares con dividendos (argentinas, sin). Se decide con un cierre y se opera al cierre de la rueda siguiente.
Costo 0,6% por lado (1,2% ida y vuelta); "doble" = 1,2% por lado.
A) REGLA 60/260, a todo o nada: el papel se tiene si su media simple de 60 ruedas está arriba de la de 260; si no, ese lugar va a letras de EE.UU. Se mira una
   vez por semana. Contra MANTENER, mismos papeles, fechas y costos. Misma vara que las pruebas de tendencia del 28 y 30/12, en CEDEARs Y en S&P 500 fuera de CEDEARs:
   GANA si con costo doble rinde más por año que mantener. CUIDA si, con costo normal, la peor caída baja al menos un cuarto y cuesta 1 punto por año o menos.
   Informan: 50/200, 40/260, 60/200, 90/260; tener fija la misma parte promedio (dice si la regla elige bien los momentos); mercado de EE.UU. 1927-2001 y
   2002 a hoy; 14 fondos sueltos; argentinas.
B) DUPLICADORAS: el último cierre de cada año se eligen los papeles que subieron 100% o más en ese año calendario; se compran en la rueda siguiente, en partes
   iguales, y se tienen hasta el último cierre del año siguiente. Contra los 10 papeles no elegidos más parecidos en volatilidad de ese año, mismas fechas.
   Cuenta cada año una vez (promedio de las compras de ese año); años con menos de 3 elegidas no entran.
   PASA si neto (la comisión se le resta solo a la elegida, como en las otras pruebas), contra igual de nerviosos, el rango 99% sorteando años enteros queda arriba de cero, en CEDEARs Y en S&P 500 fuera de CEDEARs.
   Informan: contra el grupo entero; a 20, 60 y 120 ruedas; umbral 50% y 75%; subas de 100% en 12 meses medidas cada fin de mes; cuántas vuelven a duplicar;
   S&P 400 y 600; argentinas.
Testigos: tramposa (elige mirando el año siguiente) tiene que pasar; elegidas al azar, no.
Límite: solo empresas que hoy existen. Faltan las que duplicaron y después quebraron o salieron del índice, y eso INFLA a las duplicadoras: un "no pasa" es firme, un "pasa" no.
"""
import csv, io, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_momentum_tendencia as MT
from probar_momentum_tendencia import LADO, dice, ficha, r2, rango, simular
from probar_puntaje_tendencia import BANDA, lugares, semanas

PARES = [(60, 260), (50, 200), (40, 260), (60, 200), (90, 260)]


def regla(nom, X, cal, caja, desde="2002-01", hasta="9", minimo=50, corto=False):
    C = X.to_numpy(float); fe = np.array(cal); med = lambda n: X.rolling(n, min_periods=n).mean().to_numpy(); L = med(260); el = np.isfinite(L) & np.isfinite(C)
    ms = semanas(cal); ms = ms[(fe[ms] >= desde) & (fe[ms] < hasta) & (ms + 1 < len(C))]; ms = ms[el[ms].sum(1) >= minimo]
    cj = caja[ms[0] + 2:ms[-1] + 2]; corte = int((len(ms) - 1) * .7); dc = ms[corte] - ms[0]; sem = np.array([int(cal[m + 1][:4]) * 2 + (int(cal[m + 1][5:7]) > 6) for m in ms[:-1]])
    Z = {f"{a}/{b}": (med(a) > med(b)).astype(float) for a, b in PARES}; uno = np.ones(C.shape); q = np.array([Z["60/260"][m][el[m]].mean() for m in ms[:-1]]).mean()
    V = {"mantener": uno, "fija": uno * q, **(dict(list(Z.items())[:1]) if corto else Z)}; O, A = {}, {}
    for k, z in V.items():
        for l, t in ((LADO, "normal"), (2 * LADO, "doble"), (0, "sin_costo")):
            o = O[k, t] = simular(C, lugares(z, el), caja, l, ms); A[k, t] = ficha(o[0], cj)
            if not corto: dice(nom, regla=k, costo=t, todo=A[k, t], final=ficha(o[0][dc:], cj[dc:]), mueve_por_anio_pct=r2(o[2][1:].mean() * 5218))
    h, f = A["mantener", "normal"], A["60/260", "normal"]; g = A["60/260", "doble"]["anual"] > A["mantener", "doble"]["anual"]; c = f["peor_caida"] >= .75 * h["peor_caida"] and h["anual"] - f["anual"] <= 1
    comp = {}
    for b, t in (("mantener", "normal"), ("fija", "normal"), ("fija", "sin_costo")):
        x = (O["60/260", t][1] - O[b, t][1]) * 5218; comp[f"contra_{b}_{t}"] = [r2(x.mean()), rango(x, sem, np.random.default_rng(20270102))]
    dice(nom, resumen=True, papeles=C.shape[1], desde=cal[ms[0] + 2], hasta=cal[ms[-1] + 1], comprado_pct=r2(q * 100), mantener=h, regla=f, fija=A["fija", "normal"], puntos_por_anio=comp, gana=bool(g), cuida=bool(c)); return bool(g), bool(c)


def elegir(C, a, b, umbral):
    with np.errstate(all="ignore"): return np.isfinite(C[a] * C[b]) & (C[b] / C[a] >= 1 + umbral)


def compras(C, V, s, m, h, el):
    """Por compra elegida en m: neto propio, contra igual de nerviosos y contra el grupo. Sale en h o en el último precio que tuvo."""
    with np.errstate(all="ignore"): g = (pd.DataFrame(C[m + 1:h + 1]).ffill().iloc[-1].to_numpy() / C[m + 1] - 1) * 100
    ok = el & np.isfinite(g) & np.isfinite(V[m]); no = np.flatnonzero(ok & ~s); out = []
    if len(no) < 20: return out
    for j in np.flatnonzero(ok & s):
        p = no[np.argsort(np.abs(V[m][no] - V[m][j]))[:10]]; out.append((g[j] - 1.2, g[j] - 1.2 - g[p].mean(), g[j] - 1.2 - g[ok].mean(), g[j] >= 100, (g[p] >= 100).mean(), g[j] < -50, (g[p] < -50).mean()))
    return out


def resumir(nom, D, minimo=3, **info):
    D = {y: np.array(v, float) for y, v in D.items() if len(v) >= minimo}
    if len(D) < 4: dice(nom, **info, pocos=len(D)); return False
    T = np.concatenate(list(D.values())); M = np.array([v.mean(0) for v in D.values()]); R = np.random.default_rng(20270102); k = R.integers(0, len(M), (10000, len(M)))
    rg = lambda c: [r2(v) for v in np.percentile(M[k, c].mean(1), [.5, 99.5])]
    dice(nom, **info, anios=len(M), compras=len(T), neto_promedio=r2(M[:, 0].mean()), neto_mediana=r2(np.median(T[:, 0])), ganan_pct=r2((T[:, 0] > 0).mean() * 100), contra_nerviosos=r2(M[:, 1].mean()), rango99=rg(1), mediana_anios=r2(np.median(M[:, 1])), anios_a_favor=int((M[:, 1] > 0).sum()),
         contra_grupo=r2(M[:, 2].mean()), rango99_grupo=rg(2), vuelven_a_duplicar_pct=r2(T[:, 3].mean() * 100), nerviosos_duplican_pct=r2(T[:, 4].mean() * 100), caen_mitad_pct=r2(T[:, 5].mean() * 100), nerviosos_caen_mitad_pct=r2(T[:, 6].mean() * 100)); return rg(1)[0] > 0


def duplicadoras(nom, X, cal, desde="2002"):
    C = X.to_numpy(float); V = X.pct_change(fill_method=None).rolling(250, min_periods=200).std().to_numpy(); y = np.array([f[:4] for f in cal]); fin = np.flatnonzero(y[1:] != y[:-1]); fin = np.append(fin, len(y) - 1) if cal[-1][5:] >= "12-30" else fin; R = np.random.default_rng(20270102); pares = [(a, b, c) for a, b, c in zip(fin, fin[1:], fin[2:]) if y[b] >= desde]
    vig = lambda a, b: np.isfinite(C[a] * C[b] * C[b + 1])
    def junta(eleg, sal): return {y[b]: compras(C, V, eleg(a, b, c), b, sal(b, c), vig(a, b)) for a, b, c in pares if sal(b, c) < len(C)}
    anio = lambda b, c: c; sel = lambda u: (lambda a, b, c: elegir(C, a, b, u)); D = junta(sel(1), anio); p = resumir(nom, D, regla="duplicó en el año, 1 año", principal=True)
    for v, x in D.items():
        if x: z = np.array(x, float); dice(nom, anio_de_la_suba=v, compras=len(z), neto=r2(z[:, 0].mean()), contra_nerviosos=r2(z[:, 1].mean()))
    for h in (20, 60, 120): resumir(nom, junta(sel(1), lambda b, c: b + 1 + h), regla=f"duplicó en el año, {h} ruedas")
    for u in (.5, .75): resumir(nom, junta(sel(u), anio), regla=f"subió {int(u * 100)}% en el año, 1 año")
    ms = MT.finmes(cal); ms = ms[(ms >= 252) & (y[ms] >= desde)]
    for h in (60, 250):
        E = {}
        for m in ms:
            if m + 1 + h < len(C): E.setdefault(y[m], []).extend(compras(C, V, elegir(C, m - 252, m, 1), m, m + 1 + h, vig(m - 252, m)))
        resumir(nom, E, regla=f"duplicó en 12 meses, cada fin de mes, {h} ruedas")
    def tram(a, b, c): x = np.where(vig(a, b) & np.isfinite(C[c]), C[c] / C[b + 1], -np.inf); s = np.zeros(C.shape[1], bool); s[np.argsort(-x)[:10]] = True; return s
    def azar(a, b, c): s = np.zeros(C.shape[1], bool); e = np.flatnonzero(vig(a, b)); s[R.choice(e, min(10, len(e)), replace=False)] = True; return s
    with np.errstate(all="ignore"): resumir(nom, junta(tram, anio), testigo="tramposa"); resumir(nom, junta(azar, anio), testigo="azar")
    return p


def sp(n):
    from mesa.datos import gratis
    if n == 500: t = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; return [r["Symbol"] for r in csv.DictReader(io.StringIO(t))]
    h = gratis._S.get(f"https://en.wikipedia.org/wiki/List_of_S%26P_{n}_companies", headers={"User-Agent": "Mozilla/5.0 mesa-prueba"}, timeout=30).text
    for d in pd.read_html(io.StringIO(h)):
        if "Symbol" in d and len(d) > 300: return [str(s) for s in d["Symbol"]]
    raise RuntimeError("sin lista")


def main():
    import probar_permutacion as PP
    from mesa.agentes import anticipadores as AA
    S = MT.bajar_adj("SPY"); cal = list(S.index)
    if len(cal) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    irx = MT.bajar_adj("^IRX").reindex(cal).ffill().fillna(0).to_numpy() / 100; caja = np.concatenate([[0], np.maximum(irx[:-1], 0) / 252])
    ced = PP.universo("cedears"); X = MT.panel(ced, cal); otras = sorted(set(sp(500)) - set(ced) - {"BRK.B", "GOOG"}); Y = MT.panel(otras, cal)
    a1, a2 = regla("CEDEARS", X, cal, caja), regla("SP_FUERA", Y, cal, caja); print("@@ VARA A", {"gana": a1[0] and a2[0], "cuida": a1[1] and a2[1]}, flush=True)
    b1, b2 = duplicadoras("CEDEARS", X, cal), duplicadoras("SP_FUERA", Y, cal); print("@@ VARA B", {"cedears": bool(b1), "sp": bool(b2), "pasa": bool(b1 and b2)}, flush=True)
    print("@@ INFORMAN", flush=True)
    F = MT.panel(["SPY", "QQQ", "DIA", "IWM", "EFA", "EEM", "EWZ", "ARGT", "GLD", "SLV", "XLE", "XLK", "XLF", "TLT"], cal); q = [regla(t, F[[t]], cal, caja, minimo=1, corto=True) for t in F]; dice("FONDOS", ganan=sum(x[0] for x in q), cuidan=sum(x[1] for x in q), de=len(q))
    D = MT.filas(MT.french("F-F_Research_Data_Factors_daily"), 8); fe = [f"{x[:4]}-{x[4:6]}-{x[6:]}" for x in D.index]; I = pd.DataFrame({"mercado": np.cumprod(1 + (D[0] + D[3]).to_numpy() / 100)}, index=fe); rf = D[3].to_numpy() / 100
    regla("FRENCH_1927_2001", I, fe, rf, desde="1927", hasta="2002", minimo=1, corto=True); regla("FRENCH_2002_hoy", I, fe, rf, desde="2001-12-20", minimo=1, corto=True); regla("FRENCH_desde_1967", I, fe, rf, desde="1967", minimo=1, corto=True)
    for n in (400, 600):
        try: duplicadoras(f"SP{n}", MT.panel(sorted(set(sp(n)) - set(ced) - set(otras)), cal), cal)
        except Exception as e: dice(f"SP{n}", error=repr(e)[:200])
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([z["fecha"] for f in acc.values() for z in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    B = MT.limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa); regla("ARGENTINAS", B, fa, pd.Series(caja, cal).reindex(fa).fillna(0).to_numpy(), desde="0", minimo=20, corto=True); duplicadoras("ARGENTINAS", B, fa, desde="0")


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
