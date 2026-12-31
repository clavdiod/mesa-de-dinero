"""31/12/2026 (Clau, "para comprar, solo estas 4 formas", tweet de @piru4o sobre oro en velas de pocos minutos). SOLO PRUEBA, en velas DIARIAS.
Fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.
La forma B (quiebre, vuelta al nivel y apoyo) ya se probó el 28/12 (rama claude/prueba-quiebre-vuelta) y no se repite.

Definido ANTES de mirar resultados; no se ajusta. Piso = mínimo de las 5 ruedas anteriores y las 5 siguientes: recién se conoce 5 ruedas después.
A DOBLE_PISO = dos pisos separados 10 a 60 ruedas, a 3% o menos uno del otro; el primero es el mínimo de 60 ruedas; el techo del medio está 5% o más arriba. Compra en el primer
  cierre arriba de ese techo, hasta 40 ruedas después del segundo piso, si antes no cerró debajo de los pisos.
C MEDIA_20 = la media de 20 sube (contra 5 ruedas antes), las 5 ruedas previas cerraron arriba, y hoy el papel la toca, cierra arriba y con vela en suba.
D TERCER_TOQUE = línea por dos pisos ascendentes separados 10 a 80 ruedas, sin cierres debajo desde el primero; después del segundo se alejó 5% o más; hoy (hasta 60 ruedas después)
  llega a 1% o menos de la línea, cierra arriba y con vela en suba. Solo el primer toque.
Compra en la apertura siguiente. Un caso por papel cada 20 ruedas. 1,2% ida y vuelta.
SENAL = vender a 20 ruedas (60 informa). PLAN (informa) = alarma dentro del día en el piso de la forma, nunca a más de 8%, sin objetivo, hasta 60 ruedas.
Exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2003. Argentinas (dólares CCL, US$ 100.000 por día, al cierre) y oro (GLD, contra un día cualquiera) informan.
VARA, por forma: SENAL a 20 ruedas, neto, contra el promedio del grupo en las mismas ruedas, con rango 99% (son tres formas) por semestres sobre cero en los DOS.
Agregado DESPUÉS de la primera corrida (control, no para elegir el mejor número): TOQUE_ESPERA = igual que D, pero si el toque cae en vela roja espera hasta 5 ruedas la primera vela en
  suba sin cierres debajo de la línea. La D original descarta esos casos.
Testigo: el mercado inventado (--inventado) no tiene que pasar. Límites: velas diarias, no de minutos; solo papeles que hoy existen."""
import csv, io, json, os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_elliott as E
import probar_permutacion as PP
r2, COM, K = A.r2, 1.2, 5


def buscar(o, h, l, c):
    """{forma: [(rueda de la señal, piso de la alarma)]}"""
    T = len(c); S = lambda x, n, f: getattr(pd.Series(x).rolling(n, min_periods=n), f)().to_numpy(); out = {"DOBLE_PISO": [], "MEDIA_20": [], "TERCER_TOQUE": [], "TOQUE_ESPERA": []}
    lo60 = S(l, 60, "min"); pisos = np.flatnonzero((l == pd.Series(l).rolling(2 * K + 1, center=True).min().to_numpy()) & (h > l))
    m = S(c, 20, "mean"); arriba = S((c > m).astype(float), 5, "sum")
    for t in range(30, T):
        if m[t] > m[t - 5] and arriba[t - 1] == 5 and l[t] <= m[t] < c[t] and c[t] > o[t]: out["MEDIA_20"].append((t, l[t]))
    for n, b in enumerate(pisos):
        for a in pisos[:n][::-1]:
            g = b - a
            if g > 80: break
            if g < 10: continue
            if g <= 60 and abs(l[b] / l[a] - 1) <= .03 and l[a] <= lo60[a]:
                te, pi = h[a + 1:b].max(), min(l[a], l[b])
                if te / max(l[a], l[b]) - 1 >= .05 and c[a:b + 1].max() <= te:
                    q = b + 1 + np.flatnonzero((c[b + 1:b + 41] > te) | (c[b + 1:b + 41] < pi))[:1]
                    if len(q) and c[q[0]] > te: out["DOBLE_PISO"].append((max(q[0], b + K), pi))
            if l[b] > l[a]:
                x = np.arange(a, min(b + 61, T)); r = l[a] + (l[b] - l[a]) / g * (x - a); cc = c[a:len(x) + a]; roto = np.flatnonzero(cc < r)
                fin = roto[0] if len(roto) else len(x)
                if fin <= g + K: continue
                lejos = np.maximum.accumulate(np.where(np.arange(len(x)) > g, h[a:len(x) + a] / r, 0)) >= 1.05
                toca = np.flatnonzero((np.arange(len(x)) > g + K) & np.concatenate([[False], lejos[:-1]]) & (l[a:len(x) + a] <= r * 1.01) & (np.arange(len(x)) < fin))[:1]
                if len(toca) and c[a + toca[0]] > o[a + toca[0]]: out["TERCER_TOQUE"].append((a + toca[0], l[a + toca[0]]))
                if len(toca):
                    y = a + toca[0]; ve = y + np.flatnonzero(c[y:min(y + 6, a + fin)] > o[y:min(y + 6, a + fin)])[:1]
                    if len(ve): out["TOQUE_ESPERA"].append((ve[0], l[y:ve[0] + 1].min()))
    return {k: [(t, p) for t, p in sorted(set(v)) if t < T] for k, v in out.items()}


def rango(x, s, R, n=4000):
    u, z = np.unique(s, return_inverse=True); a, c = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (n, len(u)))
    return [r2(q) for q in np.percentile(a[k].sum(1) / c[k].sum(1), [.5, 99.5])]


def medir(nom, P, fe, desde="0"):
    O, H, L, C = (P[k] for k in "OHLC"); T, N = C.shape; R = np.random.default_rng(20261231); a0 = max(261, int(np.searchsorted(fe, desde))); V, S = {}, {}
    en = P[PP.OPC["entrada"]]; ci = PP.OPC["entrada"] == "C"; F = PP.futuro(P, 20); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    with np.errstate(all="ignore"): G = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / PP.atras(C, 1) - 1, -.6, .6), axis=1))).cumsum())
    def dice(k, g, i, t):
        g, i, t = np.array(g, float), np.array(i), np.array(t); n = g - COM; x = n - (G[t] / G[i] - 1) * 100
        o = {"casos": len(g), "ganan_pct": r2((n > 0).mean() * 100), "neto": r2(n.mean()), "contra_grupo": r2(x.mean()), "rango99_grupo": rango(x, sem[i], R), "sin_comision_contra_grupo": r2(x.mean() + COM),
             "ruedas": r2(np.median(t - i)), "peor5": r2(A.peor(n)), "mejor": r2(n.max())}
        print("@@", nom, k, json.dumps(o), flush=True); return o
    for j in range(N):
        v = np.flatnonzero(np.isfinite(C[:, j]))
        if len(v) < 320: continue
        b = v[0]
        for tp, xs in buscar(O[b:, j], H[b:, j], L[b:, j], C[b:, j]).items():
            u = -99
            for t, p in xs:
                t += b
                if t >= a0 and t < T - 63 and t - u >= 20 and np.isfinite(F[t, j]): S.setdefault(tp, []).append((t, j, p)); u = t
    for tp in ("DOBLE_PISO", "MEDIA_20", "TERCER_TOQUE", "TOQUE_ESPERA"):
        w = S.get(tp, []); V[tp] = False
        if len(w) < 40: print("@@", nom, tp, {"pocos": len(w)}, flush=True); continue
        d, j = np.array([x[0] for x in w]), np.array([x[1] for x in w])
        for h in (20, 60):
            o = dice(f"{tp} SENAL {h}", (C[d + h, j] / en[d + 1, j] - 1) * 100, d, d + h)
            if h == 20: V[tp] = o["rango99_grupo"][0] > 0
        r = [(E.plan(en[t + 1, x], O[:, x], H[:, x], L[:, x], C[:, x], t + 1 + ci, p, np.inf, True, ci), t) for t, x, p in w]; r = [(y, t) for y, t in r if y]
        dice(f"{tp} PLAN", [y[0] for y, _ in r], [t for _, t in r], [y[1] for y, _ in r])
    return V


def oro(x):
    o, h, l, c = (np.array([q[k] for q in x], float) for k in "ohlc"); T = len(c)
    for hh in (20, 60):
        base = (c[hh:] / np.append(o[1:], np.nan)[:T - hh] - 1) * 100
        for tp, xs in buscar(o, h, l, c).items():
            d, u = [], -99
            for t, _ in xs:
                if t < T - hh and t - u >= 20: d.append(t); u = t
            if d: print("@@ ORO", tp, hh, {"casos": len(d), "neto": r2(base[d].mean() - COM), "cualquier_dia_sin_comision": r2(np.nanmean(base)), "ventaja_neta": r2(base[d].mean() - COM - np.nanmean(base))}, flush=True)


def inventado():
    R = np.random.default_rng(2); T, N = 5000, 120; m = R.normal(.0003, .009, (T, 1)) + R.normal(0, .016, (T, N)); C = 50 * np.exp(m.cumsum(0)); O = np.vstack([C[:1], C[:-1]]) * np.exp(R.normal(0, .003, (T, N)))
    a = np.abs(R.normal(0, .007, (2, T, N))); P = {"O": O, "H": np.maximum(O, C) * np.exp(a[0]), "L": np.minimum(O, C) * np.exp(-a[1]), "C": C, "V": np.ones((T, N))}
    print("@@ VARA INVENTADO", medir("INVENTADO", P, [str(x)[:10] for x in pd.bdate_range("2004-01-01", periods=T)]))


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; SE = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))}
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}; V = {}
    for nom, u, des in (("CEDEARS", ced, "2016-12-27"), ("SP500", sorted(SE - set(ced) - {"BRK.B", "GOOG"}), "0")):
        P, tk = PP.panel(lim(A.bajar(u, "max")), fe); print("@@", nom, "papeles", len(tk), flush=True); V[nom] = medir(nom, P, fe, des)
    print("@@ VARA", V, {k: all(v[k] for v in V.values()) for k in V["SP500"]}, flush=True); oro(gratis.yahoo_ohlcv("GLD", "max"))
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    P, tk = PP.panel(acc, fa); PP.OPC.update(entrada="C", monto=1e5); print("@@ ARGENTINAS papeles", len(tk), flush=True); medir("ARGENTINAS", P, fa)


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
