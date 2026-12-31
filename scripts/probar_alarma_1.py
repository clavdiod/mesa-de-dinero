"""31/12/2026 (Clau, hilo de @jhunjhunwala_b sobre el campeón Martin Luk): comprar el retroceso de una líder con la alarma pegada (1%). SOLO PRUEBA.
Fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
Señal (al cierre): líder = subió en 60 ruedas más que 8 de cada 10 papeles del examen; medias exponenciales 9 > 21 > media de 50; el mínimo del día toca la zona
  de las medias 9 y 21, y cierra arriba de la de 21 y de su apertura. Un caso por papel cada 10 ruedas. Compra en la apertura siguiente.
Alarma DENTRO del día (la más favorable: vende justo ahí, o en la apertura si abre más abajo) a 1%, 3% y 8% de la compra. Si no salta, vende en la apertura
  siguiente al primer cierre debajo de la media de 21, o a las 60 ruedas. Comisión 1,2%; se muestra también sin comisión.
Exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002.
Medida: neto por compra; contra el promedio del grupo en las mismas ruedas; en R (ganancia neta / plata arriesgada = alarma + comisión). Rango 95% por semestres.
VARA: PASA = la alarma de 1%, neta, gana con rango sobre cero Y le gana al grupo con rango sobre cero, en los DOS exámenes.
Límites: no están el disparo dentro del día, los 7 armados del video ni su ojo; solo papeles que hoy existen; en Cocos no hay alarma automática (solo Límite y Mercado)."""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
r2, HP, COM = A.r2, 60, 1.2


def senal(P):
    O, L, C = P["O"], P["L"], P["C"]; df = pd.DataFrame(C); em = lambda n: df.ewm(span=n, adjust=False, min_periods=n).mean().to_numpy(); e9, e21 = em(9), em(21)
    with np.errstate(all="ignore"):
        r = pd.DataFrame(C / PP.atras(C, 60) - 1).where(P["V"] > 0).rank(axis=1, pct=True).to_numpy()
        return (r > .8) & (e9 > e21) & (e21 > PP.rol(C, 50, "mean")) & (L <= e9) & (C > e21) & (C > O), e21


def operar(P, e21, i, j, al):
    """(bruto %, rueda de salida, saltó la alarma). Compra en la apertura de i+1."""
    O, L, C = P["O"][:, j], P["L"][:, j], P["C"][:, j]; a, b = i + 1, i + 1 + HP; e = O[a]; st = e * (1 - al / 100)
    bajo = np.flatnonzero(L[a:b] <= st); bc = np.flatnonzero(C[a:b - 1] < e21[a:b - 1, j])
    t1 = a + bajo[0] if len(bajo) else 10 ** 9; t2 = a + bc[0] + 1 if len(bc) else b
    if t1 <= t2 and not (t1 == t2 and t2 < b): return (min(O[t1], st) / e - 1) * 100 if t1 > a else -al, t1, True
    return (O[t2] / e - 1) * 100, t2, False


def rango(x, s, R, n=4000):
    u, z = np.unique(s, return_inverse=True); a, c = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (n, len(u)))
    return [r2(q) for q in np.percentile(a[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def medir(nom, P, fe, desde="0"):
    C = P["C"]; T = len(C); R = np.random.default_rng(20261231); S, e21 = senal(P); a = max(261, int(np.searchsorted(fe, desde))); S[:a] = False; S[T - HP - 3:] = False
    d, j = PP.unicas(S, PP.futuro(P, 20), 10); sem = np.array([int(fe[i][:4]) * 2 + (int(fe[i][5:7]) > 6) for i in d]); out = {}
    with np.errstate(all="ignore"): G = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / PP.atras(C, 1) - 1, -.6, .6), axis=1))).cumsum())
    for al in (1, 3, 8):
        w = [operar(P, e21, i, k, al) for i, k in zip(d, j)]; g, t, sal = (np.array(z) for z in zip(*w)); grupo = (G[t] / G[d] - 1) * 100; n = g - COM; q = n > 0
        out[al] = o = {"compras": len(g), "papeles": len(set(j)), "ganan_pct": r2(q.mean() * 100), "ganan_sin_comision_pct": r2((g > 0).mean() * 100), "salto_alarma_pct": r2(sal.mean() * 100), "neto": r2(n.mean()), "rango95": rango(n, sem, R),
                       "sin_comision": r2(g.mean()), "rango95_sin_comision": rango(g, sem, R), "contra_grupo": r2((n - grupo).mean()), "rango95_grupo": rango(n - grupo, sem, R), "R_neto": r2((n / (al + COM)).mean()), "R_sin_comision": r2((g / al).mean()),
                       "ganadora_media": r2(n[q].mean()), "perdedora_media": r2(n[~q].mean()), "peor": r2(n.min()), "ruedas_mediana": r2(np.median(t - d)), "sin_el_2pct_mejor": r2(np.sort(n)[:int(len(n) * .98)].mean())}
        print("@@", nom, f"alarma {al}%", json.dumps(o), flush=True)
    return out[1]["rango95"][0] > 0 and out[1]["rango95_grupo"][0] > 0


def main():
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); V = []
    for nom, tk, des in (("CEDEARS", ced, "2016-12-27"), ("SP500", otras, "0")): P, _ = PP.panel(lim(A.bajar(tk, "max")), spy); V.append(bool(medir(nom, P, spy, des)))
    print("@@ VARA", V, "PASA", all(V))


if __name__ == "__main__": main()
