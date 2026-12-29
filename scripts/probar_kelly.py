"""28/12/2026 (Clau, por un tweet de calculadoras para mercados de predicción): ¿un cuarto de Kelly gana más que el monto que usa hoy la mesa?
SOLO PRUEBA, fuentes públicas (Yahoo, data912, SEC, lista del S&P 500): sin IOL, sin IA, sin la base. NO mezclar. Definido ANTES de mirar; no se ajusta.
Cartera simulada con las reglas de la mesa que se pueden rehacer con precios. Hasta 3 compras por día (riesgo.max_propuestas_dia), sorteadas entre las señales
  del día (mismo sorteo para todos los montos); no se repite un papel abierto; sin deuda; tope 25% por papel; 0,6% por punta.
Reglas: gap, máximo de 52, contracción y tendencia (20 ruedas); Wall Street (60); pánico (63; en CEDEARs solo empresas que ganan plata);
  argentinas: rebote y pánico (63) y Anticipador (20).
Salida: alarma a distancia D o fin del plazo (si abre debajo de la alarma, a la apertura). D = 25% en las de 60 o más; en las de 20, el plan de Riesgo:
  (1,5 x raíz(plazo/10) + 0,25) x ATR14, entre 1 ATR y 25%.
Montos:
  hoy        1% del capital / D, tope 25%. Rebote y pánico argentinos, la mitad.
  kelly/4    f = p/L - (1-p)/G de las compras YA CERRADAS de esa regla (p aciertos, G y L ganancia y pérdida promedio, con comisión). Un cuarto, tope 25%.
             f negativo = no compra. Menos de 20 cerradas = como hoy.
  Informan: kelly/2; "hoy nivelado" (hoy x un factor para tener invertido lo mismo que kelly/4: separa elegir mejor de solo poner más);
             "kelly mezclado" (los f se reparten entre las reglas al azar cada mes: si gana igual, los aciertos no aportan).
Vara, en los DOS exámenes (CEDEARs desde 12/2016; S&P 500 fuera de CEDEARs desde 2002):
  1 más ganancia por año que hoy, con el rango del 95% (sorteando semestres) sobre cero;  2 lo mismo contra hoy nivelado;
  3 peor caída de la cartera no más de 5 puntos peor que hoy.
Argentinas (dólares CCL, US$ 100.000 por día) informan: pocos episodios.
Agregado DESPUÉS de la primera corrida (para entender; no cambia la vara): "hoy sin perdedoras" = el monto de hoy, pero sin comprar con una regla cuyo f es 0.
  Si kelly/4 no le gana, lo que suma es dejar de usar reglas que pierden y no el monto.
Límites: solo papeles que hoy existen, sin dividendos, sin filtros ni votos del Comité; efectivo a 0%."""
import csv, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_cuatro_controles as CC
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

PUNTA, TOPE, MAXD, MINC, SORTEOS = .006, .25, 3, 20, 20
r2 = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v), n)


def salida(P, i, j, h, D, entrada):
    """(precio de entrada, precio de salida, rueda de salida). La señal es al cierre de i; se compra en i+1."""
    e = P[entrada][i + 1, j]; s = e * (1 - D); O, L, C = (P[k][:, j] for k in "OLC")
    for q in range(i + 1 if entrada == "O" else i + 2, i + h + 1):
        if L[q] <= s: return e, (min(s, O[q]) if q > i + 1 else s), q
    return e, C[i + h], i + h


def neto(e, x): return x * (1 - PUNTA) / (e * (1 + PUNTA)) - 1


def kelly(r):
    """Fracción completa de Kelly con ganancia y pérdida promedio por peso puesto. Sin pérdidas o sin ganancias: el extremo."""
    g, l = r[r > 0], -r[r <= 0]
    if not len(g): return 0.0
    if not len(l) or l.mean() <= 0: return 99.0
    p = len(g) / len(r)
    return max(0.0, p / l.mean() - (1 - p) / g.mean())


class Mundo:
    def __init__(s, nom, P, fechas, reglas, entrada, monto, lo, mitad=()):
        s.nom, s.P, s.fe, s.en, s.lo, s.mitad = nom, P, fechas, entrada, lo, set(mitad)
        s.reglas = list(reglas); s.T = len(fechas); C, H, L = P["C"], P["H"], P["L"]; pc = atras(C, 1)
        with np.errstate(all="ignore"): s.atr = rol(np.fmax(H - L, np.fmax(abs(H - pc), abs(L - pc))), 14, "mean") / C
        s.h, s.dia, s.memo, s.K, s.info = [], [], {}, [], {}
        for r, k in enumerate(s.reglas):
            S, h, desde = reglas[k]; F = CC.futuro(P, h, entrada, monto); S = S & np.isfinite(F) & np.isfinite(s.atr); S[:max(lo, desde)] = False; s.h.append(h)
            s.dia.append([np.flatnonzero(S[t]) for t in range(s.T)])
            d, j = unicas(S, F, h); z = [s.op(r, a, b) for a, b in zip(d, j)]
            x = np.array([neto(a, b) for a, b, _ in z]); q = np.array([c for *_, c in z], int); o = np.argsort(q, kind="stable"); x, q = x[o], q[o]
            f, ant = np.full(s.T, np.nan), -1
            for t in range(s.T):
                n = np.searchsorted(q, t, "right")
                if n >= MINC: f[t] = f[t - 1] if n == ant else kelly(x[:n])
                ant = n
            s.K.append(f); w, l = x[x > 0], x[x <= 0]
            s.info[k] = {"compras": len(x), "acierta": r2((x > 0).mean() * 100, 1), "gana": r2(w.mean() * 100), "pierde": r2(l.mean() * 100), "neto": r2(x.mean() * 100),
                         "kelly_completo_hoy": r2(f[-1]), "dias_con_f_cero_pct": r2(np.mean(f[np.isfinite(f)] == 0) * 100, 0), "cuarto_llega_al_tope_pct": r2(np.mean(f[np.isfinite(f)] / 4 >= TOPE) * 100, 0)} if len(x) else {"compras": 0}
        s.K = np.array(s.K); R = np.random.default_rng(5); s.KM = s.K.copy(); mes = np.array([f[:7] for f in fechas])
        for m in np.unique(mes):
            t = np.flatnonzero(mes == m); s.KM[:, t] = s.K[R.permutation(len(s.K))][:, t]

    def D(s, r, i, j):
        if s.h[r] >= 60: return .25
        a = s.atr[i, j]; return float(np.clip(a * (1.5 * (s.h[r] / 10) ** .5 + .25), a, .25))

    def op(s, r, i, j):
        k = (r, i, j)
        if k not in s.memo: s.memo[k] = salida(s.P, i, j, s.h[r], s.D(r, i, j), s.en)
        return s.memo[k]

    def peso(s, modo, r, i, j, f):
        hoy = min(TOPE, .01 / s.D(r, i, j)) * (.5 if s.reglas[r] in s.mitad else 1)
        if modo == "hoy": return min(TOPE, hoy * f)
        if modo == "sin_perdedoras": return 0.0 if s.K[r, i] == 0 else hoy
        k = (s.KM if modo == "mezclado" else s.K)[r, i]
        return hoy if not np.isfinite(k) else min(TOPE, k * f)

    def cartera(s, modo, f, semilla):
        """Valor diario, parte invertida, cantidad de papeles y peor operación en % del capital."""
        C, R = s.P["C"], np.random.default_rng(semilla); caja, ab = 1.0, {}; V, inv, n, peor = np.ones(s.T), np.zeros(s.T), np.zeros(s.T), 0.0; orden, compras, rec = [], 0, 0
        for t in range(s.lo, s.T):
            for j, r, i, w in orden:                                   # decididas al cierre anterior
                e, x, q = s.op(r, i, j); m = min(w * V[t - 1], caja)
                if m < .002 * V[t - 1]: rec += 1; continue
                caja -= m; ab[j] = (m / (e * (1 + PUNTA)), x, q, m, V[t - 1]); compras += 1
            for j in [j for j, a in ab.items() if a[2] == t]:
                u, x, _, m, v0 = ab.pop(j); c = u * x * (1 - PUNTA); caja += c; peor = min(peor, (c - m) / v0)
            val = sum(a[0] * C[t, j] for j, a in ab.items()); V[t] = caja + val; inv[t] = val / V[t]; n[t] = len(ab)
            cand = [(j, r) for r in range(len(s.reglas)) for j in s.dia[r][t]]; orden = []
            if cand:
                for k in R.permutation(len(cand)):                     # mismo sorteo para todos los montos
                    j, r = cand[k]
                    if len(orden) == MAXD: break
                    if j in ab or any(j == o[0] for o in orden): continue
                    w = s.peso(modo, r, t, j, f)
                    if w > 0: orden.append((j, r, t, w))
        return V[s.lo:], inv[s.lo:], n[s.lo:], peor * 100, compras


def caida(V): return float((V / np.maximum.accumulate(V) - 1).min() * 100)


def anual(V): return (V[-1] ** (252 / len(V)) - 1) * 100


def examen(M):
    print("@@", M.nom, "reglas", json.dumps(M.info, ensure_ascii=False), flush=True)
    corre = lambda modo, f, n=SORTEOS: [M.cartera(modo, f, 100 + k) for k in range(n)]
    X = {"hoy": corre("hoy", 1), "kelly/4": corre("kelly", .25), "kelly/2": corre("kelly", .5), "kelly mezclado": corre("mezclado", .25), "hoy sin perdedoras": corre("sin_perdedoras", 1)}
    meta = np.mean([x[1].mean() for x in X["kelly/4"]]); a, b = .02, 25.0        # factor que iguala lo invertido
    for _ in range(9):
        c = (a * b) ** .5
        if np.mean([x[1].mean() for x in corre("hoy", c, 4)]) < meta: a = c
        else: b = c
    X["hoy nivelado"] = corre("hoy", c); sem = np.array([f[:4] + ("a" if f[5:7] < "07" else "b") for f in M.fe[M.lo:]])[1:]
    lg = {k: np.mean([np.diff(np.log(x[0])) for x in v], 0) for k, v in X.items()}; R = np.random.default_rng(20261228); u, inv = np.unique(sem, return_inverse=True)
    def rango(d):
        s, n = np.bincount(inv, d), np.bincount(inv); k = R.integers(0, len(u), (10000, len(u))); return [r2(v) for v in np.percentile(s[k].sum(1) / n[k].sum(1) * 25200, [2.5, 97.5])]
    med = lambda g: float(np.median(g)); res = {}
    for k, v in X.items():
        res[k] = {"anual": r2(med([anual(x[0]) for x in v])), "anual_10_90": [r2(z) for z in np.percentile([anual(x[0]) for x in v], [10, 90])], "peor_caida": r2(med([caida(x[0]) for x in v])), "invertido_pct": r2(np.mean([x[1].mean() for x in v]) * 100, 0),
                  "papeles": r2(np.mean([x[2].mean() for x in v]), 1), "peor_operacion_pct_capital": r2(med([x[3] for x in v])), "compras": int(med([x[4] for x in v]))}
        if k != "hoy": res[k]["contra_hoy_por_anio"] = [r2(z := (lg[k] - lg["hoy"]).mean() * 25200), *rango(lg[k] - lg["hoy"])]
        print("@@", M.nom, k, json.dumps(res[k]), flush=True)
    d = lg["kelly/4"] - lg["hoy nivelado"]; m = lg["kelly/4"] - lg["kelly mezclado"]; na, nb = rango(d), rango(m); h = len(d) // 2; dh = lg["kelly/4"] - lg["hoy"]
    z = lg["kelly/4"] - lg["hoy sin perdedoras"]; print("@@", M.nom, "DESPUES kelly4_contra_hoy_sin_perdedoras", [r2(z.mean() * 25200), *rango(z)], "mitades", [r2(z[:h].mean() * 25200), r2(z[h:].mean() * 25200)], flush=True)
    v = {"1_gana_mas": res["kelly/4"]["contra_hoy_por_anio"][1] > 0, "2_a_igual_inversion": na[0] > 0, "3_caida": res["kelly/4"]["peor_caida"] >= res["hoy"]["peor_caida"] - 5}
    print("@@", M.nom, "VEREDICTO", json.dumps({"desde": M.fe[M.lo], "hasta": M.fe[-1], "factor_nivelado": r2(c), "kelly4_contra_nivelado": [r2(d.mean() * 25200), *na], "kelly4_contra_mezclado": [r2(m.mean() * 25200), *nb],
          "mitades_contra_hoy": [r2(dh[:h].mean() * 25200), r2(dh[h:].mean() * 25200)], **{k: bool(x) for k, x in v.items()}, "pasa": all(v.values())}), flush=True)


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    def lados(fe, r):
        return [pd.Series(dict(gratis.yahoo(x, r)), dtype=float).reindex(fe).ffill().to_numpy() for x in ("SPY", "^VIX", "^TNX")]
    def reglas(P, fe, r, panico):
        g = {k: (S, h, 0) for k, (S, h) in CC.reglas_cazador(P).items()}
        return {**g, "wallstreet": (CC.regla_wallstreet(P, *lados(fe, r)), 60, 0), "panico": (panico, 63, 0)}
    ced = PP.universo("cedears"); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(bajar(ced, "10y"), fe)
    examen(Mundo("CEDEARS", P, fe, reglas(P, fe, "10y", CC.panico_gana(P, tks, fe)), "O", 0.0, CC.INI))
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    ser = {t: w for t, v in bajar(otras, "max").items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}; P, tks = PP.panel(ser, fe)
    examen(Mundo("SP500", P, fe, reglas(P, fe, "max", PP.s_panico(P)), "O", 0.0, CC.INI))
    acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10); cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fe)
    examen(Mundo("ARGENTINAS", P, fe, {"rebote": (PP.s_rebote(P), 63, 0), "panico": (PP.s_panico(P), 63, 0), "anticipador_arg": (CC.anticipador_arg(acc, merv, rp, ccl, fe, tks), 20, 750)}, "C", 1e5, CC.INI, ("rebote", "panico")))


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
