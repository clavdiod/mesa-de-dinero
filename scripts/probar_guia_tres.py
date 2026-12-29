"""29/12/2026 (Clau, por una guía de un tweet): tres ideas. 1) más prueba cuantas más ideas se prueban, 2) mezclar 10.000 veces el orden de las
operaciones, 3) alarma inicial a 2 ATR. SOLO PRUEBA, fuentes públicas (Yahoo, data912, SEC, lista del S&P 500): sin IOL, sin IA, sin la base.
NO mezclar en main. Definido ANTES de mirar; no se ajusta.
Exámenes: CEDEARs (10 años) y S&P 500 fuera de CEDEARs (desde 2002). Las argentinas (dólares CCL) solo informan: pocos episodios.

1 SUERTE. El control de suerte del 26/12 pedía un Sharpe que ni mantener todo pasaba. Acá se mide la ventaja CONTRA EL GRUPO en las mismas ruedas.
  t = ventaja promedio por compra / su error (sumas por mes, Newey-West por el plazo). Compras sin repetir papel abierto.
  Raya de la guía: 3,0. Raya propia: se corren las señales en el tiempo (la elección del día pasa a ser azar; se le saca a cada papel su ventaja promedio
  y no se usan corridas que caigan en el año anterior a la señal, que es la suba que la disparó; corregido con datos inventados antes de la corrida real), se junta el t de esas corridas y se mira el
  MEJOR de 200 intentos (los que ya se le cuentan a la mesa); vale el 95% de las veces.
  Vara: una regla tiene ventaja probada si, con costos (1,2%), su t pasa las DOS rayas en los DOS exámenes.
2 MEZCLA. Cartera simulada con las reglas y montos de hoy (probar_kelly.py: 1% de riesgo, tope 25%, 3 compras por día), 20 sorteos; "hoy" y
  "sin_perdedoras" (no compra con reglas que venían perdiendo; más parecido a la mesa actual).
  GUIA = mezclar las operaciones sueltas. MESES = sortear meses enteros de la cartera (conserva que los papeles caigan juntos). 10.000 mezclas.
  Vara: el método GUIA sirve si, armado con la primera mitad de los años, su "peor 5%" a un año se supera en 10% o menos de los años de la segunda
  mitad, en los dos exámenes. Además informa la chance de caer más de 5% y 8% en un año, y qué parte del monto de hoy la dejaría en 5% o menos.
3 ALARMA. Mismas compras que probar_sistema_alarmas.py (cualquiera arriba de su media de 200, 60 ruedas, objetivo +12%). Sistema de hoy: tope 8% abajo;
  con +5%, la mitad de lo mejor ganado; al llegar al objetivo, 20% debajo del máximo sin bajar la alarma. Cambia SOLO el tope inicial:
  ATR2 (principal), y para informar ATR1.5, ATR3 y ATR2_5a12 (2 ATR entre 5% y 12%, el que ya usa la mesa en "compra grande").
  Vara: ATR2 sirve si en los DOS exámenes le gana a 8% con el rango 95% (por semestres) sobre cero, (a) con el mismo monto en cada compra y
  (b) con el monto de la guía (riesgo / distancia, tope 25%), a igual inversión promedio y contra el grupo.
  Informa: las reglas de compra de la mesa en cartera, con 2 y 3 ATR en lugar de su alarma actual.
Límites: solo papeles que hoy existen, sin dividendos, sin votos ni filtros del Comité, cierre como disparo en la parte 3."""
import csv, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_cuatro_controles as CC
import probar_kelly as K
import probar_permutacion as PP
from probar_permutacion import atras, rol, unicas

HP, COSTO, INTENTOS, MEZCLAS, SORTEOS = 60, 1.2, 200, 10000, 20
r2 = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v), n)
sale = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)


# ---------- 1: suerte ----------
def te(x, mes, nm, lag):
    """(promedio, error) con sumas por mes y Newey-West."""
    n = np.bincount(mes, minlength=nm); s = np.bincount(mes, x, nm); m = s.sum() / n.sum(); u = s - m * n
    v = (u * u).sum() + 2 * sum((1 - l / (lag + 1)) * (u[l:] * u[:-l]).sum() for l in range(1, lag + 1))
    return m, np.sqrt(max(v, 1e-12)) / n.sum()


def suerte(nom, P, fe, reglas, en, monto, lo):
    R = np.random.default_rng(20261229); T = len(fe); _, mes = np.unique([f[:7] for f in fe], return_inverse=True); nm = mes.max() + 1; res, pool = {}, []
    for k, (S, h, desde) in reglas.items():
        F = CC.futuro(P, h, en, monto); S = S.copy(); a = max(lo, desde); S[:a] = False; d, j = unicas(S, F, h)
        if len(d) < 40: sale(nom, "suerte", k, {"pocas": len(d)}); continue
        with np.errstate(all="ignore"): X = F - np.nanmean(F, axis=1)[:, None]
        with np.errstate(all="ignore"): X0 = X - np.nanmean(X, axis=0)  # para el azar: sin la ventaja fija de cada papel (correr las fechas no la rompe)
        lag = int(np.ceil(h / 21)); m, e = te(X[d, j], mes[d], nm, lag); L = T - h - a; q = d - a; azar = []
        for c in R.integers(h, L - 280 - h, 300):
            dd = (q + c) % L + a; x = X0[dd, j]; ok = np.isfinite(x)
            if ok.sum() >= 40: mm, ee = te(x[ok], mes[dd[ok]], nm, lag); azar.append(mm / ee)
        pool += azar; res[k] = {"compras": len(d), "ventaja_sin_costo": r2(m), "t_sin_costo": r2(m / e), "ventaja_neta": r2(m - COSTO), "t_neto": r2((m - COSTO) / e), "t_azar_p95": r2(np.percentile(azar, 95))}
    pool = np.array(pool); mejor = R.choice(pool, (5000, INTENTOS)).max(1); raya = np.percentile(mejor, 95)
    sale(nom, "suerte raya", {"t_azar_media": r2(pool.mean()), "t_azar_desvio": r2(pool.std()), "mejor_de_200_mediana": r2(np.median(mejor)), "mejor_de_200_p95": r2(raya)})
    for k, v in res.items(): v["pasa"] = bool(v["t_neto"] >= max(3.0, raya)); sale(nom, "suerte", k, v)
    return res


# ---------- 2: mezcla ----------
def cartera(M, modo, semilla):
    """Igual que probar_kelly.Mundo.cartera, y además guarda cada operación en % del capital."""
    C, R = M.P["C"], np.random.default_rng(semilla); caja, ab, V, inv, orden, ops = 1.0, {}, np.ones(M.T), np.zeros(M.T), [], []
    for t in range(M.lo, M.T):
        for j, r, i, w in orden:
            e, x, q = M.op(r, i, j); m = min(w * V[t - 1], caja)
            if m < .002 * V[t - 1]: continue
            caja -= m; ab[j] = (m / (e * (1 + K.PUNTA)), x, q, m, V[t - 1])
        for j in [j for j, a in ab.items() if a[2] == t]:
            u, x, _, m, v0 = ab.pop(j); c = u * x * (1 - K.PUNTA); caja += c; ops.append((t, (c - m) / v0))
        val = sum(a[0] * C[t, j] for j, a in ab.items()); V[t] = caja + val; inv[t] = val / V[t]
        cand = [(j, r) for r in range(len(M.reglas)) for j in M.dia[r][t]]; orden = []
        for k in R.permutation(len(cand)) if cand else ():
            j, r = cand[k]
            if len(orden) == K.MAXD: break
            if j in ab or any(j == o[0] for o in orden): continue
            w = M.peso(modo, r, t, j, 1)
            if w > 0: orden.append((j, r, t, w))
    return V[M.lo:], inv[M.lo:], np.array(ops)


def caidas(L):
    """Peor caída (%) de cada fila de log-retornos."""
    c = np.cumsum(L, 1); return (1 - np.exp((c - np.maximum(np.maximum.accumulate(c, 1), 0)).min(1))) * 100


def guia_anio(ops, dias, R, n):
    """Mezcla de operaciones sueltas: un año = tantas operaciones como las que cierran por año, sorteadas."""
    x = np.log1p(np.maximum(ops[:, 1], -.99)); k = max(5, int(round(len(x) / dias * 252))); return caidas(R.choice(x, (n, k)))


def meses_anio(lg, me, R, n, g=1.0):
    u = [lg[me == m] for m in np.unique(me)]; u = [x for x in u if len(x) >= 15]; a = max(map(len, u)); Z = np.zeros((len(u), a))
    for i, x in enumerate(u): Z[i, :len(x)] = np.log1p(g * np.expm1(x))
    return caidas(Z[R.integers(0, len(u), (n, 12))].reshape(n, -1))


def mezcla(M, modo):
    R = np.random.default_rng(20261229); fe = np.array(M.fe[M.lo:]); an = np.array([f[:4] for f in fe])[1:]; me = np.array([f[:7] for f in fe])[1:]; T = len(fe); med = T // 2; n = MEZCLAS // SORTEOS
    G, B, real, tod, sup, supm, tot, inv, Gm = [], [], [], [], 0, 0, 0, [], []
    escalas = (1, .75, .5, .35, .25, .15, .1); E = {g: [] for g in escalas}; anio_real = []
    for s in range(SORTEOS):
        V, iv, ops = cartera(M, modo, 100 + s); lg = np.diff(np.log(V)); inv.append(iv.mean()); real.append(K.caida(V) * -1); x = np.log1p(np.maximum(ops[:, 1], -.99))
        tod.append(caidas(np.array([R.permutation(x) for _ in range(n)]))); G.append(guia_anio(ops, T, R, n)); B.append(meses_anio(lg, me, R, n))
        for g in escalas: E[g].append(meses_anio(lg, me, R, n, g))
        p = ops[ops[:, 0] < M.lo + med]; lim = np.percentile(guia_anio(p, med, R, 4000), 95); limm = np.percentile(meses_anio(lg[:med], me[:med], R, 4000), 95); Gm.append((lim, limm))
        for y in np.unique(an):
            q = np.flatnonzero(an == y)
            if len(q) < 200: continue
            c = caidas(lg[q][None])[0]; anio_real.append(c)
            if q[0] >= med: tot += 1; sup += c > lim; supm += c > limm
    tod, G, B, y = np.concatenate(tod), np.concatenate(G), np.concatenate(B), np.array(anio_real); q = lambda z: [r2(np.median(z), 1), r2(np.percentile(z, 95), 1)]
    ch = {g: r2(np.mean(np.concatenate(E[g]) > 8) * 100, 1) for g in escalas}
    f = {"invertido_pct": r2(np.mean(inv) * 100, 0), "TODO_el_periodo": {"real_mediana": r2(np.median(real), 1), "real_peor": r2(np.max(real), 1), "guia_mediana_y_peor5": q(tod)},
         "UN_ANIO": {"real_mediana_y_peor5": q(y), "guia": q(G), "meses": q(B)}, "chance_un_anio_mas_de_5_y_8": {"real": [r2(np.mean(y > 5) * 100, 0), r2(np.mean(y > 8) * 100, 0)], "guia": [r2(np.mean(G > 5) * 100, 1), r2(np.mean(G > 8) * 100, 1)], "meses": [r2(np.mean(B > 5) * 100, 1), r2(np.mean(B > 8) * 100, 1)]},
         "chance_mas_de_8_segun_parte_del_monto": ch, "segunda_mitad": {"anios_por_sorteo": r2(tot / SORTEOS, 1), "limite_guia_y_meses": [r2(v, 1) for v in np.mean(Gm, 0)], "superan_guia_pct": r2(sup / max(tot, 1) * 100, 0), "superan_meses_pct": r2(supm / max(tot, 1) * 100, 0)}}
    f["guia_sirve"] = bool(sup / max(tot, 1) <= .10); sale(M.nom, "mezcla", modo, f); return f


# ---------- 3: alarma ----------
def atr_rel(P):
    C, H, L = P["C"], P["H"], P["L"]; pc = atras(C, 1)
    with np.errstate(all="ignore"): return rol(np.fmax(H - L, np.fmax(abs(H - pc), abs(L - pc))), 14, "mean") / C


def alarma(nom, P, fe, desde="0", hasta="9"):
    C, H, en = P["C"], P["H"], P[PP.OPC["entrada"]]; R = np.random.default_rng(20261229); at = atr_rel(P)
    with np.errstate(all="ignore"): G = np.log1p(np.nan_to_num(np.nanmean(np.clip(C / atras(C, 1) - 1, -.6, .6), axis=1))).cumsum()
    d, j = A.casos(P, "compra", np.searchsorted(fe, desde), np.searchsorted(fe, hasta)); ok = np.isfinite(at[d, j]) & (at[d, j] > .002); d, j = d[ok], j[ok]; a = at[d, j]
    s = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe])[d]; b = en[d + 1, j]; k = np.arange(1, HP - 1); t = d[:, None] + k; c = C[t, j[:, None]]; n = np.arange(len(d)); I = np.exp(G); B = b[:, None]
    m = np.maximum(np.maximum.accumulate(H[t, j[:, None]], 1), B); m = np.hstack([B, np.maximum(np.where(k[:-1] == 1, B, m[:, :-1]), B)])
    si = c >= B * 1.12 * .99; toco = np.hstack([np.zeros((len(d), 1), bool), np.logical_or.accumulate(si, 1)[:, :-1]]); z = np.where(si.any(1), si.argmax(1), len(k) - 1); v20 = np.maximum(B, m * .8); fin = C[d + HP, j] / b; gr = I[d + HP] / I[d + 1]
    Ds = {"8%": np.full(len(d), .08), "ATR2": np.minimum(2 * a, .5), "ATR1.5": np.minimum(1.5 * a, .5), "ATR3": np.minimum(3 * a, .5), "ATR2_5a12": np.clip(2 * a, .05, .12)}; o = {}
    for q, D in Ds.items():
        mitad = np.where(m >= B * 1.05, B + (m - B) / 2, B * (1 - D[:, None])); niv = np.where(toco, np.maximum(v20, mitad[n, z][:, None]), mitad)
        h = c <= niv; hay = h.any(1); e = d + 1 + np.where(hay, h.argmax(1), 0) + 1; p = en[e, j] / b; w = np.minimum(.25, .01 / D)
        ro = np.where(hay, p * (1 - COSTO / 100) * I[d + HP] / I[e], fin); ca = np.where(hay, p * (1 - COSTO / 200), fin); o[q] = (ro, ca, hay, w, w / w.mean() * (ro - gr), w * (ca - 1))
    y = o["8%"]; res = {}; sale(nom, "alarma", {"n": len(d), "papeles": len(set(j)), "desde": fe[d.min()], "hasta": fe[d.max()], "mantener": r2(fin.mean() * 100 - 100), "atr_mediana_pct": r2(np.median(a) * 100), "distancia_ATR2_p10_50_90": [r2(v * 100, 1) for v in np.percentile(Ds["ATR2"], [10, 50, 90])]})
    for q, (ro, ca, hay, w, x, cap) in o.items():
        res[q] = f = {"reinvierte": r2(ro.mean() * 100 - 100), "quieta": r2(ca.mean() * 100 - 100), "peor5": r2(A.peor(ro) * 100 - 100), "terminan_ganando": r2((ca > 1).mean() * 100, 1), "saltan": r2(hay.mean() * 100, 1), "monto_guia_medio_pct": r2(w.mean() * 100, 1), "peor5_en_pct_del_capital": r2(A.peor(cap) * 100),
                      "a_mismo_monto": [r2((ro - y[0]).mean() * 100), A.rango((ro - y[0]) * 100, s, R)], "b_monto_guia": [r2((x - y[4]).mean() * 100), A.rango((x - y[4]) * 100, s, R)]}
        sale(nom, "alarma", q, f)
    tr = np.digitize(a, np.percentile(a, [33.3, 66.7])); sale(nom, "alarma ATR2 contra 8% por tercio (tranquilos, medios, movidos)", [r2((o["ATR2"][0] - y[0])[tr == g].mean() * 100) for g in range(3)])
    return bool(res["ATR2"]["a_mismo_monto"][1][0] > 0 and res["ATR2"]["b_monto_guia"][1][0] > 0)


def alarma_reglas(M):
    """Las reglas de compra de la mesa en cartera (monto de hoy, riesgo 1% / distancia), cambiando la distancia de la alarma."""
    def V(x): return np.array([np.diff(np.log(cartera(x, "hoy", 100 + s)[0])) for s in range(SORTEOS)])
    h = V(M); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in M.fe[M.lo:]])[1:]; R = np.random.default_rng(20261229); D0, memo = M.D, M.memo
    sale(M.nom, "alarma_reglas", "hoy", {"anual": r2(np.median(np.expm1(h.mean(1) * 252)) * 100), "peor_caida": r2(np.median(caidas(h)), 1)})
    for m in (2, 3):
        M.memo = {}; M.D = lambda r, i, j, m=m: float(min(.5, max(.005, m * M.atr[i, j]))); x = V(M); z = (x - h).mean(0) * 25200
        sale(M.nom, "alarma_reglas", f"ATR{m}", {"anual": r2(np.median(np.expm1(x.mean(1) * 252)) * 100), "peor_caida": r2(np.median(caidas(x)), 1), "contra_hoy_por_anio": [r2(z.mean()), A.rango(z, sem, R)]})
    M.D, M.memo = D0, memo


def correr(nom, P, fe, reg, en, monto, lo, mitad=(), desde="0"):
    a = suerte(nom, P, fe, reg, en, monto, lo); M = K.Mundo(nom, P, fe, reg, en, monto, lo, mitad); b = {m: mezcla(M, m) for m in ("hoy", "sin_perdedoras")}
    alarma_reglas(M); PP.OPC.update(entrada=en, monto=monto); return a, b, alarma(nom, P, fe, desde)


def main():
    from mesa.agentes import anticipadores as AA
    from mesa.datos import gratis
    def bajar(tks, r):
        with ThreadPoolExecutor(6) as ex: return {t: v for t, v in zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), r), tks)) if len(v) > 320}
    def reglas(P, fe, r, panico):
        lados = [pd.Series(dict(gratis.yahoo(x, r)), dtype=float).reindex(fe).ffill().to_numpy() for x in ("SPY", "^VIX", "^TNX")]
        return {**{k: (S, h, 0) for k, (S, h) in CC.reglas_cazador(P).items()}, "wallstreet": (CC.regla_wallstreet(P, *lados), 60, 0), "panico": (panico, 63, 0)}
    ced = PP.universo("cedears"); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "10y")]; P, tks = PP.panel(bajar(ced, "10y"), fe); sale("CEDEARS papeles", len(tks), "ruedas", len(fe))
    a = correr("CEDEARS", P, fe, reglas(P, fe, "10y", CC.panico_gana(P, tks, fe)), "O", 0.0, CC.INI)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"}); fe = [x["fecha"] for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2002"]
    if len(fe) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    P, tks = PP.panel({t: w for t, v in bajar(otras, "max").items() if len(w := [x for x in v if x["fecha"] >= "2002"]) > 320}, fe); sale("SP500 papeles", len(tks), "ruedas", len(fe))
    b = correr("SP500", P, fe, reglas(P, fe, "max", PP.s_panico(P)), "O", 0.0, CC.INI)
    sale("VARA", {"1_suerte": {k: bool(a[0].get(k, {}).get("pasa") and b[0].get(k, {}).get("pasa")) for k in b[0]}, "2_guia_sirve": {m: a[1][m]["guia_sirve"] and b[1][m]["guia_sirve"] for m in a[1]}, "3_ATR2": [a[2], b[2]]})
    acc, merv, rp, ccl = AA.datos_arg(PP.universo("acciones"), 10); cu = pd.Series([x["fecha"] for f in acc.values() for x in f]).value_counts(); fe = sorted(cu[cu >= len(acc) * .4].index); P, tks = PP.panel(acc, fe)
    correr("ARGENTINAS", P, fe, {"rebote": (PP.s_rebote(P), 63, 0), "panico": (PP.s_panico(P), 63, 0), "anticipador_arg": (CC.anticipador_arg(acc, merv, rp, ccl, fe, tks), 20, 750)}, "C", 1e5, CC.INI, ("rebote", "panico"))


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
