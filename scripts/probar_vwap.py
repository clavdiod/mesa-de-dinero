"""31/12/2026 (tweet de @waynehopec69 que pasó Clau): VWAP del día y VWAP anclado (precio promedio pesado por volumen desde un hecho importante).
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, listas de Wikipedia): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Fijado ANTES de mirar resultados; no se ajusta. Las láminas casi no dan números: los de abajo son propios.
ANCLAS (velas diarias, línea válida 120 ruedas):  SALTO = abre 4% o más arriba con 2,5 veces el volumen y cierra en la mitad de arriba del día (el salto del Cazador).
  PÁNICO = mínimo de 60 ruedas, cae 4% o más con 2,5 veces el volumen.   TECHO = el máximo de las últimas 120 ruedas.
1) COMPRA, 4 reglas:
  TOQUE SALTO / TOQUE PÁNICO = primera vez que el mínimo toca la línea (a 0,5%) entre 5 y 60 ruedas después del ancla, sin haber cerrado nunca debajo, y cierra arriba.
  RECUPERA SALTO / RECUPERA TECHO = tras 10 ruedas seguidas o más cerrando debajo, cierra arriba con 1,5 veces el volumen.
  Medida: 20 ruedas contra el promedio de todos los papeles ese día, después de 1,2% de comisión (60 informa).
  VARA: en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002) rango 95% (por semestres) sobre cero y también arriba de cero en el 30% final.
2) SALIDA del Cazador: compra el salto y lo sigue 60 ruedas con las alarmas de hoy, contra lo mismo más vender si cierra debajo de la línea del salto (A), o si lo hace con 1,5 veces
  el volumen (B). Lo vendido pasa al grupo, con comisión. VARA: en los DOS le gana a las alarmas de hoy con rango 95% sobre cero.  Testigo: la línea corrida 1 ATR al azar.
3) ARRIBA O ABAJO (informa): 10 ruedas después del salto, los que están arriba de la línea menos los que están debajo, 20 ruedas siguientes.
4) DEL DÍA (informa): CEDEARs en Nueva York, velas de 60 minutos de los últimos 2 años (Yahoo no da más). Al mediodía, arriba contra debajo del VWAP, y "recupera" (2 velas o más
  cerrando debajo y una que cierra arriba): cuánto hace el papel hasta el cierre. Hay que ganarle a 1,2% de comisión.
Testigo de compra: "tramposa" (mira el futuro) tiene que pasar.   Límite: solo papeles que hoy existen; el VWAP diario usa (máximo + mínimo + cierre) / 3.
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from probar_retroceso_sano import lista

COSTO, r2 = 1.2, A.r2
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def lineas(P):
    O, H, L, C, V = (P[k] for k in "OHLCV"); T, N = C.shape; pc = atras(C, 1)
    with np.errstate(all="ignore"):
        vr = V / atras(rol(V, 20, "mean"), 1); salto = (O / pc >= 1.04) & (vr >= 2.5) & ((C - L) / np.maximum(H - L, 1e-9) >= .5); panico = (L <= rol(L, 60, "min")) & (C / pc <= .96) & (vr >= 2.5); mx = rol(H, 120, "max")
    v = np.nan_to_num(V); pv = np.vstack([np.zeros(N), np.cumsum(np.nan_to_num((H + L + C) / 3) * v, 0)]); vv = np.vstack([np.zeros(N), np.cumsum(v, 0)]); col = np.arange(N); out = {}
    for k in ("SALTO", "PANICO", "TECHO"):
        an = np.full(N, -1); deb = np.zeros(N, int); nunca = np.ones(N, bool); toco = np.zeros(N, bool); W = np.full((T, N), np.nan); E = np.full((T, N), -1); D = np.zeros((T, N), int); PRI = np.zeros((T, N), bool)
        for t in range(T):
            nuevo = {"SALTO": salto, "PANICO": panico}[k][t] if k != "TECHO" else (H[t] >= mx[t])
            venc = (an >= 0) & (t - an > 120)
            if k == "TECHO" and venc.any() and t >= 120:
                j = np.flatnonzero(venc & ~nuevo); h = H[t - 119:t + 1, j]; b = np.isfinite(h).all(0); an[j] = np.where(b, t - 119 + np.argmax(np.nan_to_num(h), 0), -1); deb[j] = 0  # ancla nueva: se vuelve a contar
            else: an = np.where(venc, -1, an)
            an = np.where(nuevo, t, an); deb[nuevo] = 0; nunca[nuevo] = True; toco[nuevo] = False; ok = an >= 0; i = np.where(ok, an, 0)
            with np.errstate(all="ignore"): w = np.where(ok, (pv[t + 1] - pv[i, col]) / (vv[t + 1] - vv[i, col]), np.nan)
            W[t], E[t], D[t] = w, np.where(ok, t - an, -1), deb  # D: ruedas seguidas debajo HASTA AYER
            with np.errstate(all="ignore"): ab = C[t] < w; to = L[t] <= w * 1.005
            ed = t - an; PRI[t] = ok & nunca & ~toco & to & ~ab & (ed >= 5) & (ed <= 60); toco |= to & (ed >= 5); nunca &= ~ab; deb = np.where(ab, deb + 1, 0)
        out[k] = dict(w=W, edad=E, debajo=D, primero=PRI)
    return out, salto, vr


def senales(P, Z, vr):
    C = P["C"]; S = {}
    with np.errstate(all="ignore"):
        for n, k in (("SALTO", "SALTO"), ("PÁNICO", "PANICO")): S["TOQUE " + n] = Z[k]["primero"].copy()
        for k in ("SALTO", "TECHO"): S["RECUPERA " + k] = (Z[k]["debajo"] >= 10) & (C > Z[k]["w"]) & (vr >= 1.5)
    for s in S.values(): s[:260] = False
    return S


def compra(nom, P, Z, vr, fe, a, z, corte, sem):
    R = np.random.default_rng(20261231); S = senales(P, Z, vr); F = {h: PP.futuro(P, h) for h in (20, 60)}; res = {}
    with np.errstate(all="ignore"): G = {h: F[h] - np.nanmean(F[h], axis=1)[:, None] for h in F}
    S["tramposa"] = (S["RECUPERA TECHO"] | S["RECUPERA SALTO"]) & (np.nan_to_num(G[20]) > 0)
    for k, s in S.items():
        s = s.copy(); s[:a] = False; s[z:] = False; f = {"regla": k, "pasa": False}; res[k] = f
        for h in (20, 60):
            d, j = PP.unicas(s, F[h], 20)
            if len(d) < 30: f[f"a{h}"] = {"pocos": len(d)}; continue
            y, u = F[h][d, j], G[h][d, j] - COSTO; fi = d >= corte
            f[f"a{h}"] = {"n": len(d), "neto": r2(y.mean() - COSTO), "suben": r2((y > 0).mean() * 100), "neto_contra_grupo": [r2(u.mean()), A.rango(u, sem[d], R)], "final": [int(fi.sum()), r2(u[fi].mean()) if fi.any() else None]}
            if h == 20: f["pasa"] = bool(f["a20"]["neto_contra_grupo"][1][0] > 0 and (f["a20"]["final"][1] or 0) > 0)
        dice(nom, f)
    return res


def salida(nom, P, Z, salto, vr, a, z, sem, HP=60):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; R = np.random.default_rng(20261231); s = salto.copy(); s[:a] = False; s[min(z, len(C) - HP - 2):] = False; d, j = PP.unicas(s, PP.futuro(P, HP), 20); w = Z["SALTO"]["w"]
    if len(d) < 30: dice(nom, {"salida_pocos": len(d)}); return {}
    with np.errstate(all="ignore"):
        I = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()); atr = rol(np.fmax(H, atras(C, 1)) - np.fmin(P["L"], atras(C, 1)), 20, "mean")
    b = en[d + 1, j]; B = b[:, None]; n = np.arange(len(d)); k = np.arange(1, HP - 1); t = d[:, None] + k; jj = j[:, None]; c = C[t, jj]; fin = C[d + HP, j] / b
    m = np.maximum(np.maximum.accumulate(H[t, jj], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)]); mitad = np.where(m >= B * 1.05, B + (m - B) / 2, np.broadcast_to(B * .92, m.shape))
    si = c >= B * 1.12 * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); q = np.where(si.any(1), si.argmax(1), len(k) - 1); hoy = c <= np.where(toco, np.maximum(np.maximum(B, mitad[n, q][:, None]), m * .8), mitad)
    # la línea del salto que se compró (no la de un salto posterior)
    v = np.nan_to_num(P["V"]); tp = np.nan_to_num((H + P["L"] + C) / 3); tt = d[:, None] + np.arange(0, HP - 1); W = (np.cumsum(tp[tt, jj] * v[tt, jj], 1) / np.maximum(np.cumsum(v[tt, jj], 1), 1e-9))[:, 1:]; az = R.normal(0, 1, (len(d), 1)) * atr[d, j][:, None]
    reg = {"HOY": hoy, "A: o cierra debajo de la línea": hoy | (c < W), "B: o debajo con volumen": hoy | ((c < W) & (vr[t, jj] >= 1.5)), "línea sola": c < W, "testigo: línea corrida al azar": hoy | (c < W + az)}; o = {"mantener": (fin, n < 0)}; res = {}
    for x, h in reg.items():
        hay = h.any(1); e = d + 2 + np.where(hay, h.argmax(1), 0); p = en[e, j] / b; o[x] = (np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin), hay)
    y = o["HOY"][0]; dice(nom, {"salida_del_cazador": len(d)})
    for x, (ro, hay) in o.items(): res[x] = [r2((ro - y).mean() * 100), A.rango((ro - y) * 100, sem[d], R)]; dice(nom, {"salida": x, "termina": r2(ro.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "salta": r2(hay.mean() * 100), "contra_hoy": res[x]})
    return res


def lado(nom, P, Z, a, z, sem):
    R = np.random.default_rng(1); F = PP.futuro(P, 20)
    with np.errstate(all="ignore"): G = F - np.nanmean(F, axis=1)[:, None]; ar = P["C"] > Z["SALTO"]["w"]
    s = (Z["SALTO"]["edad"] == 10) & np.isfinite(G); s[:a] = False; s[z:] = False; d, j = np.nonzero(s); x, u = ar[d, j], G[d, j]
    if x.sum() < 20 or (~x).sum() < 20: return
    us = np.unique(sem[d]); K = R.integers(0, len(us), (4000, len(us))); q = [np.array([[u[(sem[d] == s) & g].sum(), ((sem[d] == s) & g).sum()] for s in us]) for g in (x, ~x)]
    with np.errstate(all="ignore"): v = q[0][K, 0].sum(1) / q[0][K, 1].sum(1) - q[1][K, 0].sum(1) / q[1][K, 1].sum(1)
    dice(nom, {"10 ruedas después del salto": {"arriba": [int(x.sum()), r2(u[x].mean())], "debajo": [int((~x).sum()), r2(u[~x].mean())], "diferencia": [r2(u[x].mean() - u[~x].mean()), [r2(p) for p in np.nanpercentile(v, [2.5, 97.5])]]}})


def todo(nom, P, fe, desde="0", hasta="9"):
    Z, salto, vr = lineas(P); a, z = max(260, int(np.searchsorted(fe, desde))), min(len(fe) - 2, int(np.searchsorted(fe, hasta))); corte = a + int((z - a) * .7); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    dice(nom, {"papeles": P["C"].shape[1], "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z]}); c = compra(nom, P, Z, vr, fe, a, z, corte, sem); s = salida(nom, P, Z, salto, vr, a, z, sem); lado(nom, P, Z, a, z, sem); return c, s


def dia(x):
    """Un papel, velas de 60 minutos: [(fecha, qué, % hasta el cierre)]."""
    q = x["indicators"]["quote"][0]; off = x["meta"].get("gmtoffset") or 0; d = pd.DataFrame({k: q[k] for k in ("high", "low", "close", "volume")}, index=pd.to_datetime(np.array(x["timestamp"]) + off, unit="s")).dropna(); d = d[d.volume > 0]; out = []
    for f, g in d.groupby(d.index.date):
        if len(g) < 6: continue
        c = g.close.to_numpy(); w = (((g.high + g.low + g.close) / 3 * g.volume).cumsum() / g.volume.cumsum()).to_numpy(); fin = c[-1]; out.append((str(f), "arriba" if c[2] > w[2] else "debajo", (fin / c[2] - 1) * 100)); ab = c < w
        for i in range(2, len(c) - 1):
            if ab[i - 1] and ab[i - 2] and not ab[i]: out.append((str(f), "recupera", (fin / c[i] - 1) * 100)); break
    return out


def intradia(tks):
    from mesa.datos import gratis
    def baja(t):
        for k in range(2):
            try: return dia(gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=730d&interval=60m", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0])
            except Exception: time.sleep(1 + k)
        return []
    with ThreadPoolExecutor(6) as ex: r = list(ex.map(baja, tks))
    d = pd.DataFrame([x for y in r for x in y], columns=["f", "q", "x"]); d = d[d.x.abs() < 40]; dice("DEL DÍA", {"papeles": sum(bool(y) for y in r), "desde": d.f.min(), "hasta": d.f.max()}); m = d.groupby(["f", "q"]).x.mean().unstack(); R = np.random.default_rng(1); normal = d[d.q != "recupera"].groupby("f").x.mean()
    for q in ("arriba", "debajo", "recupera"): dice("DEL DÍA", {"al": q, "casos": int((d.q == q).sum()), "hasta_el_cierre": r2(d[d.q == q].x.mean()), "sube": r2((d[d.q == q].x > 0).mean() * 100), "contra_el_grupo_del_día": r2((m[q] - normal).mean())})
    v = (m.arriba - m.debajo).dropna().to_numpy(); b = v[R.integers(0, len(v), (4000, len(v)))].mean(1); dice("DEL DÍA", {"arriba_menos_debajo": [r2(v.mean()), [r2(p) for p in np.percentile(b, [2.5, 97.5])]]})


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2002"]) > 320}, spy)[0]
    P = pan(ced); todo("CEDEARS_2002_2016", P, spy, hasta="2016-09"); c = todo("EXAMEN_CEDEARS", P, spy, desde="2016-12-27"); s = todo("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"}), spy); m = todo("SP400", pan(set(g4) - set(g5) - set(ced)), spy)
    print("@@ VARA COMPRA [CEDEARs, S&P 500, S&P 400 informa]", {k: [x[0][k]["pasa"] for x in (c, s, m)] for k in c[0]}, flush=True); print("@@ VARA SALIDA", {k: [bool(x[1][k][1][0] > 0) for x in (c, s, m)] for k in c[1] if k != "HOY"}, flush=True)
    intradia(ced)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); todo("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
