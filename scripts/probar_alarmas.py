"""27/12/2026 (pedido de Clau): las alarmas de venta de la mesa contra una alarma 25% debajo del máximo, sobre los mismos casos.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista pública del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

La pista del 25% salió de probar_momento_venta.py mirando los resultados: no se puede confirmar con esos mismos datos. Definido ANTES de mirar:
  NUEVO_1 = papeles que hoy son CEDEAR, 2002 a 2016 (incluye 2008). NUEVO_2 = empresas del S&P 500 que no son CEDEAR, 2002 a hoy.
  Como referencia, ya vistos: CEDEARs y argentinas (dólares CCL, US$ 100.000 por día o más), últimos 10 años.
Casos: "ganadora" = el papel pasa a sumar 25% en 63 ruedas; la compra se supone 63 ruedas antes. "compra" = compra cualquiera, una por papel cada 60
  ruedas, con el papel arriba de su media de 200. Se siguen 120 ruedas; se decide con el cierre y se vende al día siguiente (EE.UU. apertura, ARG cierre).
Alarmas:
  mesa_corta: tope 8% debajo de la compra; con +5% o más, sube a la compra más la mitad de lo mejor ganado (máximos del día). Ideas de menos de 40 ruedas.
  mesa_corta_objetivo: igual, y al llegar a +20% sigue al máximo 6% abajo ("dejar correr").
  mesa_meses: tope fijo 25% debajo de la compra. mesa_meses_objetivo: igual, y vende todo en +25% (la mesa hoy lo analiza, no vende por regla).
  max_20, max_25, max_30: 20, 25 y 30% debajo del mejor cierre desde que empieza el caso (desde la compra supuesta en "ganadora").
  mantener. Lo vendido va al promedio del grupo ("rota", costo 1,2%) o queda en efectivo al 0%.
Vara: max_25 sirve si en NUEVO_1 y en NUEVO_2, en casos "ganadora": (a) rotando le gana a mesa_corta con el rango 95% (por semestres) sobre cero, y
  (b) contra mantener, el peor 5% mejora 10 puntos o más sin perder más de 1 punto de ganancia promedio.
Límites: solo papeles que hoy existen (favorece a mantener y a las alarmas amplias); lo que deciden los agentes (noticias, votos) no se puede rehacer.
"""
import csv, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_permutacion as PP
from probar_permutacion import atras, rol

HP, COSTO = 120, 1.2
r2 = lambda v: round(float(v), 2)


def casos(P, tipo, desde, hasta):
    C, V = P["C"], P["V"]; PP.OPC["monto"] = PP.OPC.get("monto", 0); F = np.isfinite(PP.futuro(P, 20)); T, N = C.shape
    with np.errstate(all="ignore"):
        if tipo == "ganadora":
            w = C / atras(C, 63) - 1 >= .25
            S = w & ~(pd.DataFrame(w.astype(float)).rolling(20, min_periods=1).max().shift().to_numpy() > 0)
        else:
            S = (C > rol(C, 200, "mean")) & ((np.arange(T)[:, None] + np.arange(N) * 7) % 60 == 0)
    S = S & F; S[:max(desde, 201)] = False; S[min(hasta, T - HP - 2):] = False
    return np.nonzero(S)


def seguir(P, G, tipo, d, j):
    C, H = P["C"], P["H"]; en = P[PP.OPC["entrada"]]; n = np.arange(len(d)); k = np.arange(1, HP - 1)
    e = en[d + 1, j]; t = d[:, None] + k; jj = j[:, None]; c = C[t, jj]
    if tipo == "ganadora":
        b = C[d - 63, j]; pa = d[:, None] + np.arange(-62, 1); mc, mh = np.nanmax(C[pa, jj], 1), np.nanmax(H[pa, jj], 1)
    else:
        b, mc, mh = e, e, e
    b = b[:, None]; mc = np.maximum(np.maximum.accumulate(c, 1), mc[:, None]); mh = np.maximum(np.maximum.accumulate(H[t, jj], 1), mh[:, None])
    corta = np.where(mh >= b * 1.05, b + (mh - b) / 2, b * .92); obj = np.where(mh >= b * 1.2, np.maximum(corta, mh * .94), corta)
    niv = {"mesa_corta": c <= corta, "mesa_corta_objetivo": c <= obj, "mesa_meses": c <= b * .75, "mesa_meses_objetivo": (c <= b * .75) | (c >= b * 1.25),
           "max_20": c < mc * .80, "max_25": c < mc * .75, "max_30": c < mc * .70}
    fin = C[d + HP, j] / e; I = np.exp(G); out = {"mantener": (fin, fin, np.full(len(d), HP), n < 0)}
    for q, h in niv.items():
        hay = h.any(1); x = d + 1 + np.where(hay, h.argmax(1), 0) + 1; px = en[x, j] / e
        out[q] = (np.where(hay, px * (1 - COSTO / 100) * I[d + HP] / I[x], fin), np.where(hay, px * (1 - COSTO / 200), fin), np.where(hay, x - d, HP), hay)
    return out


def rango(x, sem, R, n=4000):
    u, inv = np.unique(sem, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (n, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def peor(x): return np.sort(x)[: max(1, len(x) // 20)].mean()


def medir(nom, P, fe, desde="0", hasta="9"):
    C = P["C"]; R = np.random.default_rng(20261227)
    with np.errstate(all="ignore"):
        G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta); s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); res = {}
    for tipo in ("ganadora", "compra"):
        d, j = casos(P, tipo, a, z)
        if len(d) < 40: print("@@", nom, tipo, "pocos", len(d)); continue
        o = seguir(P, G, tipo, d, j); m, q = o["mantener"][0] * 100, o["max_25"][0] * 100
        print("@@", nom, json.dumps({"casos": tipo, "n": len(d), "papeles": len(set(j)), "semestres": len(set(s[d])), "desde": fe[d.min()], "hasta": fe[d.max()]}), flush=True)
        for k, (ro, ca, du, hay) in o.items():
            x = ro * 100
            f = {"alarma": k, "rota": r2(x.mean() - 100), "mediana": r2(np.median(x) - 100), "peor5": r2(peor(x) - 100), "efectivo": r2(ca.mean() * 100 - 100), "peor5_efectivo": r2(peor(ca) * 100 - 100),
                 "saltan": r2(hay.mean() * 100), "dura": r2(du.mean()), "contra_mantener": [r2((x - m).mean()), rango(x - m, s[d], R)], "max25_le_gana_por": [r2((q - x).mean()), rango(q - x, s[d], R)],
                 "max25_en_efectivo_le_gana_por": [r2((o["max_25"][1] - ca).mean() * 100), rango((o["max_25"][1] - ca) * 100, s[d], R)]}
            res[tipo, k] = f; print("@@", nom, tipo, json.dumps(f), flush=True)
        if tipo == "ganadora":
            c, h, u = res[tipo, "mesa_corta"], res[tipo, "mantener"], res[tipo, "max_25"]
            print("@@ VARA", nom, {"a_gana_a_mesa_corta": c["max25_le_gana_por"][1][0] > 0, "b_cuida_sin_costar": u["peor5"] - h["peor5"] >= 10 and u["rota"] - h["rota"] >= -1}, flush=True)


def bajar(tks, r):
    from mesa.datos import gratis
    with ThreadPoolExecutor(6) as ex:
        return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; paso = pd.Series(pd.to_datetime(spy)).diff().dt.days.median()
    print("@@ paso de las velas (días)", paso, "ruedas", len(spy))
    if paso != 1 or len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(bajar(ced, "max")), spy); medir("NUEVO_1", P, spy, hasta="2016-07"); medir("cedears_visto", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {t.replace("BRKB", "BRK.B") for t in ced} - {"GOOG"})
    P, tks = PP.panel(lim(bajar(otras, "max")), spy); print("@@ S&P fuera de CEDEARs", len(tks)); medir("NUEVO_2", P, spy)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("argentinas_visto", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
