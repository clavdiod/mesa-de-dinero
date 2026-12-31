"""30/12/2026 (Clau): el Cazador elige su plazo (20 o 60 ruedas), pero la propuesta siempre sale con un plan de 20. ¿Conviene que el plan use 60 cuando
eligió 60? SOLO PRUEBA, fuentes públicas, sin IOL, IA ni base de la mesa. NO mezclar en main. Definido ANTES de mirar.

Las MISMAS señales con los dos planes completos de la mesa (riesgo.armar_plan, copiado acá y verificado): entrada (con límite si subió 2,5% o hay soporte
  cerca, hasta 5 ruedas para que se dé), alarma y objetivo según el plazo. Se sale en la alarma (si abre abajo, a la apertura), o al vencer.
CORRER (principal, como trabaja la mesa con CEDEARs): al tocar el objetivo no vende; alarma 20% debajo del máximo y nunca debajo de la compra, hasta 120 ruedas.
VENDE (como la simulación en papel): en el objetivo vende. Si el mismo día toca alarma y objetivo, cuenta la alarma. Comisión 1,2%.
Ventaja = ganancia neta menos la del grupo en los mismos días que la compra estuvo abierta (así 20 y 60 se comparan aunque duren distinto).
Exámenes: CEDEARs (10 años), S&P 500 y S&P 400 fuera de CEDEARs (desde 2002). Regla: gap (la que el Cazador suele activar). Una señal por papel cada 60 ruedas.
Vara, plan 60 menos plan 20, de a pares, en CORRER:
  1 la diferencia de ventaja es positiva en los TRES exámenes y en al menos uno el rango 95% (por trimestres) queda entero arriba de cero;
  2 en ninguno el rango queda entero abajo de cero, tampoco en VENDE;
  3 por unidad de riesgo (dividido la distancia a la alarma: la mesa compra menos cuando la alarma está más lejos) la diferencia es 0 o más en los tres.
Informa: máximo de 52 semanas y tendencia; ganancia neta, peor 5%, alarmas tocadas, duración.
Límites: precios de EE.UU. en dólares (la mesa arma el plan con el CEDEAR en pesos); solo empresas de hoy; sin filtros de Riesgo, noticias, Comité ni ventas manuales.
"""
import csv, io, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_ida_vuelta as I
from probar_ida_vuelta import COSTO, INI, PP, fp, r2, sale
from probar_gap6 import lista, sorteo

LIMITE, TOPE = 5, 120


def plan(v, precio, var, ruedas, pre=None):
    """La cuenta de riesgo.armar_plan. pre = (atr, soporte, resistencia), que no dependen del plazo."""
    a, sop, res = pre; ent = sop["hasta"] if sop and precio - sop["hasta"] <= a else precio
    if var >= 2.5: ent = min(ent, precio - .5 * a)
    ent = round(min(ent, precio), 4); es = max(1., (ruedas / 10) ** .5)
    base = sop["desde"] if sop and ent - sop["desde"] <= 2 * a * es else ent - 1.5 * a * es
    st = round(min(base - .25 * a, ent - 1.5 * a * es) if es > 1 else base - .25 * a, 4); st = round(min(st, ent - a), 4)
    m = 2.5 if ruedas <= 10 else 3.; ob = res["nivel"] if res and res["nivel"] - ent >= m * (ent - st) else ent + m * (ent - st); return ent, st, round(ob, 4)


def previo(P, i, j):
    from mesa.nucleo import calc
    s = slice(max(0, i - 269), i + 1); v = [dict(maximo=h, minimo=l, cierre=c) for h, l, c in zip(P["H"][s, j], P["L"][s, j], P["C"][s, j])]; p = P["O"][i + 1, j]
    return v, (calc.atr(v) or p * .02, calc.soporte_cercano(v, p), calc.resistencia_cercana(v, p))


def simular(P, e, j, ent, st, ob, ruedas, correr):
    """e = rueda en que se dio la compra. Devuelve (precio de salida, rueda, motivo)."""
    O, H, L, C = (P[k] for k in "OHLC"); fin = e + ruedas; alarma, corre, mx = st, False, ent
    for t in range(e, len(C)):
        if L[t, j] <= alarma: return (min(O[t, j], alarma) if t > e else alarma), t, "correr" if corre else "alarma"
        if not corre and H[t, j] >= ob:
            if not correr: return max(O[t, j], ob) if t > e else ob, t, "objetivo"
            corre, fin = True, e + TOPE
        if corre: mx = max(mx, H[t, j]); alarma = max(ent, mx * .8)
        if t >= fin: return C[t, j], t, "correr" if corre else "plazo"
    return None


def examinar(nom, P, fe, regla, S, R):
    O, C = P["O"], P["C"]; T = len(C); F = PP.futuro(P, 60); M = S[regla](*I.GRILLA[regla][1][:-1]).copy(); M[:INI] = False; M[T - TOPE - LIMITE - 2:] = False; d, j = PP.unicas(M, F, 60)
    with np.errstate(all="ignore"):
        rd = np.clip(C / PP.atras(C, 1) - 1, -.6, .6); g = np.nan_to_num(np.nanmean(rd, axis=1)); ac = np.concatenate([[0], np.cumsum(np.log1p(g))]); oc = np.nan_to_num(np.nanmean(np.clip(C / O - 1, -.6, .6), axis=1))
    tri = np.array([int(f[:4]) * 4 + (int(f[5:7]) - 1) // 3 for f in fe]); tri -= tri.min(); out = {"CORRER": [], "VENDE": []}; sin = 0
    for i, k in zip(d, j):
        p = O[i + 1, k]
        if not (np.isfinite(p) and p > 0): continue
        v, pre = previo(P, i, k); var = (p / C[i, k] - 1) * 100; pl = {h: plan(v, p, var, h, pre) for h in (20, 60)}; ent = pl[20][0]  # la entrada no depende del plazo
        if min(pl[20][1], pl[60][1]) <= 0: continue
        e = next((t for t in range(i + 1, i + 1 + LIMITE) if P["L"][t, k] <= ent and P["V"][t, k] > 0), None)
        if e is None: sin += 1; continue
        px = min(ent, O[e, k])
        for modo in out:
            f = []
            for h in (20, 60):
                _, st, ob = pl[h]; s, t, mo = simular(P, e, k, px, min(st, px * .999), ob, h, modo == "CORRER"); neto = (s / px - 1) * 100 - COSTO
                gr = (np.exp(ac[t + 1] - ac[e + 1]) * (1 + oc[e]) - 1) * 100; rg = (1 - st / px) * 100; f += [neto, neto - gr, (neto - gr) / max(rg, 1), t - e, rg, mo == "alarma", (ob / px - 1) * 100, neto / max(rg, 1)]
            out[modo].append((tri[i], *f))
    r = {}
    for modo, x in out.items():
        x = np.array(x, float); q = x[:, 0].astype(int)
        if len(x) < 40: sale(nom, regla, modo, {"n": len(x), "sin": "pocas"}); return None
        A, B = x[:, 1:9], x[:, 9:17]; di, dr = B[:, 1] - A[:, 1], B[:, 2] - A[:, 2]
        ficha = lambda Z: {"neto": r2(Z[:, 0].mean()), "mediana": r2(np.median(Z[:, 0])), "ganan_pct": r2((Z[:, 0] > 0).mean() * 100, 0), "fp": r2(fp(Z[:, 0])), "ventaja": r2(Z[:, 1].mean()), "rango": sorteo((Z[:, 1], q), None, R), "peor5": r2(np.percentile(Z[:, 0], 5)),
                           "mejor5": r2(np.percentile(Z[:, 0], 95)), "ruedas": r2(Z[:, 3].mean(), 0), "alarma_a_pct": r2(np.median(Z[:, 4]), 1), "objetivo_a_pct": r2(np.median(Z[:, 6]), 1), "tocan_alarma_pct": r2(Z[:, 5].mean() * 100, 0), "neto_por_riesgo": r2(Z[:, 7].mean(), 3), "peor5_por_riesgo": r2(np.percentile(Z[:, 7], 5))}
        c = np.array_split(np.argsort(q, kind="stable"), 3); r[modo] = {"n": len(x), "dif": r2(di.mean()), "rango": sorteo((di, q), None, R), "dif_por_riesgo": r2(dr.mean(), 3), "rango_por_riesgo": sorteo((dr, q), None, R), "dif_por_tercio": [r2(di[z].mean()) for z in c], "dif_sin_5_mejores": r2(np.sort(di)[:-5].mean())}
        sale(nom, regla, modo, {**r[modo], "plan20": ficha(A), "plan60": ficha(B), "no_se_dieron": sin})
    return r


def verificar(P, n=200):
    """Mi plan contra riesgo.armar_plan de la mesa."""
    from mesa.agentes import riesgo
    R = np.random.default_rng(3); mal = tot = 0
    for _ in range(n):
        i, j = int(R.integers(300, len(P["C"]) - 5)), int(R.integers(P["C"].shape[1]))
        if not np.isfinite(P["C"][i - 270:i + 2, j]).all(): continue
        v, pre = previo(P, i, j); p = float(P["O"][i + 1, j]); var = (p / P["C"][i, j] - 1) * 100
        ctx = SimpleNamespace(titulo=lambda t: {"ultimo": p, "variacion": var}, cache=SimpleNamespace(velas=lambda t: v), fecha=date(2026, 12, 30))
        for h in (20, 60): z = riesgo.armar_plan(ctx, "X", h); tot += 1; mal += not np.allclose((z.entrada, z.stop, z.objetivo), plan(v, p, var, h, pre), rtol=1e-6, atol=2e-4)
    sale("VERIFICA", {"planes": tot, "distintos": mal})


def main():
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400)); R = np.random.default_rng(20261230); res = {}
    for nom, us, rg in (("CEDEARS", ced, "10y"), ("SP500", set(g5) - set(ced) - {"BRK.B", "GOOG"}, "max"), ("SP400", set(g4) - set(ced) - set(g5), "max")):
        fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", rg) if x["fecha"] >= "2002"]; P, tks = PP.panel({t: z for t, v in bajar(sorted(us), rg).items() if len(z := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe)
        sale(nom, {"papeles": len(tks), "desde": fe[0], "hasta": fe[-1]}); verificar(P); S = I.fabrica(P); res[nom] = examinar(nom, P, fe, "cazador_gap", S, R)
        for k in ("cazador_maximo52", "cazador_tendencia"): examinar(nom, P, fe, k, S, R)
    c = [x["CORRER"] for x in res.values()]; v = [x["VENDE"] for x in res.values()]
    f = {"1_mejor": all(x["dif"] > 0 for x in c) and any(x["rango"][0] > 0 for x in c), "2_nunca_peor": all(x["rango"][1] > 0 for x in c + v), "3_por_riesgo": all(x["dif_por_riesgo"] >= 0 for x in c)}
    sale("VARA", {**{k: bool(z) for k, z in f.items()}, "pasa": bool(all(f.values()))})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
