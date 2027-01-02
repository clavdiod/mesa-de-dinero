"""02/01/2027 (informe "Cementerio de estrategias" de @adrianeltrader que pasó Clau): quiebre del máximo de la semana pasada, llevado de minutos del Nasdaq a velas diarias.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, listas de Wikipedia): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Fijado ANTES de mirar resultados; no se ajusta.
  Señal de compra: primer cierre de la semana arriba del máximo de la semana calendario anterior (una por semana y papel). Se compra en la apertura siguiente (argentinas, al cierre
    siguiente). Un papel no se repite mientras está abierto. Comisión 1,2%.
  SEM20: se vende a las 20 ruedas.
  SEMCORRE (dejar correr): se vende en la apertura siguiente al primer cierre debajo del mínimo de la semana anterior, que se renueva cada semana. Tope 250 ruedas.
  AVISOVENTA: primer cierre de la semana debajo del mínimo de la semana anterior. ¿El papel rinde menos que el grupo en las 20 ruedas siguientes? No cuenta comisión.
VARA, en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002):
  compras: la ganancia neta deja plata Y le gana a tener el grupo en las mismas ruedas, con el rango 95% (por semestres) sobre cero, y también en el 30% final.
  aviso de venta: contra el grupo, rango entero debajo de cero y también abajo en el 30% final.
  Son 3 reglas: la que pase tiene que repetirse en el S&P 400 antes de creerle.
Informan (no deciden): 10 y 60 ruedas; con 1,5 veces el volumen de 50 ruedas; solo arriba de la media de 200; S&P 400 y argentinas.
Testigos: "tramposa" (mira el futuro) tiene que pasar; "azar" (días cualquiera) tiene que dar cerca de cero sin comisión.   Límite: solo papeles que hoy existen.
"""
import json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, r2 = 1.2, A.r2
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def semana_previa(P, fe):
    """Máximo y mínimo de la semana calendario anterior, en cada rueda, y el número de semana."""
    d = pd.to_datetime(pd.Series(fe)); w = (d - pd.to_timedelta(d.dt.weekday, unit="D")).to_numpy()
    ini = np.flatnonzero(np.r_[True, w[1:] != w[:-1]]); s = np.cumsum(np.r_[True, w[1:] != w[:-1]]) - 1
    mx, mn = np.maximum.reduceat(P["H"], ini), np.minimum.reduceat(P["L"], ini)
    return atras(mx, 1)[s], atras(mn, 1)[s], s


def primera(X, s):
    """Deja solo la primera vez de cada semana."""
    Y = np.zeros_like(X); visto = np.zeros(X.shape[1], bool)
    for t in range(len(X)):
        if t == 0 or s[t] != s[t - 1]: visto[:] = False
        Y[t] = X[t] & ~visto; visto |= X[t]
    return Y


def indice(P):
    """Grupo en partes iguales: nivel al cierre y a la apertura de cada rueda."""
    O, C = P["O"], P["C"]; ca = atras(C, 1)
    with np.errstate(all="ignore"):
        m = lambda X: np.nan_to_num(np.nanmean(np.clip(X, -.6, .6), axis=1))
        I = np.log1p(m(C / ca - 1)).cumsum(); Ia = np.r_[0, I[:-1]] + np.log1p(m(O / ca - 1))
    return I, Ia


def operar(P, mn, t, j, salida, tope=250):
    """(entrada, precio, rueda de salida, precio, sale a la apertura) o None si la historia no alcanza."""
    X, C = P[PP.OPC["entrada"]], P["C"]; e = t + 1; n = len(C)
    if salida != "corre": return (e, X[e, j], t + salida, C[t + salida, j], False) if t + salida < n else None
    z = min(e + tope, n - 1); m = C[e:z, j] < mn[e:z, j]
    if m.any(): k = e + int(m.argmax()) + 1; return e, X[e, j], k, X[k, j], PP.OPC["entrada"] == "O"
    return e, X[e, j], z, C[z, j], False


def medir(nom, P, fe, desde="0"):
    mx, mn, s = semana_previa(P, fe); C, V = P["C"], P["V"]; T, N = C.shape; R = np.random.default_rng(20270102); I, Ia = indice(P); ab = PP.OPC["entrada"] == "O"
    a, z = max(260, int(np.searchsorted(fe, desde))), T - 3; corte = a + int((z - a) * .7); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    F = PP.futuro(P, 20); ok = np.isfinite(PP.futuro(P, 2)); ok[:a] = False; ok[z:] = False
    with np.errstate(all="ignore"):
        G = F - np.nanmean(F, axis=1)[:, None]; sube, baja = primera(C > mx, s), primera(C < mn, s); vol = V >= 1.5 * atras(rol(V, 50, "mean"), 1); tend = C > rol(C, 200, "mean"); azar = R.random(C.shape) < sube[a:z].mean()
        var = [("SEM20", sube, 20), ("SEMCORRE", sube, "corre"), ("AVISOVENTA", baja, 20)] + [(f"sube a {h} ruedas", sube, h) for h in (10, 60)] + [(f"avisoventa a {h} ruedas", baja, h) for h in (10, 60)]
        var += [(f"{k} {q}", sube & f, h) for q, f in (("con volumen", vol), ("sobre la media de 200", tend)) for k, h in (("SEM20", 20), ("SEMCORRE", "corre"))] + [("tramposa", sube & (G > 0), 20), ("azar", azar, 20)]
    dice(nom, {"papeles": N, "desde": fe[a], "final_desde": fe[corte], "hasta": fe[z]}); res = {}
    for k, S, sal in var:
        ops, lib = [], np.zeros(N, int)
        for t, j in zip(*np.nonzero(S & ok)):
            if t < lib[j]: continue
            r = operar(P, mn, t, j, sal)
            if r is None: continue
            ops.append((t, *r)); lib[j] = r[2]
        f = {"regla": k, "n": len(ops), "pasa": False}; res[k] = f
        if len(ops) < 30: dice(nom, f); continue
        t, e, pe, x, px, sa = (np.array(v) for v in zip(*ops)); b = (px / pe - 1) * 100; n = b - COSTO; g = b - (np.exp(np.where(sa, Ia[x], I[x]) - (Ia[e] if ab else I[e])) - 1) * 100; fi = t >= corte
        rg = A.rango(g, sem[t], R); rn = A.rango(n, sem[t], R); gc = [r2(rg[0] - COSTO), r2(rg[1] - COSTO)]
        f.update({"neto": [r2(n.mean()), rn], "ganan": r2((n > 0).mean() * 100), "ganadora_y_perdedora": [r2(n[n > 0].mean()), r2(n[n <= 0].mean())], "ruedas": r2((x - e).mean()),
                  "sin_comision_contra_grupo": [r2(g.mean()), rg], "neto_contra_grupo": [r2(g.mean() - COSTO), gc], "final_contra_grupo_sin_comision": [int(fi.sum()), r2(g[fi].mean()) if fi.any() else None], "sin_5pct_mejores": r2(np.sort(n)[: -max(1, len(n) // 20)].mean())})
        gf = g[fi].mean() if fi.any() else 0
        f["pasa"] = bool(rg[1] < 0 and gf < 0) if k.lower().startswith("aviso") else bool(rn[0] > 0 and gc[0] > 0 and gf > COSTO)
        dice(nom, f)
    return res


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    from probar_retroceso_sano import lista
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400))
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2002"]) > 320}, spy)[0]
    c = medir("EXAMEN_CEDEARS", pan(ced), spy, "2016-12-27"); s = medir("EXAMEN_SP", pan(set(g5) - set(ced) - {"BRK.B", "GOOG"}), spy); m = medir("SP400", pan(set(g4) - set(g5) - set(ced)), spy)
    print("@@ VARA [CEDEARs, S&P 500, S&P 400]", {k: [x[k]["pasa"] for x in (c, s, m)] for k in c}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index)
    P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
