"""2/1/2027 (pedido de Clau, por dos tweets: @OtherSideBJ, Pivot Points Standard anuales; @mql5com, quiebre del máximo de ayer con media exponencial de 200).
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. Se decide con las velas de un día y se opera al cierre de la rueda siguiente. Costo 1,2% ida y vuelta, restado a la elegida.
Sin dividendos, igual para los dos lados.
A) PIVOTES ANUALES con máximo, mínimo y cierre del año anterior: P=(M+m+C)/3, R1=2P-m, S1=2P-M, R2=P+(M-m), S2=P-(M-m).
   COMPRAR: primera rueda del año que toca S1 (o S2) viniendo de arriba; a 20 y 60 ruedas. Principal: S1 a 60.
   VENDER: primera rueda que toca R1 (o R2) viniendo de abajo; primer cierre debajo de P viniendo de arriba. Sirve si después rinde MENOS que el grupo, sin comisión.
   ESTAR ARRIBA DE P al empezar el año: el año de esas contra el de las de abajo (se compra con el primer cierre del año).
   PASA si, contra el grupo de los mismos días, el rango 99% (sorteando semestres; años en lo anual) queda del lado bueno del cero, en CEDEARs Y en S&P 500 fuera de CEDEARs,
   y si además le gana al nivel INVENTADO: el mismo nivel corrido ±3%, ±5% y ±8%.
   S&P 500 índice desde 1963: se repite la cuenta del tweet, contra un año cualquiera.
B) QUIEBRE DE AYER, en velas diarias: cierre arriba del máximo de ayer y de la media exponencial de 200; a 1, 5 y 20 ruedas. Al revés: cierre debajo del mínimo de ayer y de la media.
   Grupo: papeles del mismo lado de la media ese día. Misma vara (principal: 20 ruedas). No hay velas de minutos gratis con años de historia: la versión dentro del día no se prueba.
Testigo: tramposa (compra lo que va a subir) tiene que pasar. Argentinas en dólares: informan. Límite: solo empresas que hoy existen.
"""
import csv, io, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probar_momentum_tendencia import dice, r2, rango


def niveles(P, y):
    """Niveles de cada rueda, solo con el año anterior completo."""
    T, N = P["C"].shape; out = {k: np.full((T, N), np.nan) for k in ("P", "R1", "S1", "R2", "S2")}; ys = sorted(set(y))
    for a, b in zip(ys, ys[1:]):
        i, j = y == a, y == b; completo = np.isfinite(P["C"][i]).sum(0) >= .95 * i.sum()
        if i.sum() < 200: continue
        with np.errstate(all="ignore"): M, m, c = np.nanmax(P["H"][i], 0), np.nanmin(P["L"][i], 0), P["C"][i][-1]
        p = (M + m + c) / 3
        for k, v in (("P", p), ("R1", 2 * p - m), ("S1", 2 * p - M), ("R2", p + M - m), ("S2", p - M + m)): out[k][j] = np.where(completo & (v > 0), v, np.nan)
    return out


def toque(P, N, y, abajo, cierre=False):
    """Primera rueda del año que toca el nivel, si el cierre anterior y todo el año venían del otro lado."""
    x = P["C"] if cierre else P["L" if abajo else "H"]; s = (x <= N) if abajo else (x >= N); ant = np.vstack([np.full(N.shape[1], np.nan), P["C"][:-1]]); lado = ant > N if abajo else ant < N; out = np.zeros(s.shape, bool)
    for a in sorted(set(y)):
        i = np.flatnonzero(y == a); z = s[i]; prim = z.argmax(0); hay = z.any(0); j = np.flatnonzero(hay); f = i[prim[j]]; ok = lado[f, j]; out[f[ok], j[ok]] = True
    return out


def futuro(C, h): F = np.full(C.shape, np.nan); F[:-h - 1] = (C[h + 1:] / C[1:-h] - 1) * 100; return F


def medir(nom, S, F, G, sem, costo=0.0, **info):
    """Promedio por compra contra el promedio del grupo elegible G de ese día."""
    with np.errstate(all="ignore"): g = np.nanmean(np.where(G, F, np.nan), 1)
    t, j = np.nonzero(S & np.isfinite(F) & np.isfinite(g)[:, None]); o = {"casos": len(t)}
    if len(t) >= 30:
        x = F[t, j] - g[t] - costo; o.update(propio_neto=r2((F[t, j] - costo).mean()), suben_pct=r2((F[t, j] > costo).mean() * 100), contra_grupo=r2(x.mean()), rango99=rango(x, sem[t], np.random.default_rng(20270102)), sin_costo=r2(x.mean() + costo))
    dice(nom, **info, **o); return o


def correr(nom, P, fe, minimo=1):
    import warnings; warnings.simplefilter("ignore")
    y = np.array([f[:4] for f in fe]); sem = np.array([int(f[:4]) * 2 + (f[5:7] > "06") for f in fe]); C = P["C"]; N = niveles(P, y); el = np.isfinite(N["P"]) & np.isfinite(C); F = {h: futuro(C, h) for h in (1, 5, 20, 60)}; V = {}
    dice(nom, papeles=C.shape[1], desde=fe[int(el.any(1).argmax())], hasta=fe[-1])
    inv = (.92, .95, .97, 1.03, 1.05, 1.08)
    for k, abajo, cie in (("S1", 1, 0), ("S2", 1, 0), ("R1", 0, 0), ("R2", 0, 0), ("P", 1, 1)):
        S = toque(P, N[k], y, abajo, cie); cost = 1.2 if k[0] == "S" else 0; nom2 = f"{'comprar' if k[0] == 'S' else 'vender'} {k}"
        for h in (20, 60):
            o = medir(nom, S, F[h], el, sem, cost, regla=nom2, ruedas=h); z = [medir(nom, toque(P, N[k] * d, y, abajo, cie), F[h], el, sem, cost, regla=nom2 + " INVENTADO", corrido=d, ruedas=h) for d in inv]
            if "contra_grupo" in o:
                zs = [q["contra_grupo"] for q in z if "contra_grupo" in q]; buen = o["rango99"][0] > 0 and o["contra_grupo"] > max(zs) if k[0] == "S" else o["rango99"][1] < 0 and o["contra_grupo"] < min(zs)
                V[nom2, h] = bool(buen); dice(nom, RESUMEN=nom2, ruedas=h, real=o["contra_grupo"], inventados=zs, pasa=bool(buen))
    A, B = [], []
    for a in sorted(set(y)):
        i = np.flatnonzero(y == a)
        if len(i) < 200: continue
        t = i[0]; g = (C[i[-1]] / C[t] - 1) * 100; e = el[t] & np.isfinite(g); u = e & (C[t] > N["P"][t]); d = e & (C[t] < N["P"][t])
        if u.sum() >= 5 and d.sum() >= 5: A.append(g[u].mean() - g[d].mean()); B.append((a, r2(g[u].mean()), r2(g[d].mean())))
    if len(A) >= 5: x = np.array(A); w = rango(x, np.arange(len(x)), np.random.default_rng(1)); V["arriba de P", 250] = w[0] > 1.2; dice(nom, regla="empezar el año arriba de P contra abajo", anios=len(x), diferencia=r2(x.mean()), rango99=w, a_favor=int((x > 0).sum()), detalle=B)
    E = pd.DataFrame(C).ewm(span=200, min_periods=200).mean().to_numpy(); ant = lambda X: np.vstack([np.full(C.shape[1], np.nan), X[:-1]]); viv = np.isfinite(E) & np.isfinite(ant(C)) & (P["V"] > 0)
    for n2, S, G, c in (("quiebre del máximo de ayer arriba de la EMA200", C > ant(P["H"]), viv & (C > E), 1.2), ("cierre debajo del mínimo de ayer y de la EMA200", C < ant(P["L"]), viv & (C < E), 0)):
        for h in (1, 5, 20):
            o = medir(nom, S & G, F[h], G, sem, c, regla=n2, ruedas=h)
            if "rango99" in o: V[n2, h] = o["rango99"][0] > 0 if c else o["rango99"][1] < 0
    T = el & (F[20] > 5) & (np.random.default_rng(3).random(C.shape) < .02); medir(nom, T, F[20], el, sem, 1.2, testigo="tramposa"); medir(nom, el & (np.random.default_rng(4).random(C.shape) < .02), F[20], el, sem, 0, testigo="azar sin costo")
    return V


def indice(xs):
    d = pd.DataFrame(xs).set_index("fecha"); y = np.array([f[:4] for f in d.index]); R = []
    for a in sorted(set(y)):
        b = str(int(a) + 1)
        if (y == a).sum() < 200 or (y == b).sum() < 200: continue
        q, z = d[y == a], d[y == b]; p = (q.h.max() + q.l.min() + q.c.iloc[-1]) / 3; R.append((b, q.c.iloc[-1] > p, z.l.min() <= p, (z.c.iloc[-1] / q.c.iloc[-1] - 1) * 100))
        cr = np.flatnonzero((z.c < p).to_numpy()); R[-1] += ((z.c.iloc[-1] / z.c.iloc[cr[0]] - 1) * 100 if len(cr) else np.nan,)
    D = pd.DataFrame(R, columns=["anio", "arriba", "toco", "sube", "resto"])
    for desde, hasta in (("1963", "2026"), ("1963", "1994"), ("1995", "2026")):
        x = D[(D.anio >= desde) & (D.anio <= hasta)]; f = lambda m: dict(anios=int(m.sum()), suben=int((x.sube[m] > 0).sum()), promedio=r2(x.sube[m].mean()) if m.any() else None)
        u = x.sube[x.arriba]; v = x.sube[~x.arriba]; R2 = np.random.default_rng(5); az = np.array([R2.permutation(x.sube.to_numpy().copy())[:len(u)].mean() for _ in range(10000)])
        dice("SP500_INDICE", desde=desde, hasta=hasta, todos=f(x.anio > ""), arriba=f(x.arriba), arriba_sin_tocar=f(x.arriba & ~x.toco), arriba_y_toco=f(x.arriba & x.toco), abajo=f(~x.arriba), azar_igual_o_mejor_pct=r2((az >= u.mean()).mean() * 100),
             tras_perder_P=dict(veces=int((x.arriba & x.resto.notna()).sum()), resto_del_anio=r2(x.resto[x.arriba].mean()), suben=int((x.resto[x.arriba] > 0).sum())))
    q = d[y == "2026"]; p = (q.h.max() + q.l.min() + q.c.iloc[-1]) / 3; dice("SP500_INDICE", niveles_2027=dict(P=r2(p), R1=r2(2 * p - q.l.min()), S1=r2(2 * p - q.h.max()), cierre=r2(q.c.iloc[-1]), fecha=q.index[-1]))


def largo(s):
    """Velas desde 1962 (la función de la mesa empieza en 2000)."""
    from urllib.parse import quote
    from mesa.datos import gratis
    x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=-252460800&period2={int(time.time())}&interval=1d", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]; q = x["indicators"]["quote"][0]; f = (pd.Timestamp("1970-01-01") + pd.to_timedelta(x["timestamp"], unit="s")).strftime("%Y-%m-%d")
    return [dict(fecha=a, h=h or c, l=l or c, c=c) for a, h, l, c in zip(f, q["high"], q["low"], q["close"]) if c]


def main():
    import probar_permutacion as PP
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    def bajar(tks):
        with ThreadPoolExecutor(6) as ex: return {t: w for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "max"), tks)) if len(w := [x for x in v if x["fecha"] >= "2001"]) > 320}
    indice(largo("^GSPC")); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2001"]
    if len(fe) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    ced = PP.universo("cedears"); tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    a = correr("CEDEARS", PP.panel(bajar(ced), fe)[0], fe); b = correr("SP_FUERA", PP.panel(bajar(otras), fe)[0], fe)
    for k in a: print("@@ VARA", k, {"cedears": bool(a[k]), "sp": bool(b.get(k)), "pasa": bool(a[k] and b.get(k))}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([z["fecha"] for f in acc.values() for z in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index); correr("ARGENTINAS", PP.panel(acc, fa)[0], fa)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
