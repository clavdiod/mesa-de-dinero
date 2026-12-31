"""31/12/2026 (Clau, indicador "QuantEdge Elliott V6.1" de un tweet de @Kmanoj72152325; Elliott también está en el libro de Ruarte): ondas de Elliott. SOLO PRUEBA.
Versión propia con las reglas públicas de Elliott (el código del autor no se vio). Fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
GIRO = máximo (mínimo) de las K ruedas anteriores y las K siguientes: recién se conoce K ruedas después. K = 12 (la demora que muestra el panel del autor); K = 5 informa.
ONDA 3 = giros piso0, techo1, piso2: piso0 es el mínimo de 60 ruedas, piso2 queda arriba de piso0 y devuelve entre 38,2% y 78,6% de la onda 1. Se compra cuando, con piso2 ya
  conocido, el cierre está arriba de techo1 (hasta 60 ruedas después, y si antes no cerró debajo de piso2).
ONDA 5 = piso0, techo1, piso2, techo3, piso4: piso2 > piso0, techo3 > techo1, piso4 > techo1, onda 3 no menor que la onda 1. Compra cuando el cierre pasa techo3.
FIN (aviso de venta) = cinco ondas cumplidas y techo5 > techo3 ya conocido: ¿después el papel rinde menos que el grupo? Sin costo.
PLAN = compra en la apertura siguiente; alarma dentro del día en piso2 (piso4), nunca a más de 8%; vende todo en piso2 + 1,618 x onda 1 (piso4 + onda 1). Hasta 60 ruedas.
PLAN_AUTOR = igual, sin el tope de 8%. SENAL = sin alarma ni objetivo, a 20 y 60 ruedas. 1,2% ida y vuelta. Un caso por papel cada 10 ruedas.
Exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2003. Argentinas (dólares CCL, US$ 100.000 por día, al cierre) solo informa. Rango 95% por semestres.
VARA: PASA para comprar = ONDA 3, K 12, PLAN, neto, contra el promedio del grupo en las mismas ruedas, con rango sobre cero en los DOS. PASA para vender = FIN, K 12, a 20 ruedas,
  con rango debajo de cero en los DOS. Lo demás informa y no puede pasar solo.
Testigos: TRAMPOSA (compra en piso2 el mismo día, sin esperar a conocerlo) tiene que dar muy bien; el mercado inventado sin efecto (--inventado) no tiene que pasar.
Límites: Elliott admite varios conteos y acá hay uno solo, mecánico; velas diarias; solo papeles que hoy existen."""
import csv, io, json, os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
r2, COM, HP = A.r2, 1.2, 60


def giros(h, l, k):
    """[(rueda, precio, 1 techo / -1 piso)] alternados, en orden, tal como se van conociendo. Cada elemento: la lista conocida al aparecer ese giro."""
    w = 2 * k + 1; mx = pd.Series(h).rolling(w, center=True).max().to_numpy(); mn = pd.Series(l).rolling(w, center=True).min().to_numpy()
    te, pi = (h == mx) & (h > l), (l == mn) & (h > l); z = []
    for i in np.flatnonzero(te | pi):
        for p, s in ((h[i], 1), (l[i], -1)) if te[i] and pi[i] else (((h[i], 1),) if te[i] else ((l[i], -1),)):
            if z and z[-1][2] == s:
                if (p - z[-1][1]) * s <= 0: continue
                z[-1] = (i, p, s)
            else: z.append((i, p, s))
            yield i, z


def buscar(h, l, c, k):
    """Señales (rueda, piso de la alarma, objetivo) por tipo."""
    T = len(c); lo60 = pd.Series(l).rolling(60, min_periods=60).min().to_numpy(); o = {"ONDA_3": [], "ONDA_5": [], "FIN": [], "TRAMPOSA": []}
    def espera(i, piso, techo):
        for t in range(i + k, min(i + k + HP, T)):
            if c[t] < piso: return None
            if c[t] > techo: return t
    for i, z in giros(h, l, k):
        if z[-1][2] == -1 and len(z) >= 3 and i + k < T:
            (a, p0, _), (_, t1, _), (_, p2, _) = z[-3:]; o1 = t1 - p0
            if np.isfinite(lo60[a]) and p0 <= lo60[a] and p2 > p0 and .382 <= (t1 - p2) / o1 <= .786:
                # que nada haya roto piso2 entre el giro y su confirmación: lo asegura la definición de giro
                t = espera(i, p2, t1); o["TRAMPOSA"].append((i, p2, p2 + 1.618 * o1))
                if t: o["ONDA_3"].append((t, p2, p2 + 1.618 * o1))
        if len(z) >= 5 and z[-1][2] == -1:
            p0, t1, p2, t3, p4 = (x[1] for x in z[-5:])
            if p2 > p0 and t3 > t1 and p4 > t1 and t3 - p2 >= t1 - p0:
                t = espera(i, p4, t3)
                if t: o["ONDA_5"].append((t, p4, p4 + t1 - p0))
        if len(z) >= 6 and z[-1][2] == 1 and i + k < T:
            p0, t1, p2, t3, p4, t5 = (x[1] for x in z[-6:])
            if p2 > p0 and t3 > t1 and p4 > t1 and t5 > t3 and t3 - p2 >= min(t1 - p0, t5 - p4): o["FIN"].append((i + k, p4, t5))
    return o


def plan(e, o, h, l, c, a, piso, obj, tope, cierre=False):
    """Compra a `e` en la rueda `a`. (bruto %, salida) o None si ya abrió fuera de los niveles."""
    if e <= piso or e >= obj: return None
    st = max(piso, e * .92) if tope else piso
    for t in range(a, a + HP):
        if l[t] <= st: return (min(o[t], st) if t > a or cierre else st) / e * 100 - 100, t  # la alarma antes que el objetivo
        if h[t] >= obj: return (max(o[t], obj) if t > a or cierre else obj) / e * 100 - 100, t
    return c[a + HP - 1] / e * 100 - 100, a + HP - 1


def rango(x, s, R, n=4000):
    u, z = np.unique(s, return_inverse=True); a, c = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (n, len(u)))
    return [r2(q) for q in np.percentile(a[k].sum(1) / c[k].sum(1), [2.5, 97.5])]


def medir(nom, P, fe, desde="0", ks=(12, 5)):
    O, H, L, C = (P[k] for k in "OHLC"); T, N = C.shape; R = np.random.default_rng(20261231); a0 = max(261, int(np.searchsorted(fe, desde))); V = {}
    en = P[PP.OPC["entrada"]]; F = PP.futuro(P, 20); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    with np.errstate(all="ignore"): G = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / PP.atras(C, 1) - 1, -.6, .6), axis=1))).cumsum())
    def dice(k, g, i, t, com=COM):
        g, i, t = np.array(g, float), np.array(i), np.array(t); n = g - com; x = n - (G[t] / G[i] - 1) * 100
        o = {"casos": len(g), "ganan_pct": r2((n > 0).mean() * 100), "neto": r2(n.mean()), "rango95": rango(n, sem[i], R), "contra_grupo": r2(x.mean()), "rango95_grupo": rango(x, sem[i], R),
             "sin_comision_contra_grupo": r2(x.mean() + com), "ruedas": r2(np.median(t - i)), "peor5": r2(A.peor(n)), "mejor": r2(n.max())}
        print("@@", nom, k, json.dumps(o), flush=True); return o
    for K in ks:
        S = {}
        for j in range(N):
            v = np.flatnonzero(np.isfinite(C[:, j]))
            if len(v) < 320: continue
            b = v[0]
            for tp, xs in buscar(H[b:, j], L[b:, j], C[b:, j], K).items():
                u = -99
                for t, p, q in sorted(xs):
                    t += b
                    if t >= a0 and t < T - HP - 3 and t - u >= 10 and np.isfinite(F[t, j]): S.setdefault(tp, []).append((t, j, p, q)); u = t
        for tp in ("ONDA_3", "ONDA_5", "FIN", "TRAMPOSA"):
            w = S.get(tp, [])
            if len(w) < 40: print("@@", nom, f"{tp} K{K}", {"pocos": len(w)}, flush=True); continue
            d, j = np.array([x[0] for x in w]), np.array([x[1] for x in w])
            for h in (20, 60):
                o = dice(f"{tp} K{K} SENAL {h}", (C[d + h, j] / en[d + 1, j] - 1) * 100, d, d + h, 0 if tp == "FIN" else COM)
                if tp == "FIN" and K == 12 and h == 20: V["vender"] = o["rango95_grupo"][1] < 0
            if tp == "FIN": continue
            for q, tope in (("PLAN", True), ("PLAN_AUTOR", False)):
                r = [(plan(en[t + 1, x], O[:, x], H[:, x], L[:, x], C[:, x], t + 1 + (PP.OPC["entrada"] == "C"), p, ob, tope, PP.OPC["entrada"] == "C"), t) for t, x, p, ob in w]; r = [(y, t) for y, t in r if y]
                if len(r) < 40: print("@@", nom, f"{tp} K{K} {q}", {"pocos": len(r)}, flush=True); continue
                o = dice(f"{tp} K{K} {q}", [y[0] for y, _ in r], [t for _, t in r], [y[1] for y, _ in r])
                if tp == "ONDA_3" and K == 12 and tope: V["comprar"] = o["rango95_grupo"][0] > 0
    return {**{"comprar": False, "vender": False}, **V}


def inventado():
    R = np.random.default_rng(1); T, N = 5000, 120; m = R.normal(.0003, .009, (T, 1)) + R.normal(0, .016, (T, N)); C = 50 * np.exp(m.cumsum(0)); O = np.vstack([C[:1], C[:-1]]) * np.exp(R.normal(0, .003, (T, N)))
    a = np.abs(R.normal(0, .007, (2, T, N))); P = {"O": O, "H": np.maximum(O, C) * np.exp(a[0]), "L": np.minimum(O, C) * np.exp(-a[1]), "C": C, "V": np.ones((T, N))}
    fe = [str(x)[:10] for x in pd.bdate_range("2004-01-01", periods=T)]; print("@@ VARA INVENTADO", medir("INVENTADO", P, fe))


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; SE = {r["Symbol"] for r in csv.DictReader(io.StringIO(tx))}
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}; V = {}
    for nom, u, des in (("CEDEARS", ced, "2016-12-27"), ("SP500", sorted(SE - set(ced) - {"BRK.B", "GOOG"}), "0")):
        P, tk = PP.panel(lim(A.bajar(u, "max")), fe); print("@@", nom, "papeles", len(tk), flush=True); V[nom] = medir(nom, P, fe, des)
    print("@@ VARA", V, {k: all(v[k] for v in V.values()) for k in ("comprar", "vender")}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    P, tk = PP.panel(acc, fa); PP.OPC.update(entrada="C", monto=1e5); print("@@ ARGENTINAS papeles", len(tk), flush=True); medir("ARGENTINAS", P, fa)


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
