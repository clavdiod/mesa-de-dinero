"""31/12/2026 (Clau): ¿conviene una alarma más amplia en las compras del Cazador? SOLO PRUEBA, fuentes públicas, sin IOL, IA ni base de la mesa. NO mezclar en main.

Salió de probar_vwap.py, que comparó con la alarma corta (8% y la mitad de lo ganado). Desde el 30/12 el Cazador usa OTRO plan, de 60 ruedas y con la alarma más lejos: acá se
compara con ese, el real (riesgo.armar_plan a 60 ruedas, copiado y verificado en probar_plan_cazador.py). Definido ANTES de mirar; no se ajusta.
Mismas señales de gap, misma entrada, mismo objetivo y mismo plazo. Al tocar el objetivo no vende: alarma 20% debajo del máximo y nunca debajo de la compra, hasta 120 ruedas.
  HOY = la alarma del plan.   X1.5 y X2 = la alarma 1,5 y 2 veces más lejos.   SIN = sin alarma hasta el objetivo (informa).
  VWAP = HOY y además vende si cierra debajo del VWAP anclado al salto (rehace esa parte de la prueba de hoy contra el plan real).
Ventaja = ganancia neta (1,2%) menos la del grupo en los mismos días que la compra estuvo abierta. Una señal por papel cada 60 ruedas.
VARA, para X1.5, X2 y VWAP, contra HOY y de a pares (la misma del plan de 60):
  1 la diferencia es positiva en los TRES exámenes (CEDEARs 10 años, S&P 500 y S&P 400 fuera de CEDEARs desde 2002) y en al menos uno el rango 95% queda entero sobre cero;
  2 en ninguno queda entero debajo de cero;
  3 por unidad de riesgo (dividido la distancia a la alarma, porque la mesa compra menos cuando está más lejos) es 0 o más en los tres.
Límites: precios de EE.UU. en dólares; solo empresas de hoy (las que quebraron no están, y eso favorece a las alarmas amplias); sin Comité, noticias ni ventas manuales.
"""
import os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_ida_vuelta as I
import probar_plan_cazador as Z
from probar_ida_vuelta import COSTO, INI, PP, r2, sale
from probar_gap6 import lista, sorteo

VAR = ("HOY", "X1.5", "X2", "SIN", "VWAP")


def simular(P, e, j, ent, st, ob, linea=None, ruedas=60):
    """Igual que Z.simular en modo correr; con `linea`, además vende en la apertura siguiente a un cierre debajo."""
    O, H, L, C = (P[k] for k in "OHLC"); fin = e + ruedas; alarma, corre, mx = st, False, ent
    for t in range(e, len(C)):
        if linea is not None and t > e and C[t - 1, j] < linea[t - 1]: return O[t, j], t, "línea"
        if L[t, j] <= alarma: return (min(O[t, j], alarma) if t > e else alarma), t, "correr" if corre else "alarma"
        if not corre and H[t, j] >= ob: corre, fin = True, e + Z.TOPE
        if corre: mx = max(mx, H[t, j]); alarma = max(ent, mx * .8)
        if t >= fin: return C[t, j], t, "correr" if corre else "plazo"
    return None


def examinar(nom, P, fe, S, R):
    O, C, H, L, V = (P[k] for k in "OCHLV"); T = len(C); M = S["cazador_gap"](*I.GRILLA["cazador_gap"][1][:-1]).copy(); M[:INI] = False; M[T - Z.TOPE - Z.LIMITE - 2:] = False; d, j = PP.unicas(M, PP.futuro(P, 60), 60)
    with np.errstate(all="ignore"):
        g = np.nan_to_num(np.nanmean(np.clip(C / PP.atras(C, 1) - 1, -.6, .6), axis=1)); ac = np.concatenate([[0], np.cumsum(np.log1p(g))]); oc = np.nan_to_num(np.nanmean(np.clip(C / O - 1, -.6, .6), axis=1))
    tri = np.array([int(f[:4]) * 4 + (int(f[5:7]) - 1) // 3 for f in fe]); tri -= tri.min(); x = []; dif = 0
    for i, k in zip(d, j):
        p = O[i + 1, k]
        if not (np.isfinite(p) and p > 0): continue
        v, pre = Z.previo(P, i, k); ent, st, ob = Z.plan(v, p, (p / C[i, k] - 1) * 100, 60, pre)
        if st <= 0: continue
        e = next((t for t in range(i + 1, i + 1 + Z.LIMITE) if L[t, k] <= ent and V[t, k] > 0), None)
        if e is None: continue
        px = min(ent, O[e, k]); st = min(st, px * .999); q = np.nan_to_num(V[i:e + Z.TOPE + 2, k]); w = np.full(T, np.nan); w[i:i + len(q)] = np.cumsum(np.nan_to_num((H + L + C)[i:i + len(q), k] / 3) * q) / np.maximum(np.cumsum(q), 1e-9)
        a, b = Z.simular(P, e, k, px, st, ob, 60, True), simular(P, e, k, px, st, ob); dif += a[:2] != b[:2]; f = []
        for n in VAR:
            m = {"X1.5": 1.5, "X2": 2}.get(n, 1); s_ = max(px - m * (px - st), 0) if n != "SIN" else 0; s, t, mo = simular(P, e, k, px, s_, ob, w if n == "VWAP" else None); neto = (s / px - 1) * 100 - COSTO
            gr = (np.exp(ac[t + 1] - ac[e + 1]) * (1 + oc[e]) - 1) * 100; rg = max((1 - s_ / px) * 100, 1); f += [neto, neto - gr, (neto - gr) / rg, t - e, rg, mo in ("alarma", "línea"), neto / rg]
        x.append((tri[i], *f))
    x = np.array(x, float); q = x[:, 0].astype(int); Y = x[:, 1:].reshape(len(x), len(VAR), 7); res = {}; sale(nom, {"compras": len(x), "distintas_del_simulador_verificado": int(dif)})
    for n, k in zip(VAR, range(len(VAR))):
        y, h = Y[:, k], Y[:, 0]; di, dr = y[:, 1] - h[:, 1], y[:, 2] - h[:, 2]; c = np.array_split(np.argsort(q, kind="stable"), 3)
        res[n] = {"dif": r2(di.mean()), "rango": sorteo((di, q), None, R) if k else [0, 0], "por_riesgo": r2(dr.mean(), 3), "por_tercio": [r2(di[z].mean()) for z in c]}
        sale(nom, n, {**res[n], "neto": r2(y[:, 0].mean()), "ganan": r2((y[:, 0] > 0).mean() * 100, 0), "ventaja_contra_grupo": [r2(y[:, 1].mean()), sorteo((y[:, 1], q), None, R)], "peor5_promedio": r2(np.sort(y[:, 0])[:max(1, len(y) // 20)].mean()), "alarma_a_pct": r2(np.median(y[:, 4]), 1), "saltan": r2(y[:, 5].mean() * 100, 0), "ruedas": r2(y[:, 3].mean(), 0), "neto_por_riesgo": r2(y[:, 6].mean(), 3), "peor5_por_riesgo": r2(np.sort(y[:, 6])[:max(1, len(y) // 20)].mean())})
    return res


def main():
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400)); R = np.random.default_rng(20261231); res = []
    for nom, us, rg in (("CEDEARS", ced, "10y"), ("SP500", set(g5) - set(ced) - {"BRK.B", "GOOG"}, "max"), ("SP400", set(g4) - set(ced) - set(g5), "max")):
        fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", rg) if x["fecha"] >= "2002"]; P, tks = PP.panel({t: z for t, v in bajar(sorted(us), rg).items() if len(z := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe)
        sale(nom, {"papeles": len(tks), "desde": fe[0], "hasta": fe[-1]}); Z.verificar(P); res.append(examinar(nom, P, fe, I.fabrica(P), R))
    for n in ("X1.5", "X2", "VWAP"):
        c = [x[n] for x in res]; f = {"1_mejor": bool(all(x["dif"] > 0 for x in c) and any(x["rango"][0] > 0 for x in c)), "2_nunca_peor": bool(all(x["rango"][1] > 0 for x in c)), "3_por_riesgo": bool(all(x["por_riesgo"] >= 0 for x in c))}; sale("VARA", n, {**f, "pasa": all(f.values())})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
