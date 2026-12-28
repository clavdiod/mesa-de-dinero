"""27/12/2026 (Clau: "que ninguna enseñanza se oponga a otra"): los choques entre reglas, medidos con las funciones REALES de la mesa.
SOLO PRUEBA, fuentes públicas (Yahoo, data912): sin IOL, sin IA, sin la base. Definido ANTES de mirar.
A) CEDEARs que marca Wall Street (arriba de la media de 200 y 30% más fuerte en 12 meses sin el último), cada 10 ruedas desde 12/2016: se arma el plan
   del Comité (riesgo.armar_plan, 60 ruedas) y la revisión en frío como hoy (medida a UN mes) y a su propio plazo (ruedas=60, como ya se hace con las posiciones).
   Resultado: orden límite que vale 5 ruedas; stop, objetivo o 60 ruedas; si toca los dos el mismo día, stop; comisión 1,2%.
B) Acciones argentinas (dólares CCL, US$ 100.000 por día): plan a 20 ruedas, en todas las fechas, separando las que "siguen cayendo" (el Comité las frena).
C) Pánico de CEDEARs (cae 10% o más en 20 ruedas con volumen de 1,5 veces): 63 ruedas, alarma -25%, objetivo +20%. ¿Rinde distinto si Wall Street vota en contra?
Comparación: el promedio del grupo en las mismas ruedas. Rango 95% sorteando semestres. Límite: solo papeles que hoy existen."""
import json, os, sys, time
from collections import Counter, defaultdict
from datetime import date
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from mesa.agentes import colas, estructura, ficha_frio, riesgo

colas.para_ficha = lambda *a, **k: None  # solo informa: no cambia el veredicto
COM, G = 1.2, {}
r2 = lambda v: round(float(v), 2)


class Ctx:
    def __init__(s, t, v, f): s.t, s.v, s.fecha, s.cache = t, v, f, s
    def titulo(s, tk): return s.t
    def velas(s, tk): return s.v


def corta(m):
    for k, x in (("más alto de su rango de 3 meses", "techo de 3 meses"), ("no paga el riesgo", "la suba típica no paga el stop"), ("arriesgás", "sin lugar hasta el máximo del año"), ("más alto de los precios del último año", "20% más caro del año"),
                 ("no hay lugar", "sin lugar hasta el máximo (a su plazo)"), ("pegada a un piso", "pegada a un piso"), ("arriba del máximo del último año", "objetivo arriba del máximo del año"), ("fuera del rango normal", "objetivo fuera del rango de UN mes"),
                 ("tocó el stop más", "tocó más el stop"), ("caso típico", "caso típico negativo"), ("MACD acaba", "MACD cruzó abajo"), ("MACD negativo", "MACD negativo"), ("RSI arriba", "RSI arriba de 70")):
        if k in m: return x
    return m[:40]


def uno(k):
    i, j, ruedas, grupo = k; P, fe, I = G["P"], G["fe"], G["I"]; a = max(0, i - 420); O, H, L, C, V = (P[x][:, j] for x in "OHLCV")
    ok = [t for t in range(a, i + 1) if np.isfinite(C[t]) and np.isfinite(O[t]) and np.isfinite(H[t]) and np.isfinite(L[t])]
    if len(ok) < 300: return None
    v = [{"fecha": fe[t], "apertura": O[t], "maximo": H[t], "minimo": L[t], "cierre": C[t], "volumen": V[t]} for t in ok]; px = float(C[i]); var = (C[i] / C[i - 1] - 1) * 100
    pl = riesgo.armar_plan(Ctx({"ultimo": px, "variacion": var, "grupo": grupo}, v, date.fromisoformat(fe[i])), "X", ruedas)
    if not pl: return None
    d = pl.dict(); est = estructura.leer(v[:-1], px, grupo); hoy = ficha_frio.ficha(v[:-1], px, d, est, [], grupo, None, [], var); suyo = ficha_frio.ficha(v[:-1], px, {**d, "ruedas": ruedas}, est, [], grupo, None, [], var)
    e, s, o = pl.entrada, pl.stop, pl.objetivo; f = next((t for t in range(i + 1, i + 6) if L[t] <= e), None); res = gr = None
    if f is not None:
        fin = f + ruedas
        if fin >= len(C): return None
        ent = min(e, O[f]); sal, t = C[fin], fin
        for q in range(f, fin + 1):
            if L[q] <= s: sal, t = (min(s, O[q]) if q > f else s), q; break
            if H[q] >= o and q > f: sal, t = max(o, O[q]), q; break
        res = (sal / ent - 1) * 100 - COM; gr = (np.exp(I[t] - I[f - 1]) - 1) * 100
    return {"i": i, "res": res, "gr": gr, "hoy": hoy and hoy["veredicto"], "suyo": suyo and suyo["veredicto"], "m_hoy": [corta(m) for m in (hoy["entrada_cara"] + hoy["alertas"])] if hoy else [], "m_suyo": [corta(m) for m in (suyo["entrada_cara"] + suyo["alertas"])] if suyo else [],
            "cay": bool(est and (est["estado"] == "cayendo" or est.get("minimo_anual") == "perforado")), "riesgo": pl.riesgo_pct, "obj": pl.recompensa_pct}


def st(xs, sem):
    y = [x for x in xs if x["res"] is not None]
    if len(y) < 25: return {"marcadas": len(xs), "compradas": len(y), "sin": "pocas"}
    n, g = np.array([x["res"] for x in y]), np.array([x["gr"] for x in y]); s = sem[[x["i"] for x in y]]; R = np.random.default_rng(1); q = A.rango(n - g, s, R)
    return {"marcadas": len(xs), "compradas": len(y), "neto": r2(n.mean()), "neto_rango": A.rango(n, s, R), "mediana": r2(np.median(n)), "ganan": r2((n > 0).mean() * 100), "contra_grupo": r2((n - g).mean()), "rango": q, "peor5": r2(A.peor(n))}


def informar(nom, rs, sem):
    dice = lambda k, o: print("@@", nom, k, json.dumps(o, ensure_ascii=False), flush=True); rs = [r for r in rs if r and r["hoy"]]; n = len(rs)
    dice("plan_mediana", {"stop_pct": r2(np.median([r["riesgo"] for r in rs])), "objetivo_pct": r2(np.median([r["obj"] for r in rs]))})
    for k, m in (("hoy", "m_hoy"), ("suyo", "m_suyo")):
        dice("veredictos_" + k, {a: r2(b / n * 100) for a, b in Counter(r[k] for r in rs).items()}); c = Counter(x for r in rs for x in set(r[m])); solo = Counter(r[m][0] for r in rs if len(set(r[m])) == 1)
        dice("motivos_" + k + "_pct", {a: r2(b / n * 100) for a, b in c.most_common(14)}); dice("frenada_solo_por_" + k + "_pct", {a: r2(b / n * 100) for a, b in solo.most_common(8)})
    dice("TODAS", st(rs, sem))
    for k in ("hoy", "suyo"): dice("pasan_" + k, st([r for r in rs if r[k] == "acompañan"], sem)); dice("frenadas_" + k, st([r for r in rs if r[k] != "acompañan"], sem))
    dice("pasan_suyo_y_hoy_no", st([r for r in rs if r["suyo"] == "acompañan" and r["hoy"] != "acompañan"], sem)); dice("suyo_no_cara", st([r for r in rs if r["suyo"] not in ("cara",)], sem))
    for m in ("objetivo fuera del rango de UN mes", "pegada a un piso", "20% más caro del año", "techo de 3 meses"): dice("sin_ese_unico_freno: " + m, st([r for r in rs if set(r["m_hoy"]) == {m}], sem))
    dice("siguen_cayendo", st([r for r in rs if r["cay"]], sem)); dice("no_siguen_cayendo", st([r for r in rs if not r["cay"]], sem))
    dice("cayendo_que_pasa_la_ficha", st([r for r in rs if r["cay"] and r["hoy"] == "acompañan"], sem))


def prepara(P, fe):
    with np.errstate(all="ignore"): G.update(P=P, fe=fe, I=np.log1p(np.nan_to_num(np.nanmean(np.clip(P["C"] / atras(P["C"], 1) - 1, -.6, .6), axis=1))).cumsum())
    return np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])


def correr(ks):
    with Pool(4) as p: return p.map(uno, ks, chunksize=50)


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2014-06"]
    ser = {t: w for t, v in A.bajar(PP.universo("cedears"), "max").items() if len(w := [x for x in v if x["fecha"] >= "2014-06"]) > 320}
    P, _ = PP.panel(ser, spy); sem = prepara(P, spy); C, V = P["C"], P["V"]; a = np.searchsorted(spy, "2016-12-27")
    with np.errstate(all="ignore"):
        tend = C > rol(C, 200, "mean"); mom = atras(C, 21) / atras(C, 252) - 1; p70, p30 = (np.nanpercentile(mom, q, axis=1)[:, None] for q in (70, 30)); fav, con = tend & (mom >= p70), ~tend & (mom <= p30) & np.isfinite(mom)
        vr = rol(V, 20, "mean") / atras(rol(V, 40, "mean"), 20); r20 = C / atras(C, 20) - 1; pan = (r20 <= -.10) & (r20 >= -.6) & (vr >= 1.5) & (vr <= 10)
    informar("A CEDEARS momentum", correr([(i, j, 60, "cedears") for i in range(a, len(spy) - 7, 10) for j in np.flatnonzero(fav[i])]), sem)
    F = PP.futuro(P, 63); O, H, L = P["O"], P["H"], P["L"]
    def pos(S):
        S = S.copy(); S[:a] = False; d, j = PP.unicas(S, F, 63); y = []
        for i, b in zip(d, j):
            e = O[i + 1, b]; sal, t = C[i + 63, b], i + 63
            for q in range(i + 1, i + 64):
                if L[q, b] <= e * .75: sal, t = min(e * .75, O[q, b]), q; break
                if H[q, b] >= e * 1.2: sal, t = max(e * 1.2, O[q, b]), q; break
            y.append({"i": i, "res": (sal / e - 1) * 100 - COM, "gr": (np.exp(G["I"][t] - G["I"][i]) - 1) * 100})
        return st(y, sem)
    for k, S in (("todos", pan), ("Wall Street en contra", pan & con), ("Wall Street a favor o neutral", pan & ~con & np.isfinite(mom)), ("Wall Street en contra, sin panico", con & ~pan)): print("@@ C PANICO", k, json.dumps(pos(S), ensure_ascii=False), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); sem = prepara(P, fe)
    with np.errstate(all="ignore"): liq = rol(P["C"] * P["V"], 20, "mean") >= 1e5
    informar("B ARGENTINAS 20 ruedas", correr([(i, j, 20, "acciones") for i in range(300, len(fe) - 7, 5) for j in np.flatnonzero(liq[i])]), sem)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
