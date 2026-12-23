"""23/12/2026 (Clau, por la guía de tamaño de posiciones): ¿qué reglas de tamaño avala la historia? Solo lectura, sin IOL.

Los logs son públicos: no lee ni imprime cartera ni capital, solo el listado de papeles del panel.
Acciones argentinas en dólares CCL y las acciones de EE.UU. de los CEDEARs en dólares (Yahoo, 10 años). Entradas AL AZAR:
mide la regla de tamaño, no a los analistas. Todas las reglas usan los mismos sorteos y se comparan de a pares.
Se decide con el cierre y se opera en la apertura siguiente, 0,6% por punta.

A. Pasado el tope: nada / recortar al tope / doble límite (alarma 10% bajo el máximo; recorta recién en el límite alto) /
   solo el límite alto. Lo vendido va a una canasta pareja del mercado, o queda en efectivo.
B. Entrar con la mitad: ¿el momento de sumar la otra mitad (subió, bajó, ni una ni otra) rindió más que el promedio?
C. Pesos iguales contra menos peso al que más se mueve.
D. Concentrar en un sector o en el país.
E. Alarma sin stop automático: cuánto se pierde de verdad.

Límites: papeles que existen HOY (los que quebraron faltan: favorece dejar correr y promediar a la baja), sin dividendos en
el precio, y entradas al azar. "Convicción" y "prueba del negocio" no se pueden medir con precios.
Error: por bloques de fechas sin superponer (los sorteos del mismo mes no son casos distintos).
"""
import bisect
from concurrent.futures import ThreadPoolExecutor

import numpy as np

COM = 0.006
P = lambda s: print("::notice::" + s, flush=True)


# ---------- motor ----------
def simular(C, O, s, papeles, W0, H, cap=None, alto=None, trail=None, canasta=None, com=COM):
    """C, O: fechas x papeles. s: fila de decisión de cada sorteo; papeles y W0: sorteos x posiciones.
    cap: tope. alto: si está, no se recorta en el tope sino en este límite. trail: pasado el tope, alarma bajo el máximo.
    canasta: índice parejo del mercado al que va lo vendido (None = queda en efectivo).
    Devuelve (resultado, peor caída desde un máximo, ventas por sorteo)."""
    T, N = papeles.shape
    fila = np.arange(T)[:, None]
    u = W0 * (1 - com) / O[(s + 1)[:, None], papeles]
    caja = 1 - W0.sum(1)
    uc = np.zeros(T)
    I = canasta if canasta is not None else np.ones(len(C))
    vende = np.zeros((T, N))
    paso = np.zeros((T, N), bool)       # ya pasó el tope alguna vez
    pico = np.zeros((T, N))
    fuera = np.zeros((T, N), bool)      # vendido por la alarma
    vmax, caida, nv = np.ones(T), np.zeros(T), np.zeros(T)
    for k in range(1, H + 1):
        t = (s + k)[:, None]
        if vende.any():
            o = O[t, papeles]
            sale = u * vende
            plata = (sale * o).sum(1) * (1 - com)
            u = u - sale
            nv += (vende > 0).sum(1)
            fuera |= vende >= 1
            if canasta is None:
                caja = caja + plata
            else:                       # entra al cierre de ese día
                uc = uc + plata * (1 - com) / canasta[s + k]
        c = C[t, papeles]
        val = u * c
        V = val.sum(1) + caja + uc * I[s + k]
        vmax = np.maximum(vmax, V)
        caida = np.minimum(caida, V / vmax - 1)
        vende = np.zeros((T, N))
        if cap is None or k == H:
            continue
        w = val / V[:, None]
        paso |= (w > cap) & ~fuera
        pico = np.where(paso, np.maximum(pico, c), 0)
        lim = alto or cap
        vende = np.where(w > lim + 0.005, 1 - lim / np.maximum(w, 1e-9), 0.0)
        if trail:
            vende = np.where(paso & ~fuera & (c < pico * (1 - trail)), 1.0, vende)
    return (u * C[(s + H)[:, None], papeles]).sum(1) * (1 - com) + caja + uc * I[s + H] * (1 - com) - 1, caida, nv


def error_bloques(x, s, H):
    """Promedio y error de x agrupando las fechas de inicio en bloques de H ruedas."""
    b = (s - s.min()) // H
    m = np.array([x[b == k].mean() for k in np.unique(b)])
    return x.mean(), (m.std(ddof=1) / np.sqrt(len(m)) if len(m) > 2 else float("nan")), len(m)


def linea(r, d):
    q = np.percentile
    peor = r[r <= q(r, 5)].mean()
    return (f"prom {r.mean()*100:+.1f}% · mediana {np.median(r)*100:+.1f}% · peor 10% {q(r,10)*100:+.1f}% · prom del peor 5% {peor*100:+.1f}% "
            f"· mejor 10% {q(r,90)*100:+.1f}% · pierde más de 8%: {np.mean(r<-.08)*100:.0f}% · caída máx prom {d.mean()*100:.1f}%")


# ---------- datos ----------
def matriz(series, fechas):
    """Cierre, apertura y monto alineados. Rellena hasta 5 huecos; anula datos con un salto de precio que se deshace enseguida."""
    n, tks = len(fechas), sorted(series)
    idx = {f: i for i, f in enumerate(fechas)}
    C, O, M = (np.full((n, len(tks)), np.nan) for _ in range(3))
    for j, tk in enumerate(tks):
        for x in series[tk]:
            i = idx.get(x["fecha"])
            if i is not None:
                C[i, j], O[i, j], M[i, j] = x["c"], x["o"], x["c"] * x["v"]
        y = np.where(~np.isnan(C[:, j]))[0]
        for a, b, c in zip(y, y[1:], y[2:]):
            r1, r2 = C[b, j] / C[a, j], C[c, j] / C[b, j]
            if (r1 > 1.5 and r2 < 0.7) or (r1 < 0.67 and r2 > 1.4):
                C[b, j] = O[b, j] = np.nan
        ult, hace = np.nan, 99
        for i in range(n):
            if np.isnan(C[i, j]):
                hace += 1
                if hace <= 5:
                    C[i, j] = ult
                O[i, j] = C[i, j]
            else:
                ult, hace = C[i, j], 0
                if not (0.7 < O[i, j] / C[i, j] < 1.43):   # apertura rota
                    O[i, j] = C[i, j]
    # un salto que NO se deshace (split mal ajustado): se corta la serie antes
    for j in range(len(tks)):
        r = C[1:, j] / C[:-1, j]
        malos = np.where((r > 2.2) | (r < 0.4))[0]
        if len(malos):
            C[:malos[-1] + 1, j] = O[:malos[-1] + 1, j] = np.nan
    return tks, C, O, np.nan_to_num(M)


def sirven(C, M, s, H, min_usd):
    """Papeles con 130 ruedas previas, datos hasta el final y liquidez ANTES de comprar."""
    ok = ~np.isnan(C[s - 130:s + H + 1]).any(0)
    return np.where(ok & (np.median(M[s - 60:s], 0) >= min_usd))[0]


def sortear(C, M, H, n, por_fecha, min_usd, rng, paso=21):
    S, Q = [], []
    for s in range(131, len(C) - H - 1, paso):
        g = sirven(C, M, s, H, min_usd)
        if len(g) >= n + 3:
            for _ in range(por_fecha):
                S.append(s)
                Q.append(rng.choice(g, n, replace=False))
    return np.array(S), np.array(Q)


# ---------- pruebas ----------
def indice(C, M, min_usd):
    """Canasta pareja: promedio diario de los papeles que ya operaban lo suficiente el día anterior."""
    I = np.ones(len(C))
    for t in range(1, len(C)):
        r = C[t] / C[t - 1] - 1
        ok = ~np.isnan(r) & (np.median(M[max(0, t - 60):t], 0) >= min_usd)
        I[t] = I[t - 1] * (1 + (r[ok].mean() if ok.any() else 0))
    return I


def prueba_a(nom, C, O, M, min_usd, rng):
    I = indice(C, M, min_usd)
    for N, cap, alto in ((5, .25, .35), (10, .125, .20)):
        for H in (63, 252):
            s, Q = sortear(C, M, H, N, 60, min_usd, rng)
            if len(s) < 300:
                P(f"A {nom} {N} papeles {H} ruedas: pocos datos")
                continue
            W = np.full(Q.shape, 1 / N)
            base = simular(C, O, s, Q, W, H)
            P(f"A {nom} · {N} papeles de {100/N:.0f}%, tope {cap*100:g}%, límite alto {alto*100:g}%, {H} ruedas · {len(s)} carteras, {len(set(s))} fechas")
            P(f"A   nada: {linea(*base[:2])}")
            for r, kw in (("recortar->canasta", dict(canasta=I)), ("recortar->efectivo", dict()),
                          ("doble límite->canasta", dict(alto=alto, trail=.10, canasta=I)), ("doble límite->efectivo", dict(alto=alto, trail=.10)),
                          ("doble límite con alarma 20%->canasta", dict(alto=alto, trail=.20, canasta=I)), ("solo límite alto->canasta", dict(alto=alto, canasta=I))):
                x = simular(C, O, s, Q, W, H, cap=cap, **kw)
                d = x[0] - base[0]
                m, e, nb = error_bloques(d, s, H)
                toca = x[2] > 0
                med = np.median(s)
                P(f"A   {r}: {linea(*x[:2])} | contra nada {m*100:+.2f} ± {e*100:.2f} pts ({nb} bloques; 1ª mitad {d[s<med].mean()*100:+.2f}, 2ª {d[s>=med].mean()*100:+.2f}) "
                  f"· actuó en {toca.mean()*100:.0f}%" + (f" (ahí {d[toca].mean()*100:+.2f})" if toca.any() else ""))


def prueba_ganadores(nom, C, M, min_usd):
    """El papel que ya le sacó 30% al promedio en 3 meses, ¿siguió ganándole?"""
    for H in (21, 63, 126):
        S, E = [], []
        for s in range(131, len(C) - H - 1, 21):
            g = sirven(C, M, s, H, min_usd)
            if len(g) < 8:
                continue
            a = C[s, g] / C[s - 63, g] - 1
            f = C[s + H, g] / C[s, g] - 1
            q = a - a.mean() > .30
            E += list(f[q] - f.mean())
            S += [s] * int(q.sum())
        if len(E) >= 30:
            E, S = np.array(E), np.array(S)
            m, e, nb = error_bloques(E, S, H)
            P(f"A2 {nom} · papel que le sacó 30%+ al promedio en 63 ruedas: {H} ruedas después {m*100:+.2f} ± {e*100:.2f} pts contra el promedio "
              f"({len(E)} casos, {nb} bloques) · le ganó {np.mean(E>0)*100:.0f}% · mediana {np.median(E)*100:+.1f}")


def prueba_b(nom, C, O, M, min_usd, H=63, espera=20, umbral=.05):
    """Segunda mitad: cuánto rindió desde que se sumó hasta el final del plan, contra el promedio de los papeles en esas mismas fechas."""
    R = {"subió 5%": [], "bajó 5%": [], "ni una ni otra (a las 20 ruedas)": []}
    tot, mit = [], []
    ss = []
    for s in range(131, len(C) - H - 2, 21):
        g = sirven(C, M, s, H, min_usd)
        if len(g) < 8:
            continue
        for j in g:
            e = O[s + 1, j]
            fin = C[s + H, j]
            caso, k = "ni una ni otra (a las 20 ruedas)", espera
            for q in range(1, espera):
                r = C[s + q, j] / e - 1
                if abs(r) >= umbral:
                    caso, k = ("subió 5%" if r > 0 else "bajó 5%"), q
                    break
            sub = fin / O[s + k + 1, j] - 1
            prom = np.mean(C[s + H, g] / O[s + k + 1, g] - 1)
            R[caso].append((s, sub - prom, sub))
            todo = fin / e - 1 - 2 * COM
            t2 = sub - 2 * COM
            tot.append(todo)
            mit.append([(todo + t2) / 2, (todo + (t2 if caso == "subió 5%" else 0)) / 2, (todo + (t2 if caso == "bajó 5%" else 0)) / 2, todo / 2])
            ss.append(s)
    for k, v in R.items():
        if len(v) >= 30:
            v = np.array(v)
            m, e, nb = error_bloques(v[:, 1], v[:, 0].astype(int), H)
            P(f"B {nom} · segunda mitad cuando {k}: {m*100:+.2f} ± {e*100:.2f} pts contra el promedio de esas fechas ({len(v)} casos, {nb} bloques) · le ganó {np.mean(v[:,1]>0)*100:.0f}%")
    tot, mit = np.array(tot), np.array(mit)
    P(f"B {nom} · sobre la plata prevista, {H} ruedas ({len(tot)} casos): " + " · ".join(
        f"{n} {x.mean()*100:+.2f}% (peor 10% {np.percentile(x,10)*100:+.0f}%)" for n, x in
        (("todo de una", tot), ("mitad y a las 20 ruedas o al moverse 5%", mit[:, 0]), ("mitad y suma solo si sube", mit[:, 1]),
         ("mitad y suma solo si baja", mit[:, 2]), ("solo media posición", mit[:, 3]))))


def prueba_c(nom, C, O, M, min_usd, rng):
    for H in (63, 252):
        s, Q = sortear(C, M, H, 5, 60, min_usd, rng)
        if len(s) < 300:
            continue
        vol = np.array([np.std(np.diff(np.log(C[a - 60:a + 1][:, q]), axis=0), axis=0) for a, q in zip(s, Q)])
        w = 1 / np.maximum(vol, 1e-3)
        w /= w.sum(1, keepdims=True)
        for _ in range(20):      # tope 30% repartiendo el sobrante
            w = np.minimum(w, .30)
            w /= w.sum(1, keepdims=True)
        a = simular(C, O, s, Q, np.full(Q.shape, .2), H)
        b = simular(C, O, s, Q, w, H)
        m, e, nb = error_bloques(b[0] - a[0], s, H)
        md, ed, _ = error_bloques(b[1] - a[1], s, H)
        P(f"C {nom} {H} ruedas · iguales: {linea(*a[:2])}")
        P(f"C {nom} {H} ruedas · menos al que más se mueve: {linea(*b[:2])} | resultado {m*100:+.2f} ± {e*100:.2f} pts · caída máx {md*100:+.2f} ± {ed*100:.2f} pts ({nb} bloques)")


def prueba_d(tks, C, O, M, sector, min_usd, rng, H=63):
    """Solo donde hay sectores cargados (argentinas): 5 papeles según cuántos comparten sector. Sector 'energía' incluye servicios regulados."""
    gr = {}
    for j, t in enumerate(tks):
        x = sector.get(t)
        if x:
            gr[j] = "energia" if x in ("energia", "utilities") else "bancos" if x in ("bancos", "financiero") else x
    casos = {"5 de energía": lambda e, o: rng.choice(e, 5, replace=False), "3 de energía + 2 de otros": lambda e, o: np.r_[rng.choice(e, 3, replace=False), rng.choice(o, 2, replace=False)],
             "1 de energía + 4 de otros": lambda e, o: np.r_[rng.choice(e, 1), rng.choice(o, 4, replace=False)]}
    S, Q = [], {k: [] for k in casos}
    for s in range(131, len(C) - H - 1, 21):
        g = [j for j in sirven(C, M, s, H, min_usd) if j in gr]
        e, o = [j for j in g if gr[j] == "energia"], [j for j in g if gr[j] != "energia"]
        if len(e) < 5 or len(o) < 4:
            continue
        for _ in range(60):
            S.append(s)
            for k, f in casos.items():
                Q[k].append(f(e, o))
    s = np.array(S)
    P(f"D argentinas · {len(s)} carteras por caso, {len(set(S))} fechas, {H} ruedas")
    for k, q in Q.items():
        x = simular(C, O, s, np.array(q), np.full((len(s), 5), .2), H)
        P(f"D   {k}: {linea(*x[:2])}")
    R = np.diff(np.log(C), axis=0)
    ene, otr = [j for j in gr if gr[j] == "energia"], [j for j in gr if gr[j] != "energia"]

    def corr(a, b):
        z = []
        for i in a:
            for j in b:
                if i != j:
                    ok = ~np.isnan(R[:, i]) & ~np.isnan(R[:, j])
                    if ok.sum() > 250:
                        z.append(np.corrcoef(R[ok, i], R[ok, j])[0, 1])
        return np.mean(z) if z else float("nan")
    P(f"D   correlación diaria promedio: energía entre sí {corr(ene, ene):.2f} · energía con el resto argentino {corr(ene, otr):.2f} · resto entre sí {corr(otr, otr):.2f}")
    X = {n: tks.index(n) for n in ("YPFD", "VIST", "PAMP") if n in tks}
    for a in X:
        for b in X:
            if a < b:
                ok = ~np.isnan(R[:, X[a]]) & ~np.isnan(R[:, X[b]])
                P(f"D   {a} con {b}: {np.corrcoef(R[ok, X[a]], R[ok, X[b]])[0, 1]:.2f} ({ok.sum()} ruedas)")
    caen = []
    for i in range(131, len(C) - 1, 10):
        g = [j for j in ene if not np.isnan(C[i - 20, j]) and not np.isnan(C[i, j])]
        oo = [j for j in otr if not np.isnan(C[i - 20, j]) and not np.isnan(C[i, j])]
        if len(g) < 3 or len(oo) < 3:
            continue
        r = {j: C[i, j] / C[i - 20, j] - 1 for j in g + oo}
        for j in g:
            if r[j] <= -.15:
                caen.append((r[j], np.mean([r[z] for z in g if z != j]), np.mean([r[z] for z in oo])))
    if caen:
        c = np.mean(caen, 0) * 100
        P(f"D   cuando uno de energía cae 15%+ en 20 ruedas ({len(caen)} casos, prom {c[0]:.0f}%): los demás de energía {c[1]:.0f}% · el resto argentino {c[2]:.0f}%")


def prueba_d2(CA, OA, MA, fa, ua, CC, OC, MC, fc, uc, rng, H=63):
    """Solo argentinas, mitad y mitad, o solo EE.UU., con las mismas fechas."""
    com = sorted(set(fa) & set(fc))
    ia, ic = {f: i for i, f in enumerate(fa)}, {f: i for i, f in enumerate(fc)}
    A, B = [ia[f] for f in com], [ic[f] for f in com]
    C, O, M = (np.hstack([x[A], y[B]]) for x, y in ((CA, CC), (OA, OC), (MA, MC)))
    na = CA.shape[1]
    umb = np.r_[np.full(na, ua), np.full(CC.shape[1], uc)]
    S, Q = [], {5: [], 3: [], 2: [], 0: []}
    for s in range(131, len(C) - H - 1, 21):
        g = sirven(C, M, s, H, umb)
        a, b = g[g < na], g[g >= na]
        if len(a) < 8 or len(b) < 8:
            continue
        for _ in range(60):
            S.append(s)
            for k in Q:
                Q[k].append(np.r_[rng.choice(a, k, replace=False), rng.choice(b, 5 - k, replace=False)].astype(int))
    s = np.array(S)
    for k, q in Q.items():
        x = simular(C, O, s, np.array(q), np.full((len(s), 5), .2), H)
        P(f"D2 {k} argentinas + {5-k} de EE.UU. (USD, {H} ruedas, {len(set(S))} fechas): {linea(*x[:2])}")


def prueba_e(nom, C, O, M, min_usd, H=63):
    """Alarma mirada al cierre, venta en la apertura siguiente (Cocos no tiene stop automático)."""
    for al in (.08, .25):
        r = []
        for s in range(131, len(C) - H - 2, 21):
            for j in sirven(C, M, s, H, min_usd):
                e = O[s + 1, j]
                z = np.where(C[s + 1:s + H, j] <= e * (1 - al))[0]
                if len(z):
                    r.append(O[s + 1 + z[0] + 1, j] / e - 1)
        if len(r) >= 30:
            r = np.array(r) * 100
            P(f"E {nom} · alarma -{al*100:.0f}%: {len(r)} ventas · pérdida real mediana {np.median(r):.1f}% · peor 10% {np.percentile(r,10):.1f}% · peor 1% {np.percentile(r,1):.1f}% · la peor {r.min():.0f}%")


def cargar():
    import yaml
    from pathlib import Path

    from mesa.datos import gratis
    from mesa.nucleo.almacen import almacen_por_defecto
    panel = (almacen_por_defecto().get("ui/panel") or {}).get("titulos") or {}
    g = {tk: x[4] for tk, x in panel.items() if x and x[4] in ("acciones", "cedears")}
    g = {tk: k for tk, k in g.items() if not (tk[-1:] in "DC" and tk[:-1] in g)}
    ccl = gratis.ccl_historico()
    fc = sorted(ccl)
    fx = lambda f: ccl[fc[max(0, bisect.bisect_right(fc, f) - 1)]]
    arg, ced = [t for t in g if g[t] == "acciones"], [t for t in g if g[t] == "cedears"]
    with ThreadPoolExecutor(8) as ex:
        A = dict(zip(arg, ex.map(lambda t: gratis.yahoo_ohlcv(t + ".BA", "10y"), arg)))
        E = dict(zip(ced, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), ced)))
        cal = list(ex.map(lambda t: gratis.yahoo_ohlcv(t, "10y"), ("GGAL.BA", "SPY")))
    A = {t: [{**x, "c": x["c"] / fx(x["fecha"]), "o": x["o"] / fx(x["fecha"])} for x in v if x["fecha"] >= fc[0]] for t, v in A.items() if len(v or []) > 200}
    E = {t: v for t, v in E.items() if len(v or []) > 200}
    sector = {k: v.get("sector") for k, v in yaml.safe_load(Path("config/emisores.yaml").read_text(encoding="utf-8")).items()}
    fa, fe = ([x["fecha"] for x in c] for c in cal)
    return A, [f for f in fa if f >= fc[0]], E, fe, sector


def main():
    A, fa, E, fe, sector = cargar()
    ta, CA, OA, MA = matriz(A, fa)
    te, CE, OE, ME = matriz(E, fe)
    ua, ue = 50_000, 5_000_000      # US$ operados por día típico, medidos antes de cada compra
    P(f"datos: {len(ta)} argentinas ({fa[0]} a {fa[-1]}) · {len(te)} de EE.UU. ({fe[0]} a {fe[-1]})")
    P(f"usables: argentinas {len(sirven(CA, MA, 300, 63, ua))} al principio, {len(sirven(CA, MA, len(CA)-65, 63, ua))} al final · EE.UU. {len(sirven(CE, ME, 300, 63, ue))} y {len(sirven(CE, ME, len(CE)-65, 63, ue))}")
    rng = np.random.default_rng(23)
    for nom, C, O, M, u in (("argentinas", CA, OA, MA, ua), ("EE.UU.", CE, OE, ME, ue)):
        prueba_a(nom, C, O, M, u, rng)
        prueba_ganadores(nom, C, M, u)
        prueba_b(nom, C, O, M, u)
        prueba_c(nom, C, O, M, u, rng)
        prueba_e(nom, C, O, M, u)
    prueba_d(ta, CA, OA, MA, sector, ua, rng)
    prueba_d2(CA, OA, MA, fa, ua, CE, OE, ME, fe, ue, rng)


if __name__ == "__main__":
    main()
