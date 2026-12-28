"""27/12/2026 (Clau): ¿qué plan le conviene al Comité? El de hoy (stop por movimiento diario y objetivo a 3 veces el riesgo) no le gana al grupo.
SOLO PRUEBA, fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base. NO mezclar. Definido ANTES de mirar; no se ajusta.
Señal: la de Wall Street (arriba de la media de 200 y entre el 30% más fuerte en 12 meses sin el último). Compra en la apertura siguiente, un papel no se repite antes
  de 60 ruedas. Comisión 1,2%. Si un día toca alarma y objetivo, alarma; si abre más allá, a la apertura.
  P1 posicion: alarma -25%, objetivo +20%, 63 ruedas (el de la línea de posiciones).   P2 correr: alarma 20% debajo del máximo, sin objetivo, hasta 126 ruedas.
  P3 plazo: sin alarma ni objetivo, 63 ruedas.   P4 correr_largo: alarma 25% debajo del máximo, hasta 252 ruedas.
  P1F y P2F: igual, solo si la revisión en frío medida a su plazo NO dice "cara" (como la usa la línea de posiciones).
Contra el grupo: promedio de todos los papeles en las mismas ruedas, sin comisión. Son 6 planes: rango 99,2% sorteando semestres.
Vara: neto positivo y rango contra el grupo sobre cero en los DOS exámenes (CEDEARs desde 12/2016; S&P 500 fuera de CEDEARs desde 2002). Testigo: "azar" (mismos días, papeles sorteados).
ARGENTINAS (dólares CCL, US$ 100.000 por día): los mismos planes con la misma señal (informan) y, con el plan de HOY a 20 ruedas, separar "cayendo" de "perforó su mínimo anual".
Límite: solo papeles que hoy existen."""
import csv, io, json, os, sys, time
from datetime import date
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_choques as Q
import probar_permutacion as PP
import probar_weinstein_pocket  # noqa: F401  (rango)
from probar_permutacion import atras, rol
from mesa.agentes import estructura, ficha_frio

COM, G, r2 = 1.2, Q.G, Q.r2
PLANES = {"P1 posicion": (.25, .20, 63, False), "P2 correr": (.20, None, 126, True), "P3 plazo": (None, None, 63, False), "P4 correr_largo": (.25, None, 252, True)}
rango = probar_weinstein_pocket.rango


def salir(P, i, j, al, ob, n, sube):
    O, H, L, C = (P[k][:, j] for k in "OHLC"); X = P[PP.OPC["entrada"]][:, j]; e = X[i + 1]; ini = i + 1 if PP.OPC["entrada"] == "O" else i + 2; mx = e; fin = i + n
    if fin >= len(C) or not np.isfinite(e): return None
    for q in range(ini, fin + 1):
        if al is not None:
            s = mx * (1 - al)  # con el máximo hasta la rueda anterior
            if L[q] <= s: return min(s, O[q]) / e, q
        if ob is not None and H[q] >= e * (1 + ob): return max(e * (1 + ob), O[q]) / e, q
        if sube: mx = max(mx, H[q])
    return C[fin] / e, fin


def cara(k):
    i, j, grupo = k; P, fe = G["P"], G["fe"]; a = max(0, i - 420); O, H, L, C, V = (P[x][:, j] for x in "OHLCV")
    v = [{"fecha": fe[t], "apertura": O[t], "maximo": H[t], "minimo": L[t], "cierre": C[t], "volumen": V[t]} for t in range(a, i + 1) if np.isfinite(C[t])]
    if len(v) < 300: return True
    px = float(C[i]); f = ficha_frio.ficha(v[:-1], px, {"ticker": "X", "entrada": px, "stop": px * .75, "objetivo": px * 1.2, "ruedas": 63}, {}, [], grupo, None, [], 0.0)
    return not f or f["veredicto"] == "cara"


def examen(nom, P, fe, desde, grupo, V):
    sem = Q.prepara(P, fe); C, I = P["C"], G["I"]; a = np.searchsorted(fe, desde); R = np.random.default_rng(20261227); base = 1 if PP.OPC["entrada"] == "O" else 0
    with np.errstate(all="ignore"):
        mom = atras(C, 21) / atras(C, 252) - 1; S = (C > rol(C, 200, "mean")) & (mom >= np.nanpercentile(mom, 70, axis=1)[:, None]) & np.isfinite(PP.futuro(P, 5))
    S[:max(a, 300)] = False; hay = np.isfinite(mom) & np.isfinite(PP.futuro(P, 5)); d, j = PP.unicas(S, np.zeros_like(C), 60)
    with Pool(4) as p: ca = np.array(p.map(cara, [(x, y, grupo) for x, y in zip(d, j)], chunksize=50))
    print("@@", nom, json.dumps({"señales": len(d), "papeles": len(set(j)), "revision_a_su_plazo_deja_pasar_pct": r2((~ca).mean() * 100)}), flush=True); az = np.array([R.choice(np.flatnonzero(hay[x])) for x in d])
    for k, pl in PLANES.items():
        for suf, jj, m in (("", j, np.ones(len(d), bool)), ("F", j, ~ca), (" azar", az, np.ones(len(d), bool))):
            if suf == "F" and k[:2] not in ("P1", "P2"): continue
            z = [(x, salir(P, x, y, *pl)) for x, y in zip(d[m], jj[m])]; z = [(x, *r) for x, r in z if r and np.isfinite(r[0])]
            if len(z) < 40: print("@@", nom, k + suf, "pocas", len(z)); continue
            x, r, q = (np.array(w) for w in zip(*z)); x, q = x.astype(int), q.astype(int); n = (r - 1) * 100 - COM; g = (np.exp(I[q] - I[x + 1 - base]) - 1) * 100; w = n - g; t = rango(n - g, sem[x], R)
            o = {"n": len(n), "neto": r2(n.mean()), "mediana": r2(np.median(n)), "ganan": r2((n > 0).mean() * 100), "ruedas": r2((q - x).mean()), "contra_grupo": r2(w.mean()), "rango99_2": t, "neto_por_mes": r2(n.mean() / (q - x).mean() * 21), "peor5": r2(A.peor(n)),
                 "mitades": [r2(w[h].mean()) for h in (x < np.median(x), x >= np.median(x))], "pasa": bool(n.mean() > 0 and t[0] > 0)}
            print("@@", nom, k + suf, json.dumps(o), flush=True); V.setdefault(k + suf, []).append(o["pasa"])


def uno_arg(k):
    r = Q.uno(k)
    if not r: return None
    i, j = k[:2]; C = G["P"]["C"][max(0, i - 420):i + 1, j]; v = [{"cierre": float(x)} for x in C if np.isfinite(x)]; e = estructura.leer(v[:-1], v[-1]["cierre"], "acciones") or {}
    return {**r, "est": e.get("estado"), "min": e.get("minimo_anual")}


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0); lim = lambda s, f: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= f]) > 320}; V = {}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]; cal = [f for f in spy if f >= "2015"]
    P, _ = PP.panel(lim(A.bajar(ced, "max"), "2015"), cal); examen("EXAMEN_CEDEARS", P, cal, "2016-12-27", "cedears", V)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); P, _ = PP.panel(lim(A.bajar(otras, "max"), "2002"), spy); examen("EXAMEN_SP", P, spy, "2002", "cedears", V)
    print("@@ VARA", json.dumps(V), flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5)
    examen("ARGENTINAS", P, fe, "2016", "acciones", {}); sem = Q.prepara(P, fe)
    with np.errstate(all="ignore"): liq = rol(P["C"] * P["V"], 20, "mean") >= 1e5
    with Pool(4) as p: rs = [r for r in p.map(uno_arg, [(i, j, 20, "acciones") for i in range(300, len(fe) - 7, 5) for j in np.flatnonzero(liq[i])], chunksize=50) if r]
    for k, f in (("cayendo, sin perforar", lambda r: r["est"] == "cayendo" and r["min"] != "perforado"), ("cayendo y perforado", lambda r: r["est"] == "cayendo" and r["min"] == "perforado"), ("perforado (todas)", lambda r: r["min"] == "perforado"),
                 ("cayendo (todas)", lambda r: r["est"] == "cayendo"), ("ni cayendo ni perforado", lambda r: r["est"] != "cayendo" and r["min"] != "perforado")): print("@@ CAEN", k, json.dumps(Q.st([r for r in rs if f(r)], sem)), flush=True)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
