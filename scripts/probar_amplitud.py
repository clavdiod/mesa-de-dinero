"""30/12/2026 (Clau, por la "tabla periódica" de un tweet de @hb_stocks): comprar solo con el mercado a favor, y vender en subas de 40%.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
Exámenes: CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002. Argentinas (dólares, US$ 100.000 por día) solo informan.
Compras: COMUN = papel arriba de su media de 200, una cada 30 ruedas (día 8 del ciclo; pruebas anteriores usaron 0, 15, 30 y 45).
  GAP = gap con volumen, la regla del Cazador (un caso por papel cada 20 ruedas). Se decide con el cierre y se opera en la apertura siguiente
  (argentinas: cierre siguiente). Comisión 1,2% ida y vuelta.
HOY = alarmas de la mesa: tope 8% abajo; desde +5%, la mitad de lo mejor ganado; al llegar a +12%, 20% debajo del máximo, nunca debajo de la compra.
A) A FAVOR = al cierre de la señal, SPY arriba de sus medias de 10 y de 20 Y en las últimas 10 ruedas hubo más subas que bajas (papeles del examen).
   Argentinas: en lugar de SPY, el promedio del grupo. Se sigue la compra 60 ruedas con las alarmas de HOY; lo vendido queda en efectivo.
   GANA = comprar a favor menos comprar en contra: rango 95% (por semestres) sobre cero Y por encima del 97,5% del azar, en COMUN en los DOS exámenes; y GAP
   mayor que cero en los dos.
   CUIDA = en COMUN, en los dos: terminan ganando 5 de cada 100 compras más que entre todas, y el promedio no es más de 0,25 peor.
   (Corregido con datos inventados, antes de la corrida real: el peor 5% no podía mejorar, porque la alarma de 8% ya lo corta. Sin efecto
   real, el rango por semestres da falso positivo 3 de cada 100 veces en 120 mercados inventados; se agregó superar al azar.)
   Informan: solo índice; solo amplitud; amplitud de un día; mantener 60 ruedas sin alarmas; esperar hasta 20 ruedas a que se ponga a favor;
   azar (la misma señal corrida en el tiempo).
B) SUBA_40 = vender todo en la apertura siguiente al primer cierre con +40% sobre la compra; lo vendido pasa al promedio del grupo, con costo.
   Contra HOY, mismas compras COMUN, a 120 ruedas. Informan: MITAD_40; RAPIDA_40 (+40% en 20 ruedas, con el papel ganando); 60 ruedas; GAP.
   GANA = contra HOY, rango 95% entero sobre cero en los dos. CUIDA = donde actúa, el peor 5% mejora 2 puntos o más y no cuesta más de 0,25.
Límites: solo papeles que hoy existen (la amplitud se cuenta con ellos); sin votos, noticias ni dividendos."""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2
dice = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)


def favor(ind, C, V):
    """{nombre: 1 a favor, 0 en contra, nan sin dato}, con lo sabido al cierre de cada rueda."""
    s = pd.Series(ind)
    with np.errstate(all="ignore"): r = C / atras(C, 1) - 1
    ok = np.isfinite(r) & (V > 0); n = ok.sum(1); a = ((r > 0) & ok).sum(1) - ((r < 0) & ok).sum(1); a = pd.Series(np.where(n >= 15, a / np.maximum(n, 1), np.nan))
    m10, m20 = s.rolling(10).mean(), s.rolling(20).mean(); i = ((s > m10) & (s > m20)).astype(float).where(m20.notna()); am = a.rolling(10).sum(); b = (am > 0).astype(float).where(am.notna()); u = (a > 0).astype(float).where(a.notna())
    return {k: v.to_numpy() for k, v in {"A_FAVOR": (i * b), "solo_indice": i, "solo_amplitud": b, "indice_y_amplitud_1_dia": i * u}.items()}


def dif(x, g, s, R, n=4000):
    """Promedio a favor menos en contra, sorteando semestres enteros."""
    u, z = np.unique(s, return_inverse=True); b = lambda m: (np.bincount(z[m], x[m], len(u)), np.bincount(z[m], minlength=len(u)).astype(float))
    (s1, c1), (s0, c0) = b(g), b(~g); k = R.integers(0, len(u), (n, len(u)))
    with np.errstate(all="ignore"): d = s1[k].sum(1) / c1[k].sum(1) - s0[k].sum(1) / c0[k].sum(1)
    return [r2(x[g].mean() - x[~g].mean()), [r2(q) for q in np.nanpercentile(d, [2.5, 97.5])]]


def plan_hoy(P, I, d, j, HP):
    """Alarmas de HOY sobre cada compra. Devuelve resultado en efectivo, reinvertido, sin alarmas, y lo necesario para otras ventas."""
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; T = len(C); b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); jj = j[:, None]
    k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, jj]; fin = C[d + HP, j] / b; K = len(k)
    m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
    v = np.where(m >= B * 1.05, B + (m - B) / 2, B * .92); si = c >= B * 1.12 * .99
    toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), K - 1)
    v = np.where(toco, np.maximum(np.maximum(B, v[n, q][:, None]), m * .8), v); h = c <= v; hay = h.any(1)
    e = np.where(hay, d + 1 + h.argmax(1) + 1, d + HP); p = np.where(hay, en[np.minimum(e, T - 1), j] / b, fin)
    ca = np.where(hay, p * (1 - COSTO / 100), fin - COSTO / 100); ro = np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin)
    return dict(ca=(ca - 1) * 100, ro=ro, fin=(fin - 1) * 100 - COSTO, b=b, B=B, c=c, t=t, e=e, K=K, jj=jj)


def senales(P, a, HP):
    C = P["C"]; T, N = C.shape; F = PP.futuro(P, 20)
    with np.errstate(all="ignore"): S = (C > rol(C, 200, "mean")) & ((np.arange(T)[:, None] + np.arange(N) * 7) % 30 == 8) & np.isfinite(F)
    g = PP.s_gap(P); out = {}
    for k, s in (("COMUN", S), ("GAP", g)):
        s = s.copy(); s[:a] = False; s[T - HP - 3:] = False; out[k] = np.nonzero(s) if k == "COMUN" else PP.unicas(s, F)
    return out


def parte_a(nom, P, I, fav, fe, sem, a, R):
    C, en = P["C"], P[PP.OPC["entrada"]]; out = {}
    for tipo, (d, j) in senales(P, a, 60).items():
        o = plan_hoy(P, I, d, j, 60); x = o["ca"]; s = sem[d]
        dice(nom, "A", tipo, {"n": len(d), "papeles": len(set(j)), "desde": fe[d.min()], "hasta": fe[d.max()], "todas": r2(x.mean()), "peor5_todas": r2(A.peor(x)), "terminan_ganando": r2((x > 0).mean() * 100)} if len(d) else {"n": 0})
        for q, f in fav.items():
            y = f[d]; ok = np.isfinite(y); g = y[ok] > .5; z, w = x[ok], s[ok]
            if min(g.sum(), (~g).sum()) < 40: dice(nom, "A", tipo, q, {"pocos": [int(g.sum()), int((~g).sum())]}); continue
            r = {"a_favor_n": int(g.sum()), "en_contra_n": int((~g).sum()), "a_favor": r2(z[g].mean()), "en_contra": r2(z[~g].mean()), "dif": dif(z, g, w, R), "ganan_pct": [r2((z[g] > 0).mean() * 100), r2((z[~g] > 0).mean() * 100)],
                 "peor5": [r2(A.peor(z[g])), r2(A.peor(z[~g])), r2(A.peor(z))], "sin_alarmas_dif": dif(o["fin"][ok], g, w, R)}
            if q == "A_FAVOR":
                T0 = np.flatnonzero(np.isfinite(f)); T0 = T0[T0 >= a]; L = len(T0); base = f[T0] > .5; pos = d - T0[0]; v = (pos >= 0) & (pos < L); az = []
                for c in R.integers(60, L - 60, 1000): gg = np.roll(base, c)[pos[v]]; az.append(x[v][gg].mean() - x[v][~gg].mean())
                r["azar_95"] = [r2(u) for u in np.percentile(az, [2.5, 97.5])]
                r["GANA"] = bool(r["dif"][1][0] > 0 and r["dif"][0] > r["azar_95"][1]); r["positivo"] = r["dif"][0] > 0; r["CUIDA"] = bool(((z[g] > 0).mean() - (z > 0).mean()) * 100 >= 5 and z[g].mean() - z.mean() >= -.25); out[tipo] = r
                # esperar: en contra hoy, comprar en la apertura siguiente al primer día a favor (hasta 20 ruedas)
                dc, jc = d[ok][~g], j[ok][~g]; m = np.array([[f[i + h] > .5 if i + h < len(f) else False for h in range(1, 21)] for i in dc]); hay = m.any(1); w1 = dc + 1 + m.argmax(1)
                hay &= w1 + 63 < len(C); pr = (en[w1[hay] + 1, jc[hay]] / en[dc[hay] + 1, jc[hay]] - 1) * 100; mv = pd.Series(np.isfinite(pr))
                e2 = plan_hoy(P, I, w1[hay], jc[hay], 60)["ca"]
                r["esperar"] = {"casos": int(hay.sum()), "ruedas_mediana": r2(np.median(w1[hay] - dc[hay])), "precio_despues_contra_antes": r2(np.nanmean(pr)), "salio_mas_barato_pct": r2((pr < 0).mean() * 100),
                                "resultado_esperando": r2(np.nanmean(e2)), "resultado_sin_esperar": r2(x[ok][~g][hay].mean())}
            dice(nom, "A", tipo, q, r)
    return out


def parte_b(nom, P, I, sem, a, R):
    C, en = P["C"], P[PP.OPC["entrada"]]; out = {}
    with np.errstate(all="ignore"): r20 = C / atras(C, 20) - 1
    for HP in (120, 60):
        for tipo, (d, j) in senales(P, a, HP).items():
            if len(d) < 60: dice(nom, "B", HP, tipo, {"pocos": len(d)}); continue
            o = plan_hoy(P, I, d, j, HP); ro, s = o["ro"], sem[d]; If = I[d + HP]
            up = o["c"] >= o["B"] * 1.4; ra = (r20[o["t"], o["jj"]] >= .4) & (o["c"] > o["B"])
            for q, z, fr in (("SUBA_40", up, 1.), ("MITAD_40", up, .5), ("RAPIDA_40", ra, 1.)):
                h = z.argmax(1); x = d + 1 + h + 1; act = z.any(1) & (x < o["e"])
                if act.sum() < 40: dice(nom, "B", HP, tipo, q, {"pocos": int(act.sum())}); continue
                xx = np.where(act, x, 0); y = en[xx, j] / o["b"] * (1 - COSTO / 100) * If / I[xx]; rr = np.where(act, fr * y + (1 - fr) * ro, ro); dd = (rr - ro) * 100
                f = {"n": len(d), "actua_en": int(act.sum()), "contra_hoy": [r2(dd.mean()), A.rango(dd, s, R)], "donde_actua": [r2(dd[act].mean()), A.rango(dd[act], s[act], R)], "regla": r2(rr[act].mean() * 100 - 100), "hoy": r2(ro[act].mean() * 100 - 100),
                     "peor5": [r2(A.peor(rr[act]) * 100 - 100), r2(A.peor(ro[act]) * 100 - 100)], "le_gana_a_hoy_pct": r2((dd[act] > 0).mean() * 100)}
                f["GANA"] = f["contra_hoy"][1][0] > 0; f["CUIDA"] = bool(f["peor5"][0] - f["peor5"][1] >= 2 and f["donde_actua"][0] >= -.25); out[HP, tipo, q] = f; dice(nom, "B", str(HP), tipo, q, f)
    return out


def medir(nom, P, fe, ind=None, desde="0"):
    C = P["C"]; R = np.random.default_rng(20261230)
    with np.errstate(all="ignore"): G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    I = np.exp(G); a = max(261, int(np.searchsorted(fe, desde))); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    fav = favor(I if ind is None else ind, C, P["V"]); f = fav["A_FAVOR"][a:]; f = f[np.isfinite(f)]
    dice(nom, "SEÑAL", {"dias_a_favor_pct": r2(f.mean() * 100), "cambios_por_anio": r2((np.diff(f) != 0).sum() / len(f) * 252), "ultima_rueda": fe[-1], "hoy": {k: (None if np.isnan(v[-1]) else int(v[-1])) for k, v in fav.items()}})
    return parte_a(nom, P, I, fav, fe, sem, a, R), parte_b(nom, P, I, sem, a, R)


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    sp = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; spy = [x["fecha"] for x in sp]; ind = np.array([x["c"] for x in sp], float)
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); x = medir("CEDEARS", P, spy, ind, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("SP500", P, spy, ind)
    c = [z[0].get("COMUN", {}) for z in (x, y)]; g = [z[0].get("GAP", {}) for z in (x, y)]
    dice("VARA A", {"gana_comun": [z.get("GANA") for z in c], "gap_positivo": [z.get("positivo") for z in g], "GANA": all(z.get("GANA") for z in c) and all(z.get("positivo") for z in g), "CUIDA": all(z.get("CUIDA") for z in c)})
    b = [z[1].get((120, "COMUN", "SUBA_40"), {}) for z in (x, y)]; dice("VARA B", {v: [z.get(v) for z in b] for v in ("GANA", "CUIDA")})
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
