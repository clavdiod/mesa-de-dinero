"""1/1/2027, segunda parte de probar_volumen_corto.py, escrita DESPUÉS de verla y ANTES de mirar esto. SOLO PRUEBA. NO mezclar en main.
Lo que se vio: el papel que en 5 ruedas se despegó del grupo tiende a volver. Acá: ¿cuánto en los casos fuertes?, ¿paga?, ¿el volumen ayuda?, ¿pasa en los líquidos?
DESPEGUE = lo que el papel subió en 5 ruedas menos lo que subió el grupo (las 30 más operadas; en los ADR, todos). Escalones fijos: +8, +12 y +20%; -8, -12 y -20%.
Se entra al cierre SIGUIENTE, a 5, 10 y 20 ruedas; un caso por papel por plazo. Ganancia simple de verdad (comprar y tener) contra comprar todo el grupo el mismo día. Rango 99% por trimestres (4.000 sorteos).
  VOLUMEN: la semana del despegue con 1,5 veces o más su volumen normal, o con lo normal o menos. LIDERES: las 10 más operadas de cada día.
  QUIEBRE: máximo de 20 ruedas con volumen de 2 veces (en el examen cayó después; en la escuela la entrada al cierre decía suba: se mira en las dos épocas y en los ADR, que no se usaron para verlo).
VARA. CAÍDA útil: rinde menos que el grupo con el rango entero bajo cero en la escuela Y en el examen (sirve para no comprar ese día o vender lo que ya se iba a vender).
  VENDER Y RECOMPRAR paga si además es peor que -1,2 con todo el rango. SUBA cobrable: más de +1,2 contra el grupo con todo el rango, en las dos épocas.
ESPERAR para una compra ya decidida ahorra, en promedio, lo que el papel rinde de menos que el grupo."""
import json, os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_volumen_corto as V
r2, dice = V.r2, V.dice


def rango(x, g, R):
    u, z = np.unique(g, return_inverse=True); a, n = np.bincount(z, x), np.bincount(z).astype(float); k = R.integers(0, len(u), (4000, len(u))); return [r2(q) for q in np.percentile(a[k].sum(1) / n[k].sum(1), [.5, 99.5])]


def medir(D):
    e, ok, c, M = D["e"], D["ok"], D["c"], D["M"]; fe = c.index; R = np.random.default_rng(11); lv = np.log(M); v5 = lv.rolling(5, min_periods=4).mean() - lv.rolling(60, min_periods=45).mean().shift(5); v1 = lv - lv.rolling(60, min_periods=45).mean().shift()
    s5 = np.expm1(e.rolling(5, min_periods=5).sum()) * 100; pu = D["med"].where(ok).rank(axis=1, ascending=False); ope = M.notna(); tri = np.array([f[:4] + str((int(f[5:7]) - 1) // 3) for f in fe]); FU = {}
    sano = c.where(D["e"].notna() | ~D["c"].notna())
    for h in (5, 10, 20):
        roto = (D["e"].isna() & ok).rolling(h).sum().shift(-h - 1) > 0; f = (c.shift(-h - 1) / c.shift(-1) - 1) * 100; f = f.where(ok & ope.shift(-1).fillna(False) & ~roto & (f.abs() < 150)); g = f.mean(axis=1); FU[h] = (f.sub(g, axis=0), f)
    ev = {f"{'+' if u > 0 else ''}{u}%": (s5 >= u) if u > 0 else (s5 <= u) for u in (8, 12, 20, -8, -12, -20)}
    for u in ("+8%", "+12%", "-8%", "-12%"):
        ev[u + " con volumen"] = ev[u] & (v5 >= np.log(1.5)); ev[u + " sin volumen"] = ev[u] & (v5 <= 0); ev[u + " lideres"] = ev[u] & (pu <= 10); ev[u + " resto"] = ev[u] & (pu > 10)
    qu = (c >= c.rolling(20).max()) & (v1 > np.log(2)); ev["quiebre con volumen"] = qu; ev["quiebre con volumen, sin despegue de 8%"] = qu & (s5 < 8); ev["cualquier dia"] = ok
    sal = {}
    for k, s in ev.items():
        s = (s & ok).to_numpy()
        for h in (5, 10, 20):
            x, f = (q.to_numpy() for q in FU[h]); o = {}
            d, j = np.nonzero(s.T & np.isfinite(x).T)[::-1]
            if k == "cualquier dia": o = {"sube_pct": r2((f[d, j] > 0).mean() * 100), "gana_al_grupo_pct": r2((x[d, j] > 0).mean() * 100)}; sal[k, h] = o; continue
            keep, ud, uj = [], -99, -1
            for i in range(len(d)):
                if j[i] != uj or d[i] - ud >= h: keep.append(i); ud, uj = d[i], j[i]
            d, j = d[keep], j[keep]
            for nom, m in (("escuela", (fe[d] < V.CORTE) & (fe[d] >= "2001")), ("examen", fe[d] >= V.CORTE)):
                if m.sum() < 30: o[nom] = {"casos": int(m.sum())}; continue
                y, w = x[d[m], j[m]], f[d[m], j[m]]; o[nom] = {"casos": int(m.sum()), "contra_grupo": r2(y.mean()), "rango99": rango(y, tri[d[m]], R), "mediana": r2(np.median(y)), "pierde_con_grupo_pct": r2((y < 0).mean() * 100), "baja_pct": r2((w < 0).mean() * 100), "en_pesos": r2(w.mean()), "peor5": r2(np.sort(y)[:max(1, len(y) // 20)].mean()), "mejor5": r2(np.sort(y)[-max(1, len(y) // 20):].mean())}
            a, b = (o[q].get("rango99") for q in ("escuela", "examen")); o["VEREDICTO"] = "pocos" if not (a and b) else "CAIDA paga vender" if a[1] < -1.2 and b[1] < -1.2 else "CAIDA util" if a[1] < 0 and b[1] < 0 else "SUBA cobrable" if a[0] > 1.2 and b[0] > 1.2 else "SUBA predice" if a[0] > 0 and b[0] > 0 else "no"
            sal[k, h] = o
    return sal


def main():
    import probar_volumen_corto as P
    guarda = {}; viejo = P.examinar; P.examinar = lambda n, D, F, A=None, FA=None: guarda.update(D=D, A=A); P.modelo = P.mercado = lambda *a: None; P.main()
    for nom, D in (("LOCAL", guarda["D"]), ("ADR", guarda["A"])):
        for (k, h), o in medir(D).items(): dice(nom, k, h, o)


def inventado():
    R = np.random.default_rng(5); fe = [str(x)[:10] for x in pd.bdate_range("2003-01-01", "2026-12-30")]; T, n = len(fe), 40; tk = [f"A{i}" for i in range(n)]; sg = np.linspace(.015, .035, n)
    a = R.normal(0, 1, (T, n)) * sg; v = np.exp(R.normal(0, .5, (T, n)) + 12 + 10 * np.abs(a)); c = 100 * np.exp((a - sg ** 2 / 2 + R.normal(.001, .018, (T, 1))).cumsum(0)); f = lambda x: pd.DataFrame(x, fe, tk)
    for (k, h), o in medir(V.preparar({"o": f(c), "c": f(c), "h": f(c), "l": f(c), "v": f(v / c)}, 30)).items(): dice("AZAR", k, h, o)


if __name__ == "__main__": inventado() if "--inventado" in sys.argv else main()
