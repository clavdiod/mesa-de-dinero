"""28/12/2026 (pregunta de Clau): ¿sirven los retrocesos de Fibonacci? SOLO PRUEBA, fuentes públicas, sin IOL ni secretos. NO mezclar en main.
Definido ANTES de mirar; no se ajusta.
  Impulso: máximo de las últimas 60 ruedas (con 3 o más ruedas de antigüedad) menos el mínimo de las 120 anteriores a ese máximo; suba de 20% o más.
  Toque del nivel x: primera vez que el mínimo del día devuelve x% de esa suba.
  Examen 1 (¿el nivel es especial?): desde el nivel, ¿llega antes 15% del impulso arriba o 15% abajo, en 40 ruedas? Si el mismo día toca los dos, cuenta abajo.
    Se mide en TODOS los niveles de 20% a 90%. Fibonacci (38,2 50 61,8 78,6) contra sus vecinos comunes (a 3-6 puntos). Rango 95% sorteando meses.
  Examen 2 (¿da plata?): toca el nivel y cierra arriba de él; compra al día siguiente, 20 y 60 ruedas, contra papeles del mismo día con recorrido y
    volatilidad parecidos. Mismo árbitro que probar_flujos (t >= 2,95 en el 70% inicial; recién ahí se abre el 30% final; 1,2 puntos de comisión).
"""
import json, os, sys, time
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_flujos as X
PP = X.PP; r2 = X.r2
NIV = np.round(np.arange(.20, .901, .01), 2); FIB = (.382, .5, .618, .786)


def toques(P, extra=()):
    """lista (dia, papel, nivel, resultado 1/0/nan, cerro_arriba)"""
    H, L, C, V = P["H"], P["L"], P["C"], P["V"]; T, K = C.shape; niv = np.unique(np.r_[NIV, FIB]); out = []
    lmin = pd.DataFrame(L).rolling(120, min_periods=60).min().to_numpy()
    w = np.lib.stride_tricks.sliding_window_view(np.nan_to_num(H, nan=-1), 60, axis=0)
    am = 59 - w[..., ::-1].argmax(-1); am = np.vstack([np.full((59, K), -1), am + np.arange(T - 59)[:, None]])
    for j in range(K):
        ma, hondo = -1, 0.
        for d in range(200, T - 1):
            m = am[d, j]
            if m < 0 or not np.isfinite(C[d, j]) or not np.isfinite(lmin[m, j]): continue
            R = H[m, j] - lmin[m, j]
            if m != ma: ma, hondo = m, ((H[m, j] - L[m:d, j].min()) / R if d > m and R > 0 else 0.)
            if lmin[m, j] <= 0 or R / lmin[m, j] < .2 or d == m: continue
            h = (H[m, j] - L[d, j]) / R
            if h <= hondo: continue
            if d - m >= 3 and V[d, j] > 0:
                for x in niv[(niv > hondo) & (niv <= h)]:
                    p = H[m, j] - x * R; fin = min(T, d + 41); up, dn = H[d + 1:fin, j] >= p + .15 * R, L[d + 1:fin, j] <= p - .15 * R
                    iu, idn = (up.argmax() if up.any() else 999), (dn.argmax() if dn.any() else 999)
                    res = 0. if L[d, j] <= p - .15 * R else np.nan if iu == idn == 999 else float(iu < idn)
                    out.append((d, j, x, res, C[d, j] >= p))
            hondo = h
    return pd.DataFrame(out, columns=["d", "j", "x", "res", "arriba"])


def examen(grupo, P, fechas):
    t = toques(P); q = t.dropna(subset=["res"]).copy(); q["mes"] = [fechas[i][:7] for i in q.d]
    n = q.pivot_table(index="mes", columns="x", values="res", aggfunc="count").fillna(0); g = q.pivot_table(index="mes", columns="x", values="res", aggfunc="sum").reindex(n.index).fillna(0)
    tas = lambda N, G: G.sum(0) / N.sum(0)
    perfil = tas(n, g); print("@@", json.dumps({"fib": grupo, "toques": len(q), "papeles": P["C"].shape[1], "perfil_rebota_pct": {f"{x:g}": r2(perfil[x] * 100) for x in perfil.index if round(x * 100, 1) % 4 == 0 or x in FIB}}))
    cols = n.columns.to_numpy(); vec = {f: [c for c in cols if .03 <= abs(c - f) <= .06 and c not in FIB] for f in FIB}
    def difs(N, G):
        a = {f: G[f].sum() / max(N[f].sum(), 1) - G[vec[f]].to_numpy().sum() / max(N[vec[f]].to_numpy().sum(), 1) for f in FIB}
        return [a[f] * 100 for f in FIB] + [np.mean(list(a.values())) * 100]
    R = np.random.default_rng(5); base = difs(n, g); B = np.array([difs(n.iloc[k], g.iloc[k]) for k in (R.integers(0, len(n), len(n)) for _ in range(1000))]); lo, hi = np.percentile(B, [2.5, 97.5], axis=0)
    for f, b, l, h in zip([*FIB, "los cuatro"], base, lo, hi): print("@@", json.dumps({"fib": grupo, "nivel": f, "casos": int(n[f].sum()) if f in FIB else None, "contra_vecinos_puntos": r2(b), "rango95": [r2(l), r2(h)]}))
    S0, z = X.senales(P); T = len(fechas); corte = X.INI + int((T - X.INI) * .7); s = {}
    for nom, xs in (("FIB_38", [.382]), ("FIB_50", [.5]), ("FIB_62", [.618]), ("COMUN_44", [.44]), ("COMUN_56", [.56]), ("COMUN_70", [.70])):
        m = np.zeros(P["C"].shape, bool); a = t[t.x.isin(xs) & t.arriba]; m[a.d, a.j] = True; m[:X.INI] = False; s[nom] = m
    alg = pd.DataFrame(np.any(list(s.values()), 0).astype(float)).rolling(20, min_periods=1).max().to_numpy() > 0; libre = ~alg; libre[:X.INI] = False
    for nom, m in s.items():
        for h in (20, 60):
            F = PP.futuro(P, h); d, j = PP.unicas(m, F, 20); fila = {"fib": grupo, "compra_en": nom, "plazo": h, "casos": len(d)}
            if len(d) >= 40:
                f = F[d, j]; x = X.contra(d, j, F, libre, z["r20"], z["s"]); ok = np.isfinite(x); a, b = ok & (d < corte - h), ok & (d >= corte)
                bl = np.array([fechas[i][:7] if h == 20 else f"{fechas[i][:4]}q{(int(fechas[i][5:7]) - 1) // 3}" for i in d]); m1, t1 = X.resumen(x[a], bl[a]) if a.sum() >= 30 else (np.nan, np.nan)
                fila.update(despues=r2(f.mean()), suben=r2((f > 0).mean() * 100), cualquier_dia=r2(np.nanmean(F[X.INI:])), comparables=int(ok.sum()), aprende=r2(m1), t=r2(t1))
                if t1 >= X.T_MIN:
                    m2, t2 = X.resumen(x[b], bl[b]); fila.update(final=r2(m2), t_final=r2(t2), fallo="PASA" if m2 >= max(m1 / 2, X.COSTO) else "RECHAZADA en el final")
                else: fila["fallo"] = "RECHAZADA"
            print("@@", json.dumps(fila, ensure_ascii=False), flush=True)


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    PP.OPC.update(entrada="C", monto=1e5); examen("acciones", PP.panel(acc, fa)[0], fa)
    PP.OPC.update(entrada="O", monto=0.0); fc = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; examen("cedears", PP.panel(PP.bajar(PP.universo("cedears")), fc)[0], fc)


def inventado(iman, semilla):
    """azar puro; con iman > 0 el precio de verdad rebota al tocar 61,8% (el examen lo tiene que encontrar)."""
    R = np.random.default_rng(semilla); T, K = 2500, 120; C = np.full((T, K), 100.); O = C.copy(); H = C.copy(); L = C.copy()
    e = R.normal(.0002, .022, (T, K)); a = abs(R.normal(0, .006, (2, T, K))); emp = np.zeros(K)
    for t in range(1, T):
        O[t] = C[t - 1]; C[t] = C[t - 1] * np.exp(e[t] + np.where(emp > 0, .006 * iman, 0)); emp -= 1
        H[t] = np.maximum(O[t], C[t]) * (1 + a[0, t]); L[t] = np.minimum(O[t], C[t]) * (1 - a[1, t])
        if iman and t > 200:
            i = t - 59 + H[t - 59:t + 1].argmax(0); hh = H[i, range(K)]; ll = np.array([L[k - 119:k + 1, q].min() if k > 119 else np.nan for q, k in enumerate(i)]); p = hh - .618 * (hh - ll)
            emp = np.where((L[t] <= p) & (C[t] > p * .97) & (emp <= 0), 10, emp)
    P = {"O": O, "H": H, "L": L, "C": C, "V": np.full((T, K), 1e6)}; PP.OPC.update(entrada="O", monto=0.0)
    examen(f"inventado_{iman}", P, [x.date().isoformat() for x in pd.bdate_range("2016-01-04", periods=T)])


if __name__ == "__main__":
    t0 = time.time(); inventado(float(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 1 else main(); print("segundos", round(time.time() - t0))
