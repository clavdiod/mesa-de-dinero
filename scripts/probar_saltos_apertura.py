"""28/12/2026 (idea de una guía de un tweet, aprobada por Clau): si un papel abre con un salto por debajo de la alarma, ¿cuánto peor se vende?
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista pública del S&P 500): sin IOL, sin IA, sin la base ni la cartera. NO mezclar en main.

Definido ANTES de mirar:
  Salto = apertura contra el cierre anterior. E = peor apertura de las últimas 500 ruedas del papel, solo con el pasado. DOBLE = 2 x E (la guía).
  Alarma: 8% o 15% debajo del precio, revisada cada 21 ruedas y seguida 120. Si abre debajo de la alarma, se vende a la apertura.
  Pérdida extra = apertura contra alarma.
Vara para mostrarlo en la mesa (en cada grupo):
  (a) cubre: en 95% o más de las alarmas saltadas en la apertura, la pérdida extra fue menor que E.
  (b) distingue papeles: correlación de rangos entre E y la peor apertura de las 120 ruedas siguientes de 0,3 o más (mediana de las fechas).
  (c) cartera: carteras al azar de 10 papeles. Sumar la E de cada uno supone que todos saltan el mismo día; J = peor apertura CONJUNTA de las
      últimas 500 ruedas. Sirve la que el futuro (250 ruedas) supera en 0,4% o menos de las ruedas (lo esperable es 0,2%) sin ser más del doble de lo
      peor que pasó de verdad (mediana).
Límites: papeles que hoy existen; argentinas en pesos y el resto en dólares (al CEDEAR le falta el salto del CCL); no descuenta dividendos; Clau vende
a mano, así que en la vida real puede salir más tarde que la apertura.
"""
import csv, io, json, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

ATRAS, SIGUE, PASO = 500, 120, 21
# Control de datos, agregado DESPUÉS de ver la primera corrida (la vara no cambia): Yahoo trae aperturas falsas (19/04/2012 en 5 argentinas, NXE 2016).
# "limpio" = desde 2013 y sin las aperturas de -20% o peor que el mismo día rebotan 15% o más, ni las de -40% o peor sin seguir cayendo en argentinas.
LIMPIO = ARG = False
r2 = lambda v: round(float(v), 2)


def universo(grupo):
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.posiciones import APALANCADOS
    from mesa.agentes.fundamentos import NO_EMPRESA
    from mesa.datos.gratis import _S
    xs = {str(x["symbol"]).upper() for x in _S.get(f"https://data912.com/live/{'arg_stocks' if grupo == 'arg' else 'arg_cedears'}", timeout=30).json()}
    xs = {t for t in xs if not (t[-1] in "DCB" and t[:-1] in xs)}
    return sorted(xs - {"TECOD", "TGN4D", "TGSUD"} if grupo == "arg" else {t for t in xs if t.isalpha()} - COBERTURAS - APALANCADOS - NO_EMPRESA)


def bajar(tks, suf=""):
    from mesa.datos import gratis
    with ThreadPoolExecutor(6) as ex:
        s = dict(zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-") + suf, "max"), tks)))
    s = {t: [x for x in v if x["fecha"] >= "2005"] for t, v in s.items()}
    return {t: v for t, v in s.items() if len(v) > ATRAS + 250}


def panel(ser):
    cu = pd.Series([x["fecha"] for f in ser.values() for x in f]).value_counts()
    act = pd.Series({f: sum(v[0]["fecha"] <= f <= v[-1]["fecha"] for v in ser.values()) for f in cu.index})
    fe = sorted(cu[cu >= act * .5].index); tks = sorted(ser)
    D = {k: pd.DataFrame({t: pd.Series({x["fecha"]: x.get(k) or np.nan for x in ser[t]}, dtype=float) for t in tks}).reindex(fe).to_numpy() for k in "ohlcv"}
    return fe, tks, limpiar(D)


def limpiar(D):
    O, H, L, C, V = (D[k].copy() for k in "ohlcv")
    mudo = ~(V > 0); C[mudo] = np.nan
    ant = pd.DataFrame(C).ffill(limit=5).shift().to_numpy()
    with np.errstate(all="ignore"):
        roto = np.abs(np.log(C / ant)) > 1.1
        # apertura = cierre: la fuente rellena así cuando no hay apertura. Fuera del rango del día: dato malo
        O[mudo | (O == C) | (O > H * 1.001) | (O < L * .999)] = np.nan
        for j in range(C.shape[1]):  # división mal cargada: se descarta todo lo anterior
            m = np.flatnonzero(roto[:, j])
            if len(m): O[: m[-1] + 1, j] = C[: m[-1] + 1, j] = L[: m[-1] + 1, j] = np.nan
        G = O / ant - 1
        if LIMPIO:
            dia = C / O - 1; mal = ((G <= -.20) & (dia >= .15)) | (ARG & (G <= -.40) & (dia > -.05)); O[mal] = np.nan; G[mal] = np.nan
    return {"O": O, "L": L, "C": C, "G": G}


def E_de(G, t):
    """Peor apertura de las 500 ruedas hasta t inclusive; pide 400 aperturas buenas."""
    w = G[t - ATRAS + 1:t + 1]; n = np.isfinite(w).sum(0)
    return np.where(n >= 400, np.minimum(np.nanmin(np.where(np.isfinite(w), w, 0), 0), 0), np.nan)


def alarmas(P, dist):
    O, L, C, G = (P[k] for k in "OLCG"); out = []
    for t in range(ATRAS, len(C) - SIGUE - 1, PASO):
        e = E_de(G, t)
        for j in np.flatnonzero(np.isfinite(e) & np.isfinite(C[t])):
            al = C[t, j] * (1 - dist); lo = L[t + 1:t + 1 + SIGUE, j]; h = np.flatnonzero(lo <= al)
            if len(h):
                o = O[t + 1 + h[0], j]
                out.append((t, j, t + 1 + h[0], e[j], np.nan if not np.isfinite(o) else min(o / al - 1, 0)))
            else: out.append((t, j, -1, e[j], np.nan))
    return np.array(out)


def medir(nom, ser):
    global LIMPIO, ARG
    ARG = nom == "argentinas"; LIMPIO = False; _medir(nom, ser)
    LIMPIO = True; _medir(nom + "_limpio", {t: w for t, v in ser.items() if len(w := [x for x in v if x["fecha"] >= "2013"]) > ATRAS + 250})


def _medir(nom, ser):
    fe, tks, P = panel(ser); G, C = P["G"], P["C"]; print("@@", nom, "papeles", len(tks), "ruedas", len(fe), fe[0], fe[-1], "aperturas buenas %", r2(np.isfinite(G).sum() / np.isfinite(C).sum() * 100), flush=True)
    ij = np.argsort(np.where(np.isfinite(G), G, 9), axis=None)[:25]
    print("@@", nom, "peores aperturas", [(tks[k % len(tks)], fe[k // len(tks)], r2(G.flat[k] * 100), r2((C.flat[k] / P["O"].flat[k] - 1) * 100)) for k in ij])
    v = {}
    for dist in (.08, .15):
        A = alarmas(P, dist); s = A[(A[:, 2] >= 0) & np.isfinite(A[:, 4])]; g = s[s[:, 4] < 0]; x = -g[:, 4] * 100; e = -g[:, 3] * 100
        cub = np.mean(x <= e) * 100
        _, u = np.unique(g[:, 1] * 1e5 + g[:, 2], return_index=True)
        print("@@", nom, json.dumps({"alarma": dist, "casos": len(A), "saltan": len(s), "saltan_en_la_apertura_%": r2(len(g) / len(s) * 100), "saltos_distintos": len(u), "extra_mediana": r2(np.median(x)), "extra_media": r2(x.mean()),
              "extra_p95": r2(np.percentile(x, 95)), "extra_peor": r2(x.max()), "E_mediana": r2(np.median(e)), "E_cubre_%": r2(cub), "E_cubre_distintos_%": r2(np.mean(x[u] <= e[u]) * 100),
              "doble_cubre_%": r2(np.mean(x <= 2 * e) * 100), "extra_media_en_todas": r2(-s[:, 4].mean() * 100)}), flush=True)
        v[f"a_{dist}"] = bool(cub >= 95)
    rs, te = [], []
    for t in range(ATRAS, len(C) - SIGUE - 1, PASO):
        e = E_de(G, t); w = G[t + 1:t + 1 + SIGUE]; f = np.where(np.isfinite(w).sum(0) >= 90, np.nanmin(np.where(np.isfinite(w), w, 0), 0), np.nan)
        k = np.isfinite(e) & np.isfinite(f)
        if k.sum() >= 15:
            rs.append(pd.Series(e[k]).rank().corr(pd.Series(f[k]).rank())); q = np.argsort(e[k]); n = len(q) // 3; te.append((f[k][q[:n]].mean() * 100, f[k][q[-n:]].mean() * 100))
    te = np.mean(te, 0); print("@@", nom, "distingue: correlación mediana", r2(np.median(rs)), "fechas", len(rs), "| peor apertura siguiente, tercio con E peor", r2(te[0]), "tercio con E mejor", r2(te[1]), flush=True)
    v["b"] = bool(np.median(rs) >= .3)
    R = np.random.default_rng(20261228); S, J, W, xs, xj, n = [], [], [], 0, 0, 0
    for _ in range(3000):
        t = int(R.integers(ATRAS, len(C) - 251)); e = E_de(G, t); k = np.flatnonzero(np.isfinite(e) & np.isfinite(C[t]))
        if len(k) < 15: continue
        k = R.choice(k, 10, replace=False); z = np.nan_to_num(G[:, k]).mean(1); fu = z[t + 1:t + 251]; a, b = e[k].mean(), z[t - ATRAS + 1:t + 1].min()
        S.append(a); J.append(b); W.append(fu.min()); xs += (fu < a).sum(); xj += (fu < b).sum(); n += 250
    S, J, W = (-np.array(q) * 100 for q in (S, J, W)); f = {}
    for q, z, x in (("suma", S, xs), ("conjunta", J, xj)):
        f[q] = {"mediana": r2(np.median(z)), "la_superan_%_ruedas": round(x / n * 100, 3), "veces_lo_real": r2(np.median(z / np.maximum(W, .1))), "carteras_que_la_superan_%": r2(np.mean(W > z) * 100), "cuando_la_superan_real_mediana": r2(np.median(W[W > z])) if (W > z).any() else None}
        v["c_" + q] = bool(x / n <= .004 and np.median(z / np.maximum(W, .1)) <= 2)
    print("@@", nom, "cartera", len(S), json.dumps(f), "real mediana", r2(np.median(W)), "real peor", r2(W.max())); print("@@ VARA", nom, v, flush=True)


def main():
    from mesa.datos import gratis
    arg, ced = universo("arg"), universo("ced")
    medir("argentinas", bajar(arg, ".BA")); medir("cedears", bajar(ced))
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    medir("sp500_sin_cedear", bajar(sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})))


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
