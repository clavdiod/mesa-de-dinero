"""30/12/2026 (pedido de Clau: "¿no querés analizar algo más que quizás se nos escapa, solo con los valores diarios?"). DECISIONES SIN COMISIÓN EXTRA. SOLO PRUEBA. NO mezclar en main.
Idea: las señales del gráfico rinden cerca de 1 punto y la comisión es 1,2. Sirven donde la operación ya está decidida. Datos diarios (Yahoo; IOL solo argentinas). Sin IA ni cartera.
Definido ANTES de mirar; no se ajusta. Mismos cuatro exámenes. Rango 99% por semestres. SIRVE si es mejor que cero en los cuatro y juntos el rango queda sobre cero.
1) CUÁL VENDER: tenés 3 (o 5) papeles y necesitás vender uno. Se sortean 200 veces, cada 5 ruedas. a) el de MENOS chance de suba según la v1; b) el de MÁS chance de meseta.
   Ventaja = lo que rindieron a 60 ruedas, en promedio, los candidatos menos lo que rindió el vendido (positivo = vendiste bien).
2) CÓMO ENTRAR: ya decidiste comprar. Lo normal es la apertura del día siguiente. Alternativas: a) el cierre de ese día; b) orden límite 1 "día típico" debajo del último cierre, válida 5 ruedas, y si no entra, al cierre de la quinta;
   c) lo mismo a 2 días típicos. (Día típico = desvío diario de 250 ruedas: 1% en KO, 3% en NVDA.) Ventaja = cuánto más barato se entra, en %. Todos los papeles, cada 5 ruedas.
   Y si depende de cómo viene: b) en el 20% que más subió en 5 ruedas ese día y en el 20% que más cayó.
Corregido con precios al azar, ANTES de ver datos reales: la ventaja se mide sobre el precio normal (1 - pagado/normal); al revés, el promedio se inflaba 0,2 sin que hubiera nada.
Son 9 pruebas: con 99% se espera menos de una falsa, y además se piden los cuatro exámenes.
"""
import csv, gc, io, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=False)
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teoria_dabul as TD, teoria_dabul_historia as HI, probar_permutacion as PP, probar_alarmas as A
from teoria_dabul import dice, r2


def pruebas(nom, D, mod, desde, hasta, R):
    fe, P = D["fe"], D["P"]; ok = D["ok"] & ((fe >= desde) & (fe < hasta))[:, None]; dd = [t for t in range(0, len(fe) - 6, 5) if ok[t].sum() >= 10]; out = {}
    for n in (3, 5):
        for q, e, lado in (("menos suba", "suba", -1), ("más meseta", "meseta", 1)):
            p = D.setdefault("rk", {}); k = (e, desde)
            if k not in p: p[k] = HI.puesto(D, mod, e, ok)
            v = []
            for t in dd: w = np.flatnonzero(ok[t]); c = w[np.argsort(R.random((200, len(w))), axis=1)[:, :n]]; f = D["F60"][t, c]; v.append((f.mean(1) - f[np.arange(200), (lado * p[k][t, c]).argmax(1)]).mean())
            out[f"vender 1 de {n}: {q}"] = (np.array(v), D["sem"][dd])
    O, L, C = P["O"], P["L"], P["C"]; s1 = TD.unidad(C) / 60 ** .5; r5 = np.full_like(C, np.nan); r5[5:] = C[5:] / C[:-5] - 1; m = {k: [] for k in ("cierre", "lim1", "lim2", "lim1 subió", "lim1 cayó")}
    for t in dd:
        w = np.flatnonzero(ok[t] & (O[t + 1] > 0)); b = O[t + 1, w]; m["cierre"].append(np.mean(1 - C[t + 1, w] / b) * 100); x = r5[t, w]; q1, q2 = np.nanpercentile(x, [20, 80])
        for z in (1, 2):
            lim = C[t, w] * np.exp(-z * s1[t, w]); pr = C[t + 5, w].copy(); ya = np.zeros(len(w), bool)
            for k in range(1, 6): h = ~ya & (L[t + k, w] <= lim); pr[h] = np.minimum(lim, O[t + k, w])[h]; ya |= h
            g = np.clip(1 - pr / b, -.5, .5) * 100; m[f"lim{z}"].append(g.mean())
            if z == 1: m["lim1 subió"].append(g[x >= q2].mean()); m["lim1 cayó"].append(g[x <= q1].mean())
    for k, n in (("cierre", "entrar al cierre"), ("lim1", "límite 1 día típico abajo"), ("lim2", "límite 2 días típicos abajo"), ("lim1 subió", "límite 1, papel que venía subiendo"), ("lim1 cayó", "límite 1, papel que venía cayendo")): out[n] = (np.array(m[k]), D["sem"][dd])
    for k, (v, s) in out.items(): dice(nom, {"decision": k, "fechas": len(v), "ventaja": r2(v.mean()), "rango99": TD.rango99(v, s, R)})
    return out


def main():
    from mesa.datos import gratis
    import teoria_dabul_arg as TA
    viejo = gratis._rango_q; gratis._rango_q = lambda r: f"period1=-252460800&period2={int(time.time())}" if r == "max" else viejo(r); R = np.random.default_rng(20261238)
    PP.OPC.update(entrada="O", monto=0.0); ced = PP.universo("cedears"); todo = A.bajar(ced, "max"); corta = lambda s, a: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= a]) > 400}
    sx = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [x["fecha"] for x in sx]; spy = np.array([x["c"] for x in sx], float); gs = [x for x in gratis.yahoo_ohlcv("^GSPC", "max") if x["fecha"] >= "1968"]; cl = [x["fecha"] for x in gs]; idx = np.array([x["c"] for x in gs], float)
    P, tk = PP.panel(corta(todo, "2002"), cal); N = len(tk); esc = np.zeros(N, bool); esc[np.random.default_rng(20261230).permutation(N)[: N // 2]] = True; mod, _, n = HI.entrenar(P, tk, cal, spy, esc); dice("v1", {"casos": n}); T = {}
    D = HI.armar(P, cal, spy); D["ok"] &= ~esc[None]; T[1] = pruebas("EX1_CEDEARS_2019", D, mod, "2019-04", "9", R); del D, P; gc.collect()
    D = HI.armar(PP.panel(corta(todo, "1968"), cl)[0], cl, idx); T[3] = pruebas("EX3_CEDEARS_VIEJOS", D, mod, "0", "2002-10", R); del D, todo; gc.collect()
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text; ot = A.bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}), "max")
    D = HI.armar(PP.panel(corta(ot, "1968"), cl)[0], cl, idx); T[4] = pruebas("EX4_SP_VIEJOS", D, mod, "0", "2002-10", R); T[2] = pruebas("EX2_SP_2019", D, mod, "2019-04", "9", R); del D, ot; gc.collect()
    for k in T[1]:
        v, s = (np.concatenate([T[e][k][i] for e in (1, 2, 3, 4)]) for i in (0, 1)); l = TD.rango99(v, s, R); m = [r2(T[e][k][0].mean()) for e in (1, 2, 3, 4)]; dice("VARA", {"decision": k, "por_examen": m, "juntos": [r2(v.mean()), l], "SIRVE": bool(min(m) > 0 and l[0] > 0), "PERJUDICA": bool(max(m) < 0 and l[1] < 0)})
    viv = [t for t in PP.universo("acciones") if "." not in t]; t_ = sorted(set(viv) | {"TS", "PSUR", "INDU", "CAPU", "IRCP"}); I = TA.bajar_iol(t_); Y = {t: gratis.yahoo_ohlcv(t + ".BA", "max") for t in viv}; ccl = TA.ccl_largo(Y, {a: gratis.yahoo_ohlcv(a, "max") for a in TA.PAR.values()}, pd.Series(gratis.series_macro(40)["ccl"]).sort_index())
    S = {t: v for t in t_ if len(v := TA.unir(I.get(t) or [], Y.get(t) or [], ccl)) > 400}; cu = pd.Series([x["fecha"] for v in S.values() for x in v]).value_counts(); fa = sorted(cu[cu >= 15].index); fin = {t: v[-1]["fecha"] for t, v in S.items()}; P, ta = PP.panel(S, fa); PP.OPC.update(entrada="C", monto=2e4)
    D = HI.armar(P, fa, pd.Series(spy, cal).reindex(sorted(set(cal) | set(fa))).ffill().bfill().reindex(fa).to_numpy()); D["ok"] &= np.array([[f < fin[t] for t in ta] for f in fa]); pruebas("ARGENTINAS", D, mod, "0", "9", R)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
