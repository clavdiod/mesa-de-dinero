"""27/12/2026 (pedido de Clau, por una lámina «983% en 1 año»): el sistema de Oliver Kell completo, solo compra.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

La lámina no da números: los que faltan se fijaron ANTES de mirar resultados y no se ajustan.
  Tendencia: media exponencial (EMA) de 10 arriba de la de 20, y la de 20 más alta que 5 ruedas antes.
  BASE Y QUIEBRE: las 10 ruedas previas caben en 5 ATR y no bajan más de 3% de la EMA20; hoy cierra arriba del máximo de la base, con 1,5 veces el volumen
    normal (20 ruedas) o más, y arriba de las dos medias.
  WEDGE POP: cerró debajo de las dos medias 10 o más de las 15 ruedas previas; hoy cierra arriba de las dos y del máximo de 5 ruedas, con 1,5 veces el volumen.
  Alarma: el mínimo de la base (10 ruedas; 5 en el pop). Se ejecuta en el nivel, o en la apertura si abre más abajo.
  Salidas: agotamiento (cierre a 3 ATR o más de la EMA10), cierre debajo de las dos medias, o 120 ruedas. Se decide al cierre y se opera al día siguiente.
  Compra: EE.UU. en la apertura siguiente; argentinas (dólares CCL, US$ 100.000 por día o más) al cierre siguiente. Comisión 1,2% ida y vuelta.
  Un papel no se repite mientras está abierto.
Medidas por operación: neto; contra el grupo (el promedio de todos los papeles en las mismas ruedas, sin comisión); y contra 3 papeles sorteados el
  mismo día que también estaban en tendencia, sin la señal, con la misma distancia de alarma y las mismas salidas.
Cartera: arriesga 1,5% del capital por operación, tope 25% por papel, sin deuda; si no alcanza, entran las de más volumen. Se compara con tener todo el grupo.
Vara: sirve si en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002) el neto es > 0 y le gana al grupo con el rango 95%
  (por trimestres) sobre cero. Variantes y otros períodos: solo informan. Testigo: "tramposa" (elige mirando el futuro) tiene que pasar.
Límites: solo papeles que hoy existen (favorece a mantener); las figuras las decide Kell a ojo, y mirando noticias y el mercado: esto es la regla escrita.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol

COSTO, TOPE, r2 = 1.2, 120, A.r2


def cuentas(P):
    H, L, C, V = (P[k] for k in "HLCV"); pc = atras(C, 1); ema = lambda n: pd.DataFrame(C).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()
    with np.errstate(all="ignore"):
        e10, e20 = ema(10), ema(20); atr = rol(np.fmax(H, pc) - np.fmin(L, pc), 20, "mean"); vr = V / atras(rol(V, 20, "mean"), 1)
        mx10, mn10, mx5, mn5 = atras(rol(H, 10, "max"), 1), atras(rol(L, 10, "min"), 1), atras(rol(H, 5, "max"), 1), atras(rol(L, 5, "min"), 1)
        ten = (e10 > e20) & (e20 > atras(e20, 5)); ab = (C < e10) & (C < e20); arr = (C > e10) & (C > e20)
        base = ten & (mx10 - mn10 <= 5 * atr) & (mn10 >= .97 * e20) & (C > mx10) & arr
        pop = (atras(rol(ab.astype(float), 15, "sum"), 1) >= 10) & arr & (C > mx5)
        ext = (C - e10) / atr
    return dict(e10=e10, e20=e20, atr=atr, vr=vr, base=base, pop=pop, ten=ten, ab=ab, ext=ext, mn10=mn10, mn5=mn5)


def operar(P, K, t, j, stop, agota=True):
    """Señal en t. Devuelve (rueda de entrada, precio, rueda de salida, precio, motivo)."""
    O, L, C, V = P["O"], P["L"], P["C"], P["V"]; X = P[PP.OPC["entrada"]]; e = t + 1; pe = X[e, j]
    if not stop < pe: return None
    for k in range(e, min(e + TOPE, len(C) - 1)):
        if (k > e or PP.OPC["entrada"] == "O") and L[k, j] <= stop: return e, pe, k, min(stop, O[k, j]) if k > e else stop, "alarma"
        if K["ab"][k, j] or (agota and K["ext"][k, j] >= 3): return e, pe, k + 1, X[k + 1, j], "medias" if K["ab"][k, j] else "agotamiento"
    k = min(e + TOPE, len(C) - 1)
    return e, pe, k, C[k, j], "plazo"


def operaciones(P, K, S, st, ok, a, z, agota=True):
    out = []
    for j in range(S.shape[1]):
        lib = -1
        for t in np.flatnonzero(S[a:z, j] & ok[a:z, j]) + a:
            if t < lib: continue
            r = operar(P, K, t, j, st[t, j], agota)
            if r: out.append((t, j, *r)); lib = r[2]
    return out


def cartera(ops, P, K, st, I, a, z):
    """Capital día por día. ops: (t, j, e, pe, s, ps, motivo)."""
    C = P["C"]; por = {}
    for o in ops: por.setdefault(o[2], []).append(o)
    cash, ab, cur, inv = 1.0, [], [], []
    for d in range(a, z):
        cap = cash + sum(q * C[d - 1, o[1]] for o, q in ab)
        for x in [x for x in ab if x[0][4] == d]:
            cash += x[1] * x[0][5] * (1 - COSTO / 200); ab.remove(x)
        for o in sorted(por.get(d, []), key=lambda o: -K["vr"][o[0], o[1]]):
            pe = o[3]; q = min(cap * .015 / (pe - st[o[0], o[1]]), cap * .25 / pe, cash / (pe * (1 + COSTO / 200)))
            if q * pe < cap * .01: continue
            cash -= q * pe * (1 + COSTO / 200)
            if o[4] == d: cash += q * o[5] * (1 - COSTO / 200)
            else: ab.append((o, q))
        v = sum(q * C[d, o[1]] for o, q in ab); cur.append(cash + v); inv.append(v / (cash + v))
    f = lambda c: {"anual": r2((c[-1] / c[0]) ** (252 / len(c)) * 100 - 100), "peor_caida": r2((c / np.maximum.accumulate(c) - 1).min() * 100)}
    cur = np.array(cur); g = np.exp(I[a:z] - I[a]); an = np.array([cur[min(i + 252, len(cur) - 1)] / cur[i] - 1 for i in range(0, max(1, len(cur) - 252), 21)])
    return {"kell": f(cur), "mantener_grupo": f(g), "invertido_pct": r2(np.mean(inv) * 100), "mejor_y_peor_año": [r2(an.max() * 100), r2(an.min() * 100)]}


def medir(nom, P, fe, desde="0", hasta="9", carteras=True):
    C = P["C"]; K = cuentas(P); R = np.random.default_rng(20261227)
    with np.errstate(all="ignore"): I = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    ok = np.isfinite(PP.futuro(P, 5)); a, z = max(60, int(np.searchsorted(fe, desde))), min(len(fe) - 2, int(np.searchsorted(fe, hasta)))
    vol = K["vr"] >= 1.5; st = np.where(K["pop"], K["mn5"], K["mn10"]); b, p = K["base"], K["pop"]
    var = {"KELL": ((b | p) & vol, True), "solo base y quiebre": (b & vol, True), "solo wedge pop": (p & ~b & vol, True), "sin pedir volumen": (b | p, True), "sin vender en el agotamiento": ((b | p) & vol, False)}
    trim = np.array([int(f[:4]) * 4 + (int(f[5:7]) - 1) // 3 for f in fe]); res = {}
    print("@@", nom, json.dumps({"papeles": C.shape[1], "desde": fe[a], "hasta": fe[z]}), flush=True)
    F = PP.futuro(P, 20); cand = K["ten"] & ok & ~(b | p)
    for k, (S, ag) in {**var, "tramposa": ((K["ten"] & (F > 5) & (R.random(F.shape) < .02)), True)}.items():
        ops = operaciones(P, K, S, st, ok, a, z, ag)
        if len(ops) < 60: print("@@", nom, k, "pocas", len(ops)); continue
        T = np.array([o[0] for o in ops]); n = np.array([o[5] / o[3] - 1 for o in ops]) * 100 - COSTO; s, e = np.array([o[4] for o in ops]), np.array([o[2] for o in ops])
        ini = e - 1 if PP.OPC["entrada"] == "O" else e; g = n - (np.exp(I[np.maximum(s, ini)] - I[ini]) - 1) * 100
        rie = np.array([1 - st[o[0], o[1]] / o[3] for o in ops]) * 100; f = {"regla": k, "n": len(ops), "neto": r2(n.mean()), "mediana": r2(np.median(n)), "ganan_pct": r2((n > 0).mean() * 100),
             "ganadora_y_perdedora": [r2(n[n > 0].mean()), r2(n[n <= 0].mean())], "ruedas": r2(np.mean(s - e)), "riesgo_a_la_alarma": r2(np.median(rie)), "neto_rango95": A.rango(n, trim[T], R),
             "contra_grupo": r2(g.mean()), "contra_grupo_rango95": A.rango(g, trim[T], R), "sin_5pct_mejores": r2(np.sort(n)[: -max(1, len(n) // 20)].mean()), "salidas": {m: r2(np.mean([o[6] == m for o in ops]) * 100) for m in ("alarma", "medias", "agotamiento", "plazo")}}
        if k == "KELL":
            dif, tr = [], []
            for o, x in zip(ops, n):
                c = np.flatnonzero(cand[o[0]]); c = c[c != o[1]]; q = 1 - st[o[0], o[1]] / o[3]; y = []
                for w in (R.choice(c, 3, replace=False) if len(c) >= 3 else []):
                    r = operar(P, K, o[0], w, P[PP.OPC["entrada"]][o[0] + 1, w] * (1 - q), ag)
                    if r: y.append((r[3] / r[1] - 1) * 100 - COSTO)
                if y: dif.append(x - np.mean(y)); tr.append(trim[o[0]])
            f["contra_sorteados"] = [r2(np.mean(dif)), A.rango(np.array(dif), np.array(tr), R)]
        if carteras and k != "tramposa": f["cartera"] = cartera(ops, P, K, st, I, a, z)
        f["pasa"] = bool(n.mean() > 0 and f["contra_grupo_rango95"][0] > 0); res[k] = f; print("@@", nom, json.dumps(f, ensure_ascii=False), flush=True)
    return res


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(spy) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, _ = PP.panel(lim(A.bajar(ced, "max")), spy); medir("CEDEARS_2002_2016", P, spy, hasta="2016-12-27"); x = medir("EXAMEN_CEDEARS", P, spy, desde="2016-12-27"); medir("CEDEARS_2020", P, spy, desde="2020", hasta="2021")
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, _ = PP.panel(lim(A.bajar(otras, "max")), spy); y = medir("EXAMEN_SP", P, spy)
    print("@@ VARA", {k: [x[k]["pasa"], y[k]["pasa"]] for k in x if k in y}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fe); PP.OPC.update(entrada="C", monto=1e5); medir("ARGENTINAS", P, fe)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
