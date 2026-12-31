"""31/12/2026 (tweet de @GetMktStrength que pasó Clau): cuatro quiebres de base con sus láminas: VCP, caja sobre la media de 10, caja de Darvas y base semanal.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, listas de Wikipedia): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Fijado ANTES de mirar resultados; no se ajusta. Los números son los de las láminas; entre corchetes, los que faltaban y se completaron. Volumen contra el promedio de 50 ruedas.
  VCP: cierra arriba del techo de una base de 3 a 12 semanas (15 a 60 ruedas) con 1,5 veces el volumen; 2 a 5 caídas adentro, cada una menor que la anterior [caídas de 3% o
    más], la última menor a 8%; volumen seco al final [últimas 5 ruedas debajo del promedio]; tendencia alcista [arriba de la media de 200 y media de 21 subiendo].
    Alarma: debajo de la última caída. Sale: alarma o el doble de lo arriesgado (2R).
  CAJA10: subió 10% o más [en las 20 ruedas previas]; caja de 4 a 15 ruedas, 10% de alto como máximo, con todos los cierres arriba de la EMA10, y EMA10 arriba de la EMA21; cierra
    arriba con volumen [1,5 veces]. Alarma: debajo de la caja. Sale: cierre debajo de la EMA10.
  DARVAS: techo a 5% o menos del máximo de 52 semanas [5%] que aguanta 3 ruedas; piso que aguanta 3 ruedas; caja menor a 8%; cierra arriba con 1,5 veces el volumen.
    Alarma: el piso de la caja más nueva, que solo sube. Sale: cierre debajo.
  SEMANAL: base de 6 a 45 semanas, menor a 25%, después de una suba [20% en 26 semanas]; semanas cada vez más chicas [último tercio contra el primero]; media de 10 semanas subiendo;
    cierra la semana arriba con 2 veces el volumen de 30 semanas. Alarma: mínimo de las últimas 3 semanas. Sale: cierre semanal debajo de la media de 10 semanas.
Las alarmas se miran al cierre y se vende en la apertura siguiente. Tope 250 ruedas. Se compra en la apertura siguiente (argentinas, al cierre siguiente). Un papel no se repite
mientras está abierto. Comisión 1,2%.
VARA, para cada una, en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002): la ganancia neta le gana a tener el grupo en las mismas ruedas, con el
  rango 95% (por semestres) sobre cero, y también en el 30% final. Son 4 reglas: una sola que pase raspando se vuelve a examinar en el S&P 400 antes de creerle.
Informan: solo los papeles con fuerza relativa de 80 o más a 15% o menos de su máximo de 52 semanas ("los mejores" de las láminas); sin pedir volumen; a 60 ruedas fijas sin
  alarma; S&P 400 y argentinas.   Testigo: "tramposa" (mira el futuro) tiene que pasar.   Límite: solo papeles que hoy existen.
"""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from probar_retroceso_sano import lista

COSTO, r2, REGLAS = 1.2, A.r2, ("VCP", "CAJA10", "DARVAS", "SEMANAL")
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def caidas(h, l, m=.03):
    """Caídas de 3% o más dentro de la base, de techo a piso, en orden. Devuelve [(tamaño, piso)]."""
    out, tec, pis = [], h[0], l[0]
    baja = False
    for x, y in zip(h[1:], l[1:]):
        if not baja:
            if x > tec: tec = x; pis = y
            else: pis = min(pis, y)
            if pis <= tec * (1 - m): baja = True
        else:
            if y < pis: pis = y
            elif x >= pis * (1 + m): out.append((1 - pis / tec, pis)); tec, pis, baja = x, y, False
    if baja: out.append((1 - pis / tec, pis))
    return out


def preparar(P, fe):
    O, H, L, C, V = (P[k] for k in "OHLCV"); ema = lambda n: pd.DataFrame(C).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy(); T, N = C.shape
    with np.errstate(all="ignore"):
        K = dict(e10=ema(10), e21=ema(21), v50=atras(rol(V, 50, "mean"), 1), s200=rol(C, 200, "mean"), mx252=rol(H, 252, "max")); K["vr"] = V / K["v50"]
        f = sum(w * (C / atras(C, n) - 1) for w, n in ((.4, 63), (.2, 126), (.2, 189), (.2, 252))); K["rs"] = pd.DataFrame(f).rank(axis=1, pct=True).to_numpy() * 100
        d = pd.to_datetime(pd.Series(fe)); w = (d - pd.to_timedelta(d.dt.weekday, unit="D")).to_numpy(); K["ini"] = np.flatnonzero(np.r_[True, w[1:] != w[:-1]]); K["fin"] = np.r_[K["ini"][1:], T] - 1
        Vn = np.nan_to_num(V); K["W"] = (np.fmax.reduceat(H, K["ini"]), np.fmin.reduceat(L, K["ini"]), C[K["fin"]], np.add.reduceat(Vn, K["ini"])); K["w10"] = rol(K["W"][2], 10, "mean")
        ws = np.full(C.shape, np.nan); ws[K["fin"]] = K["w10"]; K["bajo10s"] = C < ws; K["piso_darvas"] = np.full(C.shape, np.nan)
    return K


def darvas(j, P, K):
    """Recorre un papel. Devuelve señales (t, piso, volumen) y anota el piso de la caja más nueva."""
    H, L, C = (P[k][:, j].tolist() for k in "HLC"); m = K["mx252"][:, j]; out = []; tec = it = pis = ip = None; ult = np.nan; q = K["piso_darvas"]
    for t in range(len(C)):
        if not C[t] == C[t]: continue
        if tec is None: tec, it, pis, ip = H[t], t, None, None; q[t, j] = ult; continue
        if pis is not None and t - ip > 3:  # caja formada
            if C[t] > tec:
                if (tec - pis) / tec <= .08 and tec >= .95 * m[t - 1]: out.append((t, pis))
                tec, it, pis, ip = H[t], t, None, None
            elif C[t] < pis or H[t] > tec: tec, it, pis, ip = H[t], t, None, None
        elif H[t] > tec: tec, it, pis, ip = H[t], t, None, None
        elif t - it >= 3:  # el techo aguantó 3 ruedas: se busca el piso
            if pis is None: s = it + 1 + int(np.argmin(L[it + 1:t + 1])); pis, ip = L[s], s
            elif L[t] < pis: pis, ip = L[t], t
        if pis is not None and t - ip >= 3: ult = pis
        q[t, j] = ult
    return out


def senales(P, K):
    """{regla: [(t, j, alarma, con volumen)]}, todo con datos hasta el cierre de t."""
    H, L, C = P["H"], P["L"], P["C"]; T, N = C.shape; S = {k: [] for k in REGLAS}; WH, WL, WC, WV = K["W"]
    with np.errstate(all="ignore"):
        mx14 = atras(rol(H, 14, "max"), 1); cand = (C > mx14) & (atras(C, 1) <= mx14 * 1.0001) & (C > K["s200"]) & (K["e21"] > atras(K["e21"], 5)); seco = atras(rol(P["V"], 5, "mean"), 1) < K["v50"]
        for t, j in zip(*np.nonzero(cand & seco)):
            if t < 260: continue
            h = H[t - 60:t, j]; i = int(60 - np.nanargmax(h)) if np.isfinite(h).all() else 0
            if not (15 <= i <= 59 and C[t, j] > h.max()): continue
            c = caidas(H[t - i:t, j], L[t - i:t, j])
            if 2 <= len(c) <= 5 and all(a[0] > b[0] for a, b in zip(c, c[1:])) and c[-1][0] < .08: S["VCP"].append((t, j, c[-1][1], K["vr"][t, j] >= 1.5))
        sobre = C > K["e10"]; ok = np.zeros(C.shape, bool); piso = np.full(C.shape, np.nan)
        for n in range(4, 16):
            te, pi = atras(rol(H, n, "max"), 1), atras(rol(L, n, "min"), 1); antes = atras(rol(H, n, "max"), 1) / atras(rol(L, 20, "min"), n + 1) - 1 >= .10
            x = (C > te) & (pi >= te * .90) & (atras(rol(sobre.astype(float), n, "sum"), 1) == n) & (K["e10"] > K["e21"]) & antes; ok |= x; piso = np.where(x, pi, piso)
        ok[:260] = False; S["CAJA10"] = [(t, j, piso[t, j], K["vr"][t, j] >= 1.5) for t, j in zip(*np.nonzero(ok))]
        for j in range(N): S["DARVAS"] += [(t, j, p, K["vr"][t, j] >= 1.5) for t, p in darvas(j, P, K) if t >= 260]
        v30 = atras(rol(WV, 30, "mean"), 1); mx6 = atras(rol(WH, 6, "max"), 1); sube = K["w10"] > atras(K["w10"], 1); r = (WH - WL) / WC
        for s, j in zip(*np.nonzero((WC > mx6) & sube)):
            if s < 75: continue
            h = WH[s - 45:s, j]
            if not np.isfinite(h).all(): continue
            n = 45 - int(np.argmax(h)); k = max(2, n // 3); b = slice(s - n, s)
            if n < 6 or n >= 45 or not WC[s, j] > h.max(): continue
            if WL[b, j].min() < h.max() * .75 or h.max() / np.nanmin(WL[s - n - 26:s - n, j]) < 1.2 or r[s - k:s, j].mean() >= r[s - n:s - n + k, j].mean(): continue
            S["SEMANAL"].append((K["fin"][s], j, WL[s - 2:s + 1, j].min(), WV[s, j] >= 2 * v30[s, j]))
    return S


def operar(P, K, regla, t, j, st, tope=250):
    X, C = P[PP.OPC["entrada"]], P["C"]; e = t + 1; z = min(e + tope, len(C) - 1); pe = X[e, j]
    if regla == "fijo": z = t + 60; return e, pe, min(z, len(C) - 1), C[min(z, len(C) - 1), j], z < len(C)
    if not st < pe: return None
    c = C[e:z, j]; m = c < st
    if regla == "VCP": m = m | (c >= pe + 2 * (pe - st))
    elif regla == "CAJA10": m = m | (c < K["e10"][e:z, j])
    elif regla == "DARVAS": m = c < np.fmax.accumulate(np.fmax(K["piso_darvas"][e:z, j], st))
    elif regla == "SEMANAL": m = m | K["bajo10s"][e:z, j]
    k = int(m.argmax()) if len(m) else 0
    return (e, pe, e + k + 1, X[e + k + 1, j], True) if len(m) and m[k] else (e, pe, z, C[z, j], False)


def medir(nom, P, fe, desde="0", hasta="9"):
    K = preparar(P, fe); S = senales(P, K); C = P["C"]; R = np.random.default_rng(20261231); a, z = max(260, int(np.searchsorted(fe, desde))), min(len(fe) - 3, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    ok = np.isfinite(PP.futuro(P, 2)); F = PP.futuro(P, 20); res = {}
    with np.errstate(all="ignore"): I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum(); G = F - np.nanmean(F, axis=1)[:, None]; mejor = (K["rs"] >= 80) & (C >= .85 * K["mx252"])
    dice(nom, {"papeles": C.shape[1], "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z]})
    var = [(r, r, lambda s: s[3]) for r in REGLAS] + [(r + " solo los mejores", r, lambda s: s[3] and mejor[s[0], s[1]]) for r in REGLAS] + [(r + " sin pedir volumen", r, lambda s: True) for r in REGLAS] + [(r + " a 60 ruedas fijas", "fijo", lambda s: s[3]) for r in REGLAS] + [("tramposa", "CAJA10", lambda s: G[s[0], s[1]] > 0)]
    for k, sal, filtro in var:
        base = "CAJA10" if k == "tramposa" else k.split()[0]; ops = []; lib = {}
        for s in sorted(S[base], key=lambda s: s[0]):
            t, j, st, _ = s
            if not (a <= t < z and ok[t, j]) or t < lib.get(j, -1) or not filtro(s): continue
            r = operar(P, K, sal, t, j, st)
            if r is None or (sal == "fijo" and not r[4]): continue
            ops.append((t, j, st, *r)); lib[j] = r[2]
        f = {"regla": k, "n": len(ops)}; res[k] = f; f["pasa"] = False
        if len(ops) < 30: dice(nom, f); continue
        T, E, pe, s, ps = (np.array([o[i] for o in ops]) for i in (0, 3, 4, 5, 6)); st = np.array([o[2] for o in ops]); b = (ps / pe - 1) * 100; n = b - COSTO; ini = E - 1 if PP.OPC["entrada"] == "O" else E
        g = b - (np.exp(I[s - 1 if PP.OPC["entrada"] == "O" and sal != "fijo" else s] - I[ini]) - 1) * 100; fi = T >= corte
        f.update({"neto": [r2(n.mean()), A.rango(n, sem[T], R)], "mediana": r2(np.median(n)), "ganan": r2((n > 0).mean() * 100), "ganadora_y_perdedora": [r2(n[n > 0].mean()), r2(n[n <= 0].mean())], "ruedas": r2((s - E).mean()), "riesgo_a_la_alarma": r2(np.median(1 - st / pe) * 100),
                  "sin_comision_contra_grupo": [r2(g.mean()), A.rango(g, sem[T], R)], "neto_contra_grupo": [r2(g.mean() - COSTO), A.rango(g - COSTO, sem[T], R)], "final_neto_contra_grupo": [int(fi.sum()), r2(g[fi].mean() - COSTO) if fi.any() else None], "sin_5pct_mejores": r2(np.sort(n)[: -max(1, len(n) // 20)].mean())})
        f["pasa"] = bool(f["neto_contra_grupo"][1][0] > 0 and (f["final_neto_contra_grupo"][1] or 0) > 0); dice(nom, f)
    return res, S, K


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2002"]) > 320}, spy)
    P, tk = pan(ced); medir("CEDEARS_2002_2016", P, spy, hasta="2016-11"); c, S, _ = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    dice("HOY CEDEARS", {r: sorted([tk[j], spy[t]] for t, j, st, v in S[r] if v and t >= len(spy) - 5) for r in REGLAS})
    s = medir("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"})[0], spy)[0]; m = medir("SP400", pan(set(g4) - set(g5) - set(ced))[0], spy)[0]
    print("@@ VARA [CEDEARs, S&P 500, S&P 400 informa]", {k: [x[k]["pasa"] for x in (c, s, m)] for k in c}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
