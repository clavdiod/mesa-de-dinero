"""30/12/2026 (Clau): el gap de 6% a 60 ruedas contra el de hoy, en empresas medianas de EE.UU. que no se usaron para elegirlo.
SOLO PRUEBA, fuentes públicas (Yahoo, Wikipedia, data912): sin IOL, IA ni base de la mesa. NO mezclar en main. Definido ANTES de mirar.

Papeles: S&P 400 de hoy, sin CEDEARs ni S&P 500, desde 2002. NUEVA: salto 6%, volumen 2,5 veces, 60 ruedas. HOY: salto 4%, volumen 2,5, a 20 ruedas (plazo que
  figura en la mesa) y a 60 (el que el Cazador suele elegir solo). Lo demás es igual. Compra a la apertura siguiente; 1,2% de comisión.
Ventaja = ganancia neta por compra menos el promedio del grupo en las mismas ruedas (sin comisión). Rangos 95% sorteando trimestres enteros.
Vara, las cuatro:
  1 GANA: la ventaja de NUEVA tiene el rango entero arriba de cero.
  2 ESTABLE: es positiva en al menos 2 de los 3 tercios por fecha, y sin las 5 mejores compras.
  3 MEJOR QUE HOY A 60: NUEVA menos HOY@60, con el rango entero arriba de cero.
  4 MEJOR QUE HOY A 20, por rueda invertida (ventaja/60 contra ventaja/20): rango entero arriba de cero.
Informa: S&P 600 (empresas chicas), volumen 3,5, saltos de 5, 8 y 10%, costo doble y ventaja sin comisión.
Límites: solo empresas que hoy están en el índice; sin dividendos, alarmas, filtros ni Comité; no son CEDEARs, así que muestra si la idea generaliza, no cuánto rendiría.
"""
import io, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_ida_vuelta as I
from probar_ida_vuelta import COSTO, INI, PP, fp, partes, preparar, r2, sale, t_trim, ubicar, unicas


def sorteo(a, b, R, n=5000):
    """Rango 95% de media(a) - media(b); a, b = (valores, trimestre)."""
    N = max(a[1].max(), b[1].max() if b else 0) + 1; w = R.multinomial(N, np.full(N, 1 / N), n).astype(float)
    me = lambda x, q: (w @ np.bincount(q, x, N)) / np.maximum(w @ np.bincount(q, minlength=N), 1)
    return [r2(v) for v in np.percentile(me(*a) - (me(*b) if b else 0), [2.5, 97.5])]


def lista(url):
    from mesa.datos.gratis import _S
    tx = _S.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (prueba personal)"}).text
    for t in pd.read_html(io.StringIO(tx)):
        c = [x for x in t.columns if str(x).strip().lower() in ("symbol", "ticker symbol", "ticker")]
        if c and len(t) > 300: return sorted({str(x).strip().upper() for x in t[c[0]]})
    raise SystemExit("sin lista: " + url)


def examinar(nom, P, fe, vara):
    T = len(fe); ps = partes(T, INI); Fs, G = preparar(P, (20, 60), "O", 0.0); S = I.fabrica(P)["cazador_gap"]; R = np.random.default_rng(20261230)
    tri = np.array([int(f[:4]) * 4 + (int(f[5:7]) - 1) // 3 for f in fe]); tri -= tri.min(); X = {}
    sale(nom, {"papeles": P["C"].shape[1], "partes": [[fe[a], fe[b - 1]] for a, b in ps]})
    for s, v, h in ((.06, 2.5, 60), (.04, 2.5, 60), (.04, 2.5, 20), (.06, 2.5, 20), (.06, 3.5, 60), (.05, 2.5, 60), (.08, 2.5, 60), (.10, 2.5, 60)):
        M = S(s, v).copy(); M[:INI] = False; d, j = unicas(M, Fs[h], h); g = Fs[h][d, j] - COSTO; x = g - G[h][d]; k = ubicar(d, h, ps); X[(s, v, h)] = (x, tri[d])
        sale(nom, {"salto": s, "volumen": v, "ruedas": h, "n": len(d), "neto": r2(g.mean()), "mediana": r2(np.median(g)), "ganan_pct": r2((g > 0).mean() * 100, 0), "fp": r2(fp(g)), "ventaja": r2(x.mean()), "rango": sorteo(X[(s, v, h)], None, R),
                   "t": t_trim(x, d, fe), "sin_comision": r2(x.mean() + COSTO), "costo_doble": r2(x.mean() - COSTO), "sin_5_mejores": r2(np.sort(x)[:-5].mean()), "tercios": [r2(x[k == i].mean()) for i in range(3)], "n_tercios": [int((k == i).sum()) for i in range(3)]})
    a, b, c = X[(.06, 2.5, 60)], X[(.04, 2.5, 60)], X[(.04, 2.5, 20)]; ga = sorteo(a, None, R); ab = sorteo(a, b, R); ac = sorteo((a[0] / 3, a[1]), c, R)
    M = S(.06, 2.5).copy(); M[:INI] = False; d, j = unicas(M, Fs[60], 60); k = ubicar(d, 60, ps); te = [a[0][k == i].mean() for i in range(3)]
    v = {"1_gana": ga[0] > 0, "2_estable": sum(z > 0 for z in te) >= 2 and np.sort(a[0])[:-5].mean() > 0, "3_mejor_que_hoy_60": ab[0] > 0, "4_mejor_que_hoy_20": ac[0] > 0}
    sale(nom, "VARA" if vara else "INFORMA", {"nueva_menos_hoy60": [r2(a[0].mean() - b[0].mean()), ab], "por_20_ruedas_nueva_menos_hoy20": [r2(a[0].mean() / 3 - c[0].mean()), ac], **{q: bool(z) for q, z in v.items()}, "pasa": bool(all(v.values()))})


def main():
    from mesa.datos import gratis
    def bajar(tks):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "max"), tks)) if len(v) > 320}
    w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4, g6 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400)), lista(w.format(600))
    fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas largas")
    for nom, us, vara in (("SP400", set(g4) - set(ced) - set(g5), True), ("SP600", set(g6) - set(g4) - set(ced) - set(g5), False)):
        P, _ = PP.panel({t: z for t, v in bajar(sorted(us)).items() if len(z := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe); examinar(nom, P, fe, vara)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
