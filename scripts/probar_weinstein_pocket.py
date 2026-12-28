"""27/12/2026 (pedido de Clau, por un tweet con 7 indicadores): las etapas de Weinstein y el pocket pivot, con la historia.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados. M = media de 150 ruedas (30 semanas); pendiente = M contra M de 20 ruedas atrás.
  Etapa 2 (suba): cierre arriba de M y pendiente de +1% o más. Etapa 4 (baja): cierre debajo de M y pendiente de -1% o menos.
  Lo demás es transición: etapa 3 (techo) si la última tendencia fue suba, etapa 1 (base) si fue baja.
  Pocket pivot: día de suba con más volumen que el mayor volumen de los días de baja de las 10 ruedas anteriores.
Seis pruebas, con su plazo principal y contra quién se compara (papeles del MISMO día):
  E4_filtro (40 ruedas): estar en etapa 4, contra los que no. Sirve como freno si rinde MENOS.
  SALIDA_3 (40): pasar de 2 a 3 después de 20 ruedas o más en 2, contra los que siguen en 2. Sirve para vender si rinde MENOS.
  SALIDA_4 (40): pasar de 2 o 3 a 4 cuando la suba duró 20 o más, contra los que siguen en 2. Ídem.
  ENTRADA_2 (40): pasar de 1 a 2 con volumen de 1,5 veces o más el de 20 ruedas, contra todos los demás. Sirve si rinde MÁS y paga 1,2%.
  POCKET (20): pocket pivot, contra papeles que también subieron ese día sin serlo. Sirve si rinde MÁS y paga 1,2%.
  POCKET_E2 (20): lo mismo, solo dentro de etapa 2 y hasta 5% arriba de la media de 50, contra los de esa zona que subieron sin serlo. Ídem.
  Solo informa: los demás plazos (20, 40, 60) y los rebotes y pánicos de la mesa (63) en etapa 4 contra los de otras etapas.
Compra o venta al día siguiente: EE.UU. en la apertura; ARG al cierre (dólares CCL, US$ 100.000 por día o más). Un caso por papel por plazo.
Vara: rango 99,2% (son 6 pruebas), sorteando semestres enteros, del lado correcto de cero en los DOS exámenes (CEDEARs desde 12/2016;
  S&P 500 fuera de CEDEARs desde 2002). Las de compra, además, promedio neto positivo. Testigos: azar no pasa; tramposa (mira el futuro) sí.
Límites: solo papeles que hoy existen (favorece a comprar caídas: los que quebraron no están); CEDEARs medidos en dólares en Nueva York.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

COSTO, r2, INI = 1.2, A.r2, 180


def etapas(P):
    C = P["C"]; T, N = C.shape; m = rol(C, 150, "mean")
    with np.errstate(all="ignore"):
        p = m / atras(m, 20) - 1; t = np.where((C > m) & (p >= .01), 2, np.where((C < m) & (p <= -.01), 4, 0))
    E = np.zeros((T, N), int); largo2 = np.zeros((T, N), int); ult, l2 = np.zeros(N, int), np.zeros(N, int)
    for i in range(T):  # solo usa lo sabido hasta el cierre del día i
        nueva = (t[i] == 2) & (ult != 2); l2 = np.where(nueva, 0, l2) + (t[i] == 2); ult = np.where(t[i] > 0, t[i], ult)
        E[i] = np.where(t[i] > 0, t[i], np.where(ult == 2, 3, np.where(ult == 4, 1, 0))); largo2[i] = l2
    return E, largo2


def pocket(P):
    C, V = P["C"], P["V"]; pc = atras(C, 1)
    with np.errstate(all="ignore"):
        baja = np.where(C < pc, V, 0.); mx = atras(rol(baja, 10, "max"), 1); real = atras(rol((V > 0).astype(float), 10, "sum"), 1) >= 9
        sube = (C > pc) & (V > 0) & real
        return sube & (mx > 0) & (V > mx), sube


def pruebas(P, R):
    C, V = P["C"], P["V"]; E, l2 = etapas(P); pp, sube = pocket(P); a = np.vstack([np.zeros((1, C.shape[1]), int), E[:-1]])
    with np.errstate(all="ignore"): vol = V >= 1.5 * atras(rol(V, 20, "mean"), 1); m50 = rol(C, 50, "mean"); zona = (E == 2) & (C >= m50) & (C <= 1.05 * m50)
    F40 = PP.futuro(P, 40); hay = E > 0
    return E, {"E4_filtro": (E == 4, hay & (E != 4), "baja", 40), "SALIDA_3": ((a == 2) & (E == 3) & (l2 >= 20), E == 2, "baja", 40),
               "SALIDA_4": (((a == 2) | (a == 3)) & (E == 4) & (l2 >= 20), E == 2, "baja", 40), "ENTRADA_2": ((a == 1) & (E == 2) & vol, hay, "compra", 40),
               "POCKET": (pp, sube & ~pp, "compra", 20), "POCKET_E2": (pp & zona, sube & ~pp & zona, "compra", 20),
               "testigo_azar": (hay & (R.random(C.shape) < .01), hay, "compra", 40), "testigo_tramposa": (hay & (F40 > 3) & (R.random(C.shape) < .01), hay, "compra", 40)}


def rango(x, g, R, a=99.2):
    u, inv = np.unique(g, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def una(S, ref, tipo, F, h, a, z, sem, R):
    S = S.copy(); S[:max(a, INI)] = False; S[z:] = False; d, j = unicas(S, F, h); M = ref & ~S & np.isfinite(F); cu = M.sum(1)
    with np.errstate(all="ignore"): pr = np.where(M, F, 0).sum(1) / cu
    k = cu[d] >= 5; d, j = d[k], j[k]
    if len(d) < 40: return {"n": len(d), "sin": "pocos"}
    f = F[d, j]; x = f - pr[d]; q = rango(x, sem[d], R); m = (max(a, INI) + min(z, len(F))) // 2; u = np.unique(sem[d])
    return {"n": len(d), "papeles": len(set(j)), "semestres": len(u), "bruto": r2(f.mean()), "neto": r2(f.mean() - COSTO), "mediana": r2(np.median(f)), "suben_pct": r2((f > 0).mean() * 100),
            "peor5": r2(np.sort(f)[:max(1, len(f) // 20)].mean()), "comparables": r2(pr[d].mean()), "diferencia": r2(x.mean()), "mediana_dif": r2(np.median(x)), "rango99_2": q,
            "mitades": [r2(x[w].mean()) if w.any() else None for w in (d < m, d >= m)], "semestres_a_favor_pct": r2(np.mean([(x[sem[d] == s].mean() > 0) == (tipo == "compra") for s in u]) * 100),
            "pasa": bool(q[0] > 0 and f.mean() > COSTO) if tipo == "compra" else bool(q[1] < 0)}


def medir(nom, P, fe, desde="0", hasta="9"):
    R = np.random.default_rng(20261227); E, pr = pruebas(P, R); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta); out = {}
    v = E[max(a, INI):z]; dice = lambda **o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)
    dice(papeles=E.shape[1], desde=fe[a], hasta=fe[min(z, len(fe)) - 1], reparto_etapas_pct={e: r2((v == e).sum() / (v > 0).sum() * 100) for e in (1, 2, 3, 4)}); FF = {h: PP.futuro(P, h) for h in (20, 40, 60, 63)}
    for k, (S, ref, t, h0) in pr.items():
        for h in ((h0,) if k.startswith("testigo") else (h0, *(x for x in (20, 40, 60) if x != h0))):
            o = una(S, ref, t, FF[h], h, a, z, sem, R); dice(prueba=k, plazo=h, principal=h == h0, **o)
            if h == h0: out[k] = o.get("pasa")
    for k, f in (("rebote", PP.s_rebote), ("panico", PP.s_panico)):
        with np.errstate(all="ignore"): s = f(P)
        for q, w in (("en etapa 4", E == 4), ("en otras etapas", (E > 0) & (E != 4))): dice(informa=f"{k} {q}", **una(s & w, E > 0, "compra", FF[63], 63, a, z, sem, R))
    return out


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_2002_2016", P, spy, hasta="2016-12-27"); x = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy); print("@@ VARA", json.dumps({k: [x[k], y[k]] for k in x}, ensure_ascii=False), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
