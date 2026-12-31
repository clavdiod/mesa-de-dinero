"""31/12/2026 (Clau, por una guía de opciones de un tweet de @ViveKSingh_DC): cuando el VIX está muy por encima de lo que el S&P se movió de verdad
("miedo caro", prima de riesgo de volatilidad), ¿la bolsa rinde más en los meses siguientes? (Bollerslev, Tauchen y Zhou, 2009, datos 1990-2007.)
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
PRIMA = VIX^2 - (volatilidad real del S&P en 21 ruedas, anual)^2, con lo sabido al cierre. CARO = la prima está entre el 20% más alto de su propia
historia hasta ese día (3 años como mínimo, nunca mira adelante). Se compra al día siguiente.
1) ÍNDICE: S&P 500 (^GSPC, sin dividendos), 60 ruedas (principal) y 20. CARO menos el resto. Rango 95% sorteando semestres enteros; azar = la misma
   señal corrida en el tiempo. Dos épocas: 1993-2009 (casi la del estudio) y 2010-2026 (después de publicado, la que manda).
   PASA = a 60 ruedas, 2010-2026 con rango sobre cero Y por encima del 97,5% del azar; y 1993-2009 positivo.
2) COMPRAS: papeles en tendencia y gap con volumen, 60 ruedas con las alarmas de HOY y 1,2% de comisión (cuentas de probar_amplitud.py), comprados con
   CARO contra el resto. Exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002. PASA = la misma vara GANA de ese script, en los dos.
VARA: SIRVE = pasan 1 y 2. SOLO_INFORMA = pasa 1 solo. Si no, no se agrega.
Control previo con mercados inventados: sin efecto, la señal del índice pasó 1 de 60 veces. Sensibilidad: ver miedo_caro.md.
Informan: VIX alto solo; prima en puntos (VIX - real); prima negativa o entre el 20% más bajo; quintos de la prima; sin 2008-2009 ni 2020; argentinas no
(el VIX no es su miedo). Límites: solo papeles que hoy existen; pocas crisis: muchos días son el mismo episodio (se cuentan los episodios)."""
import csv, io, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_amplitud as AM
import probar_permutacion as PP
r2, dice = AM.r2, AM.dice


def pct_pasado(x, minimo=756):
    """Percentil de cada valor contra su propia historia, él incluido."""
    return pd.Series(x).expanding(minimo).rank(pct=True).to_numpy()


def senales(c, vix):
    s = pd.Series(c); rv = np.log(s / s.shift()).rolling(21).std().to_numpy() * np.sqrt(252) * 100
    pr = vix ** 2 - rv ** 2; p = pct_pasado(pr); f = lambda q, ok: np.where(np.isfinite(ok), q, np.nan).astype(float)
    pp = pct_pasado(vix - rv); pv = pct_pasado(vix)
    return {"CARO": f(p > .8, p), "vix_alto": f(pv > .8, pv), "prima_en_puntos": f(pp > .8, pp), "prima_20_mas_baja": f(p <= .2, p), "prima_negativa": f(pr < 0, p)}, p, pr


def indice(c, fe, sen, R, h, desde, hasta, sin=()):
    """{señal: resultado}: rendimiento a h ruedas con señal menos sin señal."""
    F = np.full(len(c), np.nan); F[:-h - 1] = (c[h + 1:] / c[1:-h] - 1) * 100
    an = np.array([f[:4] for f in fe]); en = (fe >= desde) & (fe <= hasta) & np.isfinite(F) & np.isfinite(sen["CARO"]) & ~np.isin(an, sin)
    d = np.flatnonzero(en); sem = np.array([int(fe[i][:4]) * 2 + (int(fe[i][5:7]) > 6) for i in d]); x = F[d]; out = {}
    for k, s in sen.items():
        g = s[d] > .5
        if min(g.sum(), (~g).sum()) < 60: out[k] = {"pocos": int(g.sum())}; continue
        az = [x[q].mean() - x[~q].mean() for q in (np.roll(g, z) for z in range(h, len(g) - h, 5))]
        r = {"dias": int(g.sum()), "de": len(g), "episodios": int((np.diff(np.flatnonzero(g)) > 60).sum() + 1), "con": r2(x[g].mean()), "sin": r2(x[~g].mean()), "dif": AM.dif(x, g, sem, R),
             "suben_pct": [r2((x[g] > 0).mean() * 100), r2((x[~g] > 0).mean() * 100)], "peor5": [r2(np.percentile(x[g], 5)), r2(np.percentile(x[~g], 5))], "azar_95": [r2(q) for q in np.percentile(az, [2.5, 97.5])]}
        r["PASA"] = bool(r["dif"][1][0] > 0 and r["dif"][0] > r["azar_95"][1]); out[k] = r
    return out


def cierres(t):
    """{fecha: cierre} diario desde 1990 (el cargador de la mesa arranca en 2000). La fecha se toma en hora de Nueva York."""
    from urllib.parse import quote
    from mesa.datos import gratis
    x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(t)}?period1=631152000&period2={int(time.time())}&interval=1d", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
    f = pd.to_datetime(x["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")
    return {a: b for a, b in zip(f, x["indicators"]["quote"][0]["close"]) if b}


def main():
    from mesa.datos import gratis
    R = np.random.default_rng(20261231); Y = {t: cierres(t) for t in ("^GSPC", "^VIX")}
    fe = np.array(sorted(set(Y["^GSPC"]) & set(Y["^VIX"]))); dice("DATOS", {"desde": fe[0], "hasta": fe[-1], "ruedas": len(fe), "sin_vix": len(set(Y["^GSPC"])) - len(fe)})
    if len(fe) < 8500: raise SystemExit("faltan velas diarias")
    c, v = (np.array([Y[t][f] for f in fe], float) for t in ("^GSPC", "^VIX")); sen, p, pr = senales(c, v)
    dice("HOY", {"fecha": fe[-1], "vix": r2(v[-1]), "prima": r2(pr[-1]), "percentil": r2(p[-1] * 100), "caro": bool(sen["CARO"][-1])}); res = {}
    for h in (60, 20):
        for nom, a, b, sin in (("2010-2026", "2010-01-01", "2099", ()), ("1993-2009", "1990", "2009-12-31", ()), ("sin_2008_2009_2020", "1990", "2099", ("2008", "2009", "2020"))):
            o = res[h, nom] = indice(c, fe, sen, R, h, a, b, sin)
            for k, r in o.items(): dice("INDICE", str(h), nom, k, r)
        F = np.full(len(c), np.nan); F[:-h - 1] = (c[h + 1:] / c[1:-h] - 1) * 100
        for nom, q in (("2010-2026", fe >= "2010"), ("1993-2009", fe < "2010")): dice("QUINTOS", str(h), nom, [r2(np.nanmean(F[q & (p > i / 5) & (p <= (i + 1) / 5)])) for i in range(5)])
    a, b = res[60, "2010-2026"]["CARO"], res[60, "1993-2009"]["CARO"]; p1 = bool(a.get("PASA") and b.get("dif", [0])[0] > 0); dice("PASA 1", p1)

    S = {k: dict(zip(fe, s)) for k, s in sen.items()}; ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); g = []
    for nom, tk, des in (("CEDEARS", ced, "2016-12-27"), ("SP500", otras, "0")):
        P, _ = PP.panel(lim(A.bajar(tk, "max")), spy); C = P["C"]
        with np.errstate(all="ignore"): I = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / PP.atras(C, 1) - 1, -.6, .6), axis=1))).cumsum())
        fav = {("A_FAVOR" if k == "CARO" else k): np.array([s.get(f, np.nan) for f in spy]) for k, s in S.items() if k in ("CARO", "vix_alto", "prima_20_mas_baja")}  # A_FAVOR = CARO
        sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in spy]); g.append(AM.parte_a(nom, P, I, fav, spy, sem, max(261, int(np.searchsorted(spy, des))), R))
    gc = [z.get("COMUN", {}).get("GANA") for z in g]; gp = [z.get("GAP", {}).get("positivo") for z in g]; p2 = all(gc) and all(gp)
    dice("VARA", {"comun": gc, "gap_positivo": gp, "PASA_2": p2, "SIRVE": p1 and p2, "SOLO_INFORMA": p1 and not p2})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
