"""31/12/2026 (Clau, plan "Swing Niveshak 2027" que pasó por un tweet de @jasoniba95): el plan ENTERO, con sector fuerte primero. SOLO PRUEBA.
Fuentes públicas (Yahoo, data912, lista del S&P 500 con su sector): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Todo se decide con el cierre.
SECTOR = el papel está en uno de los 3 sectores (de 11) que más subieron en 60 ruedas (mediana de sus papeles). FUERTE = está entre los 3 de cada 10 que más subieron en
  60 ruedas y a 20% o menos de su máximo de 52 semanas.
ARMADO = subió 30% o más dentro de las 60 ruedas previas a la base; base de 10 ruedas con rango de 10% o menos y volumen medio menor al de las 50 previas; hoy
  cierra arriba del máximo de la base con volumen de 1,5 veces el normal. MERCADO = SPY arriba de sus medias de 10 y 20.
PLAN: compra en la apertura siguiente, salvo que abra 7% o más arriba de la línea. Alarma dentro del día a 4%; con +5% sube a la compra; vende un tercio a +15% y el resto en la
  apertura siguiente al primer cierre debajo de la media de 10. Hasta 60 ruedas. 1,2% ida y vuelta.
Compras: COMPLETO (sector, fuerte, armado y mercado); SIN_SECTOR; SOLO_SECTOR_FUERTE = sector y fuerte, sin armado (uno por papel cada 20 ruedas), a 20 y 60 ruedas, sin alarma.
Exámenes: CEDEARs de empresas del S&P 500 desde 12/2016 y S&P 500 fuera de CEDEARs desde 2003. Rango 95% por semestres.
VARA: PASA el plan = COMPLETO, neto, contra el promedio del grupo en las mismas ruedas con rango sobre cero en los DOS. PASA el sector = SOLO_SECTOR_FUERTE a 60 ruedas, igual vara.
Límites: sector y lista de hoy; sin base de recién llegadas a la bolsa, sin entrada dentro del día, sin balances (ya probado el 29/12), solo papeles que hoy existen."""
import csv, io, json, os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
r2, COM, HP = A.r2, 1.2, 60
rol, atras = PP.rol, PP.atras


def senales(P, sec, spy):
    H, L, C, V = (P[k] for k in "HLCV"); N = C.shape[1]; s = pd.Series(spy)
    with np.errstate(all="ignore"):
        r60 = np.where(V > 0, C / atras(C, 60) - 1, np.nan); us = sorted(set(sec)); M = np.column_stack([np.nanmedian(np.where(np.array(sec) == u, r60, np.nan), axis=1) for u in us])
        n = np.column_stack([np.isfinite(r60[:, np.array(sec) == u]).sum(1) for u in us]); M = np.where(n >= 5, M, np.nan); rk = pd.DataFrame(M).rank(axis=1, ascending=False).to_numpy(); S = rk[:, [us.index(x) for x in sec]] <= 3
        F = (pd.DataFrame(r60).rank(axis=1, pct=True).to_numpy() > .7) & (C >= .8 * rol(H, 252, "max"))
        bh, bl = atras(rol(H, 10, "max"), 1), atras(rol(L, 10, "min"), 1); corrida = atras(rol(H, 10, "max"), 1) / atras(rol(L, 60, "min"), 11) - 1
        AR = (corrida >= .3) & (bh / bl - 1 <= .1) & (atras(rol(V, 10, "mean"), 1) < atras(rol(V, 50, "mean"), 11)) & (C > bh) & (V >= 1.5 * atras(rol(V, 50, "mean"), 1))
        mk = ((s > s.rolling(10).mean()) & (s > s.rolling(20).mean())).to_numpy()[:, None]
    return {"COMPLETO": S & F & AR & mk, "SIN_SECTOR": F & AR & mk, "SOLO_SECTOR_FUERTE": S & F}, bh


def plan(o, h, l, c, m10, a, linea):
    """Compra en la apertura de `a`. (bruto %, rueda de salida del resto) o None si abre 7% o más arriba de la línea."""
    e = o[a]
    if e >= linea * 1.07: return None
    st, parte, sube = e * .96, None, False
    for t in range(a, a + HP):
        if l[t] <= st:  # la alarma antes que el objetivo: lo menos favorable del día
            x = min(o[t], st) if t > a else st; r = x / e - 1; return ((r if parte is None else (parte + 2 * r) / 3) * 100, t)
        if parte is None and h[t] >= e * 1.15: parte = max(o[t], e * 1.15) / e - 1 if t > a else .15
        if h[t] >= e * 1.05: st = max(st, e)
        if c[t] < m10[t] and t + 1 < a + HP: r = o[t + 1] / e - 1; return ((r if parte is None else (parte + 2 * r) / 3) * 100, t + 1)
    r = c[a + HP - 1] / e - 1; return ((r if parte is None else (parte + 2 * r) / 3) * 100, a + HP - 1)


def rango(x, s, R, n=4000):
    u, z = np.unique(s, return_inverse=True); a, c = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (n, len(u)))
    return [r2(q) for q in np.percentile(a[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def medir(nom, P, sec, spy, fe, desde="0"):
    O, H, L, C = (P[k] for k in "OHLC"); T = len(C); R = np.random.default_rng(20261231); S, bh = senales(P, sec, spy); m10 = rol(C, 10, "mean"); a0 = max(261, int(np.searchsorted(fe, desde))); V = {}
    with np.errstate(all="ignore"): G = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum())
    sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); F = PP.futuro(P, 20)
    def dice(k, g, i, t):
        g, i, t = np.array(g, float), np.array(i), np.array(t); n = g - COM; x = n - (G[t] / G[i] - 1) * 100
        o = {"compras": len(g), "ganan_pct": r2((n > 0).mean() * 100), "neto": r2(n.mean()), "rango95": rango(n, sem[i], R), "contra_grupo": r2(x.mean()), "rango95_grupo": rango(x, sem[i], R), "sin_comision_contra_grupo": r2(x.mean() + COM), "ruedas": r2(np.median(t - i)), "peor": r2(n.min()), "mejor": r2(n.max())}
        print("@@", nom, k, json.dumps(o), flush=True); return o
    for k, s in S.items():
        s = s.copy(); s[:a0] = False; s[T - HP - 3:] = False; d, j = PP.unicas(s, F, 20 if k == "SOLO_SECTOR_FUERTE" else 10)
        if k == "SOLO_SECTOR_FUERTE":
            for h in (60, 20): o = dice(f"{k} {h}", (C[d + h, j] / O[d + 1, j] - 1) * 100, d, d + h); V.setdefault("sector", o["rango95_grupo"][0] > 0)
            continue
        w = [(plan(O[:, q], H[:, q], L[:, q], C[:, q], m10[:, q], i + 1, bh[i, q]), i) for i, q in zip(d, j)]; w = [(p, i) for p, i in w if p]
        if len(w) < 40: print("@@", nom, k, {"pocas": len(w)}, flush=True); V.setdefault("plan", False); continue
        o = dice(k, [p[0] for p, _ in w], [i for _, i in w], [p[1] for p, _ in w]); V.setdefault("plan", o["rango95_grupo"][0] > 0)
    return V


def main():
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; fe = [x["fecha"] for x in sp]; spy = [x["c"] for x in sp]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; SE = {r["Symbol"]: r["GICS Sector"] for r in csv.DictReader(io.StringIO(tx))}
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}; V = {}
    for nom, u, des in (("CEDEARS", [t for t in ced if t in SE], "2016-12-27"), ("SP500", sorted(set(SE) - set(ced) - {"BRK.B", "GOOG"}), "0")):
        P, tk = PP.panel(lim(A.bajar(u, "max")), fe); print("@@", nom, "papeles", len(tk), flush=True); V[nom] = medir(nom, P, [SE[t] for t in tk], spy, fe, des)
    print("@@ VARA", V, {k: all(v[k] for v in V.values()) for k in ("plan", "sector")})


if __name__ == "__main__": main()
