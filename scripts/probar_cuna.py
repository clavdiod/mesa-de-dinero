"""31/12/2026 (pedido de Clau, por un tweet de @SomosTraders): cuña alcista semanal rota para abajo en el SPY, con objetivo de -25%.
SOLO PRUEBA, solo fuentes públicas (Yahoo, data912, lista del S&P 500): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

El tweet no da reglas: versión propia, fijada ANTES de mirar estos resultados; no se ajusta. (Una prueba chica previa, S&P y Nasdaq 1999-2018, usó la misma
definición de cuña y dio 12 y 14 casos sin efecto: esos años ya estaban vistos en los índices.)
  Velas semanales, en logaritmos. PISO / TECHO = mínimo / máximo de 4 semanas para cada lado (se conoce 4 semanas después). Informa: 6 semanas.
  Línea de abajo = los dos últimos pisos de las 130 semanas previas, subiendo. Línea de arriba = primer y último techo desde 26 semanas antes del primer piso.
  CUÑA = las dos suben y la de abajo sube más rápido (se cierran). ROTURA = la semana cierra debajo de la línea de abajo y la anterior no. Una cada 13 semanas.
  VUELTA (lo que el tweet dice que pasa hoy) = tras la rotura cerró 3% o más debajo de la línea y, dentro de 13 semanas, el máximo vuelve a 2% o menos de la
    línea y cierra debajo.   OBJETIVO = alto de la cuña en el primer piso, restado desde la rotura.
  Informan: SOLO LINEA (rompe la línea de abajo aunque no haya cuña) y CUÑA de 6 semanas.
Medida: del cierre de la señal a 26 semanas (principal; 13 y 52 informan). Papeles: menos el promedio de todos los papeles en las mismas semanas.
  Índices: menos lo que ese índice hizo en promedio en cualquier semana. Rango 95% por semestres.
VARA (¿sirve para vender?), para ROTURA y para VUELTA por separado:
  (1) PAPELES: en los DOS exámenes (CEDEARs desde 12/2016 y S&P 500 fuera de CEDEARs desde 2002) rinde 1,2 puntos (la comisión) o más por debajo del grupo, con el
      rango 95% entero bajo cero, y sigue bajo cero en el 30% final.
  (2) INDICE: S&P 500 desde 1927 rinde menos que lo normal con rango 95% bajo cero, y los otros índices juntos también rinden menos.
  AVISA DERRUMBES si las caídas de 25% o más dentro del año son al menos 1,5 veces las normales, en el S&P 500 y en los otros índices.
OBJETIVO: cuántas veces se llegó en 52 semanas, contra cuántas veces cae eso mismo el mismo papel (o índice) desde cualquier semana.
Testigo: "tramposa" (roturas de línea que miran el futuro) tiene que dar claramente bajo cero.
Agregado DESPUÉS de la primera corrida (solo informa, no cambia la vara): ROTURA K13 y VUELTA K13 = lo mismo con pisos y techos de 13 semanas para cada lado, los
  grandes que usa el dibujo del tweet (4/2025 y 3/2026); y los otros índices sin Brasil ni México (su inflación vieja infla lo «normal»).
Límites: solo papeles que hoy existen; el dibujante elige a ojo y esto es una regla escrita; antes de 1962 el S&P no tiene máximos y mínimos del día.
"""
import csv, io, json, os, sys, time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP

COSTO, HS, r2 = 1.2, (13, 26, 52), A.r2
OTROS = {"^IXIC": "Nasdaq", "^RUT": "Russell 2000", "^GDAXI": "Alemania", "^FTSE": "Reino Unido", "^FCHI": "Francia", "^N225": "Japón", "^HSI": "Hong Kong", "^GSPTSE": "Canadá", "^AXJO": "Australia", "^KS11": "Corea", "^BVSP": "Brasil", "^MXX": "México"}
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def semanal(P, fe):
    """Panel diario -> semanal. Devuelve {H,L,C en log, vivo} y la última fecha de cada semana."""
    d = pd.to_datetime(pd.Series(fe)); w = (d - pd.to_timedelta(d.dt.weekday, unit="D")).to_numpy(); ini = np.flatnonzero(np.r_[True, w[1:] != w[:-1]]); fin = np.r_[ini[1:], len(fe)] - 1
    with np.errstate(all="ignore"):
        Q = {"H": np.log(np.fmax.reduceat(P["H"], ini)), "L": np.log(np.fmin.reduceat(P["L"], ini)), "C": np.log(P["C"][fin])}
        v = np.add.reduceat(np.nan_to_num(P["V"]) > 0, ini) > 0
    Q["vivo"] = v & np.isfinite(Q["C"])
    return Q, [fe[i] for i in fin]


def senales(H, L, C, K):
    """Un papel. Lista de (tipo, semana, objetivo en log desde el cierre, línea)."""
    n = len(C); out = []; h = pd.Series(H); l = pd.Series(L); m = 2 * K + 1
    pt = np.flatnonzero((h == h.rolling(m, center=True).max()).to_numpy()); pp = np.flatnonzero((l == l.rolling(m, center=True).min()).to_numpy())
    ult = {"cuna": -99, "linea": -99}; pend = None
    for t in range(60, n):
        if pend:
            t0, l1, ms, obj, bajo = pend; x = L[l1] + ms * (t - l1)
            if t - t0 > 13 or C[t] >= x: pend = None
            elif bajo and H[t] >= x + np.log(.98): out.append(("VUELTA", t, C[t] - obj, x)); pend = None
            elif C[t] <= x + np.log(.97): pend = (t0, l1, ms, obj, True)
        q = pp[(pp + K < t) & (pp > t - 130)]
        if len(q) < 2: continue
        l1, l2 = q[-2:]; ms = (L[l2] - L[l1]) / (l2 - l1)
        if not ms > 0: continue
        x = L[l1] + ms * (t - l1)
        if not (C[t] < x and C[t - 1] >= x - ms): continue
        if t - ult["linea"] >= 13: out.append(("LINEA", t, np.nan, x)); ult["linea"] = t
        a = pt[(pt + K < t) & (pt > t - 130) & (pt >= l1 - 26)]
        if len(a) < 2 or t - ult["cuna"] < 13: continue
        h1, h2 = a[0], a[-1]; mr = (H[h2] - H[h1]) / (h2 - h1); alto = H[h1] + mr * (l1 - h1) - L[l1]
        if not (0 < mr < ms and alto > 0): continue
        obj = x - alto; out.append(("ROTURA", t, C[t] - obj, x)); ult["cuna"] = t; pend = (t, l1, ms, obj, C[t] <= x + np.log(.97))
    return out


def juntar(Q):
    o = []
    for j in range(Q["C"].shape[1]):
        v = np.flatnonzero(np.isfinite(Q["C"][:, j]))
        if len(v) < 120: continue
        a = v[0]; z = [Q[k][a:, j] for k in "HLC"]
        o += [(q, t + a, j, d, x) for q, t, d, x in senales(*z, 4)] + [("ROTURA K6", t + a, j, d, x) for q, t, d, x in senales(*z, 6) if q == "ROTURA"] + [(q + " K13", t + a, j, d, x) for q, t, d, x in senales(*z, 13) if q != "LINEA"]
    return o


def medir(nom, Q, fe, S, desde="0", hasta="9", grupo=True):
    C, L = Q["C"], Q["L"]; T = len(C); R = np.random.default_rng(20261231); a, z = int(np.searchsorted(fe, desde)), int(np.searchsorted(fe, hasta)); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])
    F = {}
    for h in HS: F[h] = np.full_like(C, np.nan); F[h][:-h] = (np.exp(C[h:] - C[:-h]) - 1) * 100
    with np.errstate(all="ignore"):
        g = np.zeros(C.shape); g[1:] = np.clip(np.exp(C[1:] - C[:-1]) - 1, -.7, 1); I = np.log1p(np.nan_to_num(np.nanmean(np.where(np.isfinite(g) & Q["vivo"], g, np.nan), axis=1))).cumsum()
    B = {h: np.r_[(np.exp(I[h:] - I[:-h]) - 1) * 100, np.full(h, np.nan)][:, None] * np.ones(C.shape[1]) if grupo else np.nanmean(F[h][a:z], axis=0)[None, :] * np.ones((T, 1)) for h in HS}
    mn = pd.DataFrame(L[::-1]).rolling(52, min_periods=52).min().to_numpy()[::-1]; M = np.full_like(C, np.nan); M[:-1] = mn[1:]; M = M - C  # peor mínimo de las 52 semanas siguientes
    val = np.isfinite(M) & Q["vivo"]; val[:a] = False; val[z:] = False; cae = np.log(.75); corte = a + int((min(z, T) - a) * .7); res = {}
    base25 = np.array([np.mean(M[val[:, j], j] <= cae) if val[:, j].any() else np.nan for j in range(C.shape[1])])
    dice(nom, {"series": C.shape[1], "desde": fe[a], "final_desde": fe[min(corte, T - 1)], "hasta": fe[min(z, T) - 1], "normal": {h: [r2(np.nanmean(F[h][a:z])), r2(np.nanmean((F[h][a:z] > 0)[np.isfinite(F[h][a:z])]) * 100)] for h in HS}, "normal_cae_25_en_el_año": r2(np.mean(M[val] <= cae) * 100)})
    tr = [("TRAMPOSA", t, j, d, x) for q, t, j, d, x in S if q == "LINEA" and np.isfinite(F[26][t, j]) and F[26][t, j] < B[26][t, j]]
    for k in ("ROTURA", "VUELTA", "ROTURA K6", "ROTURA K13", "VUELTA K13", "LINEA", "TRAMPOSA"):
        E = [s for s in (tr if k == "TRAMPOSA" else S) if s[0] == k and a <= s[1] < z and Q["vivo"][s[1], s[2]]]
        f = {"senal": k, "n": len(E)}
        if len(E) < 5: dice(nom, f); continue
        t, j, d = np.array([s[1] for s in E]), np.array([s[2] for s in E]), np.array([s[3] for s in E], float)
        for h in HS:
            y, b = F[h][t, j], B[h][t, j]; m = np.isfinite(y) & np.isfinite(b); u = (y - b)[m]
            if m.sum() < 3: continue
            f[f"a{h}"] = {"n": int(m.sum()), "despues": r2(y[m].mean()), "suben": r2((y[m] > 0).mean() * 100), "contra_lo_normal": [r2(u.mean()), A.rango(u, sem[t[m]], R)]}
            if h == 26: fi = m & (t >= corte); f["final_30"] = [int(fi.sum()), r2((y - b)[fi].mean()) if fi.any() else None]
        m = np.isfinite(M[t, j])
        if m.any():
            f["cae_25_en_el_año"] = {"n": int(m.sum()), "pct": r2((M[t, j][m] <= cae).mean() * 100), "normal_mismas_series": r2(np.nanmean(base25[j[m]]) * 100)}
            q = m & np.isfinite(d) & (d > 0)
            if q.any(): f["objetivo"] = {"n": int(q.sum()), "distancia_mediana": r2((1 - np.exp(-np.median(d[q]))) * 100), "llega_pct": r2((M[t, j][q] <= -d[q]).mean() * 100), "normal_misma_distancia": r2(np.mean([np.mean(M[val[:, y], y] <= -x) for x, y in zip(d[q], j[q])]) * 100)}
        res[k] = f; dice(nom, f)
    return res


def hoy(nom, Q, fe, S, tks):
    T = len(fe); r = []
    for q, t, j, d, x in S:
        if q in ("ROTURA", "VUELTA", "ROTURA K13", "VUELTA K13") and t >= T - 8: r.append([tks[j], q, fe[t], "precio %.2f" % np.exp(Q["C"][-1, j]), "línea entonces %.2f" % np.exp(x), "objetivo %.2f" % np.exp(Q["C"][t, j] - d)])
    dice("HOY " + nom, sorted(r))


def largo(s):
    """Velas diarias de Yahoo desde el principio (la mesa las pide recién desde 2000)."""
    from datetime import datetime, timedelta
    from urllib.parse import quote
    from mesa.datos import gratis
    for k in range(4):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=-1500000000&period2={int(time.time())}&interval=1d", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
            q = x["indicators"]["quote"][0]; dia = lambda ts: (datetime(1970, 1, 1) + timedelta(seconds=ts + (x["meta"].get("gmtoffset") or 0))).date().isoformat()
            return list({dia(ts): {"fecha": dia(ts), "o": q["open"][i] or c, "h": q["high"][i] or c, "l": q["low"][i] or c, "c": c} for i, ts in enumerate(x["timestamp"]) if (c := q["close"][i])}.values())
        except Exception as e: print("reintento", s, type(e).__name__, flush=True); time.sleep(2 + k)
    raise RuntimeError("Yahoo no dio " + s)


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    def ind(s, desde="0"):
        v = [x for x in largo(s) if x["fecha"] >= desde]; fe = [x["fecha"] for x in v]
        P = {k: np.array([[x.get(c) or np.nan] for x in v], float) for k, c in zip("OHLC", "ohlc")}
        for k in "HL": P[k] = np.where(np.isfinite(P[k]), P[k], P["C"])
        P["H"], P["L"] = np.fmax(P["H"], P["C"]), np.fmin(P["L"], P["C"]); P["V"] = np.ones_like(P["C"]); return semanal(P, fe)
    Q, fe = ind("^GSPC"); dice("LARGO S&P", {"semanas": len(fe), "desde": fe[0]})
    if len(fe) < 3000: raise SystemExit("Yahoo no dio el S&P largo")
    S = juntar(Q); dice("FECHAS ROTURA S&P", [[fe[s[1]], None if s[1] + 26 >= len(fe) else r2((np.exp(Q["C"][s[1] + 26, 0] - Q["C"][s[1], 0]) - 1) * 100)] for s in S if s[0] == "ROTURA"]); i1 = medir("INDICE_SP", Q, fe, S, grupo=False); hoy("S&P", Q, fe, S, ["S&P 500"])
    Qs, fs = ind("SPY"); hoy("SPY", Qs, fs, juntar(Qs), ["SPY"])
    for K in (4, 13):
        l = pd.Series(Qs["L"][:, 0]); p = np.flatnonzero((l == l.rolling(2 * K + 1, center=True).min()).to_numpy())[-3:]; dice(f"PISOS SPY K{K}", [[fs[i], r2(np.exp(l[i]))] for i in p])
    dice("SPY ULTIMAS SEMANAS", [[fs[i], *(r2(np.exp(Qs[k][i, 0])) for k in "HLC")] for i in range(len(fs) - 10, len(fs))])
    tot = {}
    for s in OTROS:
        try: tot[s] = ind(s)
        except Exception as e: print("sin", s, type(e).__name__)
    cal = sorted({f for _, x in tot.values() for f in x}); lun = lambda f: str((pd.Timestamp(f) - pd.Timedelta(days=pd.Timestamp(f).weekday())).date())
    sems = sorted({lun(f) for f in cal}); pos = {f: i for i, f in enumerate(sems)}; Qo = {k: np.full((len(sems), len(tot)), np.nan) for k in "HLC"}
    for c, (q, x) in enumerate(tot.values()):
        ii = [pos[lun(f)] for f in x]
        for k in "HLC": Qo[k][ii, c] = q[k][:, 0]
    for k in "HLC": Qo[k] = pd.DataFrame(Qo[k]).ffill().to_numpy()
    Qo["vivo"] = np.isfinite(Qo["C"]); dice("OTROS", list(tot)); i2 = medir("OTROS_INDICES", Qo, sems, juntar(Qo), grupo=False)
    sin = [i for i, k in enumerate(tot) if k not in ("^BVSP", "^MXX")]; Qx = {k: v[:, sin] for k, v in Qo.items()}; medir("OTROS_SIN_BRASIL_MEXICO", Qx, sems, juntar(Qx), grupo=False)
    ced = PP.universo("cedears"); PP.OPC.update(entrada="O", monto=0.0)
    lim = lambda s: {t: w for t, v in s.items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 700}
    spy = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    P, tk = PP.panel(lim(A.bajar(ced, "max")), spy); Q, fe = semanal(P, spy); S = juntar(Q); medir("CEDEARS_2002_2016", Q, fe, S, hasta="2016-07"); c1 = medir("EXAMEN_CEDEARS", Q, fe, S, desde="2016-12-27"); hoy("CEDEARS", Q, fe, S, tk)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    P, tk = PP.panel(lim(A.bajar(otras, "max")), spy); Q, fe = semanal(P, spy); S = juntar(Q); c2 = medir("EXAMEN_SP", Q, fe, S)
    for k in ("ROTURA", "VUELTA"):
        g = lambda r: r.get(k, {}).get("a26", {}).get("contra_lo_normal"); v = [g(x) for x in (c1, c2, i1, i2)]
        pap = [bool(x and x[0] <= -COSTO and x[1][1] < 0 and (r[k]["final_30"][1] or 0) < 0) for x, r in zip(v[:2], (c1, c2))]
        der = [bool((q := r.get(k, {}).get("cae_25_en_el_año")) and q["pct"] >= 1.5 * q["normal_mismas_series"]) for r in (i1, i2)]
        print("@@ VARA", k, {"papeles": pap, "indice": [bool(v[2] and v[2][1][1] < 0), bool(v[3] and v[3][0] < 0)], "avisa_derrumbes": der}, flush=True)
    print("@@ TESTIGO", [r.get("TRAMPOSA", {}).get("a26", {}).get("contra_lo_normal") for r in (c1, c2, i1, i2)], flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts()
    fe = sorted(cu[cu >= len(acc) * .4].index); P, tk = PP.panel(acc, fe); Q, fe = semanal(P, fe); S = juntar(Q); medir("ARGENTINAS", Q, fe, S); hoy("ARGENTINAS", Q, fe, S, tk)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
