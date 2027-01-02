"""02/01/2027: ampliación del indicio de probar_loma_pico.py (B2). Con tres o más reglas prendidas a la vez (últimas 5 ruedas), a 60 ruedas la compra le ganó
a las que tenían una sola: CEDEARs +1,08 (t 2,03) y S&P 500 +0,48 (t 1,91). Esa comparación NO era la vara de la primera prueba (era con dos o más, y no pasó):
es un indicio elegido después de mirar. SOLO PRUEBA, Yahoo, sin IOL, IA, base ni secretos. NO mezclar en main.

Definido ANTES de mirar S&P 400 y S&P 600 (papeles que no se usaron en la primera prueba). Mismas reglas, mismos valores, comisión 1,2%.
SE CONFIRMA si en los dos: (a) tres o más menos una es positiva, con t >= 2 en al menos uno (por trimestres), y (b) sigue positiva contra PARES: papeles que ese día
  tenían parecida suba de 12 meses y parecida volatilidad (3 x 3 grupos). Si (b) falla, el efecto era solo comprar lo que ya subía o lo más movido.
SIRVE PARA COMPRAR si además tres o más le gana al grupo con la comisión descontada.
CEDEARs y S&P 500 se repiten solo para informar. También por mitades y a 20 ruedas (informa).
Las reglas son las seis con cuenta propia en todos los grupos (sin pánico con balances, para que sea igual en los cuatro).
Límite: solo papeles que hoy están en cada índice; en empresas chicas ese sesgo es más grande.
"""
import csv, io, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import probar_ida_vuelta as IV
import probar_loma_pico as L
import probar_permutacion as PP
from probar_ida_vuelta import COSTO, INI, atras, r2, rol, sale, t_trim, unicas

REG = ["cazador_gap", "cazador_maximo52", "cazador_tendencia", "cazador_contraccion", "wallstreet", "historia_acompana"]


def pares(P, F):
    """Promedio de F entre los papeles del mismo día con parecida suba de 12 meses y parecida volatilidad de 60 ruedas."""
    C = P["C"]
    with np.errstate(all="ignore"): a = atras(C, 21) / atras(C, 252) - 1; v = rol(np.nan_to_num(C / atras(C, 1) - 1), 60, "std")
    v = np.where(np.isfinite(C), v, np.nan); t = lambda X: np.ceil(pd.DataFrame(np.where(np.isfinite(F), X, np.nan)).rank(axis=1, pct=True).to_numpy() * 3)
    g = (t(a) - 1) * 3 + t(v); out = np.full_like(F, np.nan)
    for k in range(1, 10):
        q = g == k; n = q.sum(1); s = np.where(q, F, 0).sum(1); m = np.where(n >= 4, s / np.maximum(n, 1), np.nan); out = np.where(q, m[:, None], out)
    return out


def main(cual):
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    ced = PP.universo("cedears"); desde = "2002"
    if cual == "cedears": xs, r, desde = ced, "10y", "2000"
    elif cual == "sp500":
        tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; xs, r = {x["Symbol"] for x in csv.DictReader(io.StringIO(tx))}, "max"
    else:
        tx = gratis._S.get(f"https://en.wikipedia.org/wiki/List_of_S%26P_{cual[2:]}_companies", timeout=30, headers={"User-Agent": "MesaDeDinero research (uso personal)"}).text
        xs, r = set(next(t for t in pd.read_html(io.StringIO(tx)) if "Symbol" in t.columns)["Symbol"].astype(str)), "max"
    if cual != "cedears": xs = set(xs) - set(ced) - {"BRK.B", "GOOG"}
    fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", r) if x["fecha"] >= desde]; L.FE = fe
    P, tks = PP.panel({t: w for t, v in bajar(sorted(xs), r).items() if len(w := [x for x in v if x["fecha"] >= desde]) > 320}, fe)
    la = [pd.Series(dict(gratis.yahoo(x, r)), dtype=float).reindex(fe).ffill().to_numpy() for x in ("SPY", "^VIX", "^TNX")]
    S = L.senales(P, la); se = {}
    for k in REG: M = np.asarray(S[k](*L.centro(k)[:-1]), bool).copy(); M[:INI] = False; se[k] = M
    n = sum((pd.DataFrame(M.astype(float)).rolling(5, min_periods=1).max().to_numpy() > 0).astype(int) for M in se.values()); al = np.any(list(se.values()), axis=0)
    Fs, G = IV.preparar(P, (20, 60), "O", 0.0); med = INI + (len(fe) - INI) // 2
    sale(cual, {"papeles": len(tks), "desde": fe[INI], "hasta": fe[-1]})
    for h in (60, 20):
        F = Fs[h]; B = pares(P, F); o = {"plazo": h}; z = {}
        for q, M in (("una", al & (n == 1)), ("dos", al & (n == 2)), ("tres_o_mas", al & (n >= 3)), ("cuatro_o_mas", al & (n >= 4))):
            d, j = unicas(M, F, h); x = F[d, j]; y = x - G[h][d] - COSTO; w = x - B[d, j]; b = np.isfinite(w); z[q] = (d, y, d[b], w[b])
            o[q] = {"n": len(d), "neto": r2(x.mean() - COSTO), "contra_grupo_neto": r2(y.mean()), "t": t_trim(y, d, fe), "contra_pares_sin_comision": r2(w[b].mean()), "t_pares": t_trim(w[b], d[b], fe)}
        for q in ("dos", "tres_o_mas", "cuatro_o_mas"):
            a, u = z[q], z["una"]; o[q + "-una"] = {"grupo": L.dif_t(a[:2], u[:2]), "pares": L.dif_t(a[2:], u[2:])}
            if q == "tres_o_mas":
                for nom, f in (("primera_mitad", lambda d: d < med), ("segunda_mitad", lambda d: d >= med)): o[q + "-una"][nom] = L.dif_t((a[0][f(a[0])], a[1][f(a[0])]), (u[0][f(u[0])], u[1][f(u[0])]))
        sale(cual, o)


if __name__ == "__main__":
    t0 = time.time(); main(sys.argv[1]); print("segundos", round(time.time() - t0))
