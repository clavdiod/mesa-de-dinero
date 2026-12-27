"""27/12/2026 (pedido de Clau, por una guía de un tweet): las 12 figuras de velas japonesas, en velas diarias.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados. r = máximo - mínimo; cuerpo = |cierre - apertura|. Solo velas con r de 0,75 ATR (20) o más y volumen real.
  Venía bajando: antes de la figura cerró debajo de su media de 20 y de su cierre de 5 ruedas atrás. Venía subiendo: al revés.
  martillo / hombre colgado: mecha de abajo de 2 cuerpos o más, la de arriba 10% de r o menos, cuerpo 35% de r o menos (tras baja / tras suba).
  martillo invertido / estrella fugaz: lo mismo con las mechas al revés.  doji: cuerpo 5% de r o menos.  trompo: cuerpo 5 a 30% y cada mecha 25% o más.
  envolvente: vela contraria cuyo cuerpo tapa el de la anterior.  harami: cuerpo de la mitad o menos, contrario y adentro de un cuerpo de 0,6 ATR o más.
  estrella de la mañana / de la tarde: cuerpo de 0,6 ATR o más, vela chica (30% o menos) más allá de ese cierre, y vela contraria que cierra pasando la mitad del primer cuerpo.
  Doji y trompo son neutros: se miran tras baja (¿rebota?) y tras suba (¿cae?).
Compra al día siguiente: EE.UU. en la apertura; ARG al cierre (dólares CCL, US$ 100.000 por día o más). Plazo principal 10 ruedas; se muestran 5 y 20.
Medidas: neto de 1,2%; y contra las PARECIDAS: todos los papeles que ese mismo día venían igual (bajando o subiendo) sin la figura.
Vara: de compra, sirve si en los DOS exámenes (CEDEARs desde 12/2016; S&P 500 fuera de CEDEARs desde 2002) gana neto y le gana a las parecidas con el
  rango 99,6% sobre cero (son 14 pruebas). De baja, sirve si rinde menos que las parecidas con ese rango bajo cero.
Confirmada (solo informa): además, el cierre siguiente va en la dirección de la figura; se entra un día después. Testigo: tramposa (mira el futuro).
Límites: solo papeles que hoy existen; la apertura de Yahoo en Buenos Aires no es confiable, y las velas dependen de ella.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

COSTO, r2 = 1.2, A.r2


def figuras(P):
    O, H, L, C, V = (P[k] for k in "OHLCV"); pc = atras(C, 1); x = lambda M, n: atras(M, n)
    with np.errstate(all="ignore"):
        atr = atras(rol(np.fmax(H, pc) - np.fmin(L, pc), 20, "mean"), 1); m20 = rol(C, 20, "mean"); r = H - L; cu = abs(C - O); ar, ab = H - np.fmax(O, C), np.fmin(O, C) - L
        baja, sube = (C < m20) & (C < x(C, 5)), (C > m20) & (C > x(C, 5)); B = lambda n: np.nan_to_num(x(baja.astype(float), n)) > 0; S = lambda n: np.nan_to_num(x(sube.astype(float), n)) > 0
        g = (r >= .75 * atr) & (r > 0); real = (V > 0) & (x(V, 1) > 0) & (x(V, 2) > 0); ver, roj = C > O, C < O
        mar = g & (ab >= 2 * cu) & (ar <= .1 * r) & (cu <= .35 * r); inv = g & (ar >= 2 * cu) & (ab <= .1 * r) & (cu <= .35 * r)
        doj = g & (cu <= .05 * r); tro = g & (cu > .05 * r) & (cu <= .3 * r) & (ar >= .25 * r) & (ab >= .25 * r)
        O1, C1, c1, O2, C2, c2 = x(O, 1), x(C, 1), x(cu, 1), x(O, 2), x(C, 2), x(cu, 2)
        ea = g & ver & (C1 < O1) & (O <= C1) & (C >= O1) & (cu > c1); eb = g & roj & (C1 > O1) & (O >= C1) & (C <= O1) & (cu > c1)
        ha = ver & (C1 < O1) & (c1 >= .6 * atr) & (cu <= .5 * c1) & (O >= C1) & (C <= O1); hb = roj & (C1 > O1) & (c1 >= .6 * atr) & (cu <= .5 * c1) & (O <= C1) & (C >= O1)
        em = (C2 < O2) & (c2 >= .6 * atr) & (c1 <= .3 * c2) & (np.fmax(O1, C1) <= C2 + .1 * c2) & ver & (C >= (O2 + C2) / 2); et = (C2 > O2) & (c2 >= .6 * atr) & (c1 <= .3 * c2) & (np.fmin(O1, C1) >= C2 - .1 * c2) & roj & (C <= (O2 + C2) / 2)
    f = {"martillo": (mar & B(1), "compra", 1), "martillo invertido": (inv & B(1), "compra", 1), "doji tras baja": (doj & B(1), "compra", 1), "trompo tras baja": (tro & B(1), "compra", 1),
         "envolvente alcista": (ea & B(1), "compra", 1), "harami alcista": (ha & B(1), "compra", 1), "estrella de la mañana": (em & B(2), "compra", 2),
         "hombre colgado": (mar & S(1), "baja", 1), "estrella fugaz": (inv & S(1), "baja", 1), "doji tras suba": (doj & S(1), "baja", 1), "trompo tras suba": (tro & S(1), "baja", 1),
         "envolvente bajista": (eb & S(1), "baja", 1), "harami bajista": (hb & S(1), "baja", 1), "estrella de la tarde": (et & S(2), "baja", 2)}
    return {k: (s & real, t, n) for k, (s, t, n) in f.items()}, B, S


def rango(x, g, R, a):
    u, inv = np.unique(g, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


def una(S, tipo, prev, F, h, a, z, tri, R, tram):
    S = S.copy(); S[:max(a, 60)] = False; S[z:] = False; d, j = unicas(S, F, h)
    with np.errstate(all="ignore"): ref = np.nanmean(np.where(prev & ~S, F, np.nan), axis=1); cu = (prev & ~S & np.isfinite(F)).sum(1)
    k = np.isfinite(ref[d]) & (cu[d] >= 5); d, j = d[k], j[k]
    if len(d) < 60: return {"n": len(d), "sin": "pocos"}
    f = F[d, j]; x = f - ref[d]; q = rango(x, tri[d], R, 99.6); m = (a + z) // 2
    return {"n": len(d), "neto": r2(f.mean() - COSTO), "mediana_neta": r2(np.median(f) - COSTO), "suben_pct": r2((f > 0).mean() * 100), "contra_parecidas": r2(x.mean()), "mediana_contra": r2(np.median(x)), "rango99_6": q,
            "mitades": [r2(x[d < m].mean()) if (d < m).any() else None, r2(x[d >= m].mean()) if (d >= m).any() else None], "pasa": bool(q[0] > 0 and f.mean() > COSTO) if tipo == "compra" else bool(q[1] < 0)}


def medir(nom, P, fe, desde="0", hasta="9"):
    R = np.random.default_rng(20261227); fig, B, S = figuras(P); C = P["C"]; tri = np.array([int(f[:4]) * 4 + (int(f[5:7]) - 1) // 3 for f in fe]); a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta); out = {}
    print("@@", nom, json.dumps({"papeles": C.shape[1], "desde": fe[a], "hasta": fe[min(z, len(fe) - 1)]}), flush=True); FF = {h: PP.futuro(P, h) for h in (10, 5, 20)}
    with np.errstate(all="ignore"): sig = np.vstack([C[1:] / C[:-1] - 1, np.full((1, C.shape[1]), np.nan)])
    fig["tramposa"] = (B(1) & (FF[10] > 2) & (R.random(C.shape) < .02), "compra", 1)
    for k, (s, t, n) in fig.items():
        prev = B(n) if t == "compra" else S(n)
        for h in (10, 5, 20):
            o = una(s, t, prev, FF[h], h, a, z, tri, R, k); print("@@", nom, json.dumps({"figura": k, "tipo": t, "plazo": h, **o}, ensure_ascii=False), flush=True)
            if h == 10: out[k] = o.get("pasa")
            if k == "tramposa": break
        if k != "tramposa":
            with np.errstate(all="ignore"): cf = s & ((sig > 0) if t == "compra" else (sig < 0))
            c1 = np.vstack([np.zeros((1, C.shape[1]), bool), cf[:-1]]); p1 = np.vstack([np.zeros((1, C.shape[1]), bool), (prev & ((sig > 0) if t == "compra" else (sig < 0)))[:-1]])
            print("@@", nom, json.dumps({"figura": k + " CONFIRMADA", "tipo": t, "plazo": 10, **una(c1, t, p1, FF[10], 10, a, z, tri, R, k)}, ensure_ascii=False), flush=True)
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
