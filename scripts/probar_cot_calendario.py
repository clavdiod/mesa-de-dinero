"""30/12/2026 (pedido de Clau, por un tweet de @buildalpha): cuatro reglas simples con ETFs de EE.UU. y su combinación.
SOLO PRUEBA, fuentes públicas (Yahoo y CFTC): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta. En dólares, con dividendos (Yahoo ajustado). Lo que no está invertido, en letras (^IRX).
1 BONOS: TLT solo las últimas 5 ruedas del mes.
2 ROTACION: cada semana, de SPY, QQQ, IEF y GLD, el de mayor suba de 4 semanas del índice COT de comerciales; letras si el mejor bajó más de 10 puntos.
3 FERIADOS: IWM solo las 3 ruedas previas a un feriado programado de la bolsa.
4 NASDAQ: QQQ solo con índice COT de comerciales arriba de 50 y subiendo contra 4 semanas atrás.
COMBINADA: 50% en cada una cuando está prendida; si suman más de 100%, se achican todas por igual.
Índice COT = lugar del neto de comerciales entre su mínimo y su máximo (0 a 100). El tweet no dice la ventana: principal 156 semanas; informan 26, 52 y 104.
Neto = contrato grande x5 + mini en S&P y Nasdaq. El COT es del martes y sale el viernes 15:30 (o el lunes si hubo feriado):
principal, se opera al cierre del lunes (martes si es feriado). Informa: cierre del viernes. Informes demorados por cierres del gobierno: recién cuando salieron.
COSTO: 1,2% ida y vuelta (Clau con CEDEARs). Informan 0 y 0,1%.
VARA A (cartera combinada, 1,2%): rinde más que mantener SPY y con mejor Sharpe, en todo el período y en el 30% final con costo doble.
VARA B (COT para decidir cuándo sumar SPY o QQQ): con la señal de la regla 4, las 20 ruedas siguientes menos el promedio de cualquier semana: rango 99% por semestres
sobre cero en SPY Y en QQQ, y sobre cero en el 30% final. QQQ no alcanza solo, porque ahí se eligió la regla.
Informan: años que el tweet no muestra (antes de 2005), COT corrido al azar en el tiempo, y la canasta fija de los 4 ETFs contra la rotación.
"""
import os, sys, time
from urllib.parse import quote
import numpy as np
import pandas as pd

COD = {"SPY": {"138741": 5, "13874A": 1}, "QQQ": {"209741": 5, "209742": 1}, "IEF": {"043602": 1}, "GLD": {"088691": 1}}
ROT, ACT = ["SPY", "QQQ", "IEF", "GLD"], ["SPY", "QQQ", "IEF", "GLD", "TLT", "IWM"]
# cierres no programados de la bolsa (no se podían anticipar)
SORPRESA = {"1985-09-27", "1994-04-27", "2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14", "2004-06-11", "2007-01-02", "2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09"}
# (primer informe, último informe, disponible desde): fechas prudentes, a propósito tardías
DEMORAS = [("2013-10-01", "2013-10-22", "2013-11-01"), ("2018-12-24", "2019-03-05", "2019-03-11"), ("2023-01-31", "2023-03-14", "2023-03-27"), ("2025-09-30", "2025-12-23", "2026-01-05")]
r2 = lambda x: None if x is None or not np.isfinite(x) else round(float(x), 2)
dice = lambda n, **k: print("@@", n, k, flush=True)


def yahoo(s):
    from mesa.datos import gratis
    for k in range(4):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1=-631152000&period2={int(time.time())}&interval=1d&events=div%2Csplit", headers=gratis._UA_JSON, timeout=30).json()["chart"]["result"][0]
            i = x["indicators"]; a = (i.get("adjclose") or [{}])[0].get("adjclose") or i["quote"][0]["close"]
            z = pd.Series(a, index=(pd.Timestamp("1970-01-01") + pd.to_timedelta(x["timestamp"], unit="s")).strftime("%Y-%m-%d"), dtype=float).dropna()
            return z[~z.index.duplicated(keep="last")]
        except Exception as e: print("reintento", s, type(e).__name__, flush=True); time.sleep(2 + k)
    raise SystemExit("Yahoo no dio " + s)


def cot():
    """Neto de comerciales por activo, indexado por fecha del informe."""
    import requests
    cods = [c for d in COD.values() for c in d]; f = []
    p = {"$select": "report_date_as_yyyy_mm_dd,cftc_contract_market_code,comm_positions_long_all,comm_positions_short_all", "$where": "cftc_contract_market_code in(%s)" % ",".join(f"'{c}'" for c in cods), "$limit": 50000, "$order": "report_date_as_yyyy_mm_dd"}
    r = requests.get("https://publicreporting.cftc.gov/resource/6dca-aqww.json", params=p, timeout=90); r.raise_for_status()
    d = pd.DataFrame(r.json()); d.columns = ["f", "c", "l", "s"] if list(d.columns)[0].startswith("report") else d.columns
    d["f"] = d.f.str[:10]; d["n"] = d.l.astype(float) - d.s.astype(float); P = d.pivot_table(index="f", columns="c", values="n", aggfunc="last")
    dice("COT", filas=len(d), desde={c: P[c].first_valid_index() for c in P}, hasta=P.index[-1])
    return pd.DataFrame({a: sum(P[c].fillna(0) * k for c, k in m.items()).where(P[list(m)].notna().any(axis=1)) for a, m in COD.items()})


def indice(N, v):
    out = {}
    for a in N:
        x = N[a].dropna(); lo, hi = x.rolling(v).min(), x.rolling(v).max(); out[a] = 100 * (x - lo) / (hi - lo).replace(0, np.nan)
    return pd.DataFrame(out).sort_index()


def disponible(f, dias):
    for a, b, d in DEMORAS:
        if a <= f <= b: return d
    return (pd.Timestamp(f) + pd.Timedelta(days=dias)).strftime("%Y-%m-%d")


def diario(X, cal, dias):
    """Tabla por rueda: último informe disponible al cierre de esa rueda. dias=6: cierre del lunes; 3: cierre del viernes."""
    Y = X.copy(); Y.index = [disponible(f, dias) for f in X.index]; Y = Y[~Y.index.duplicated(keep="last")].sort_index()
    return Y.reindex(sorted(set(Y.index) | set(cal))).ffill(limit=15).reindex(cal)


def feriados(cal):
    """Marca las 3 ruedas previas a cada día de semana sin bolsa que estaba programado."""
    d = set(cal); m = np.zeros(len(cal), bool); pos = np.array(cal)
    for x in pd.bdate_range(cal[0], cal[-1]).strftime("%Y-%m-%d"):
        if x not in d and x not in SORPRESA: k = np.searchsorted(pos, x); m[max(0, k - 3):k] = True
    return m


def fin_de_mes(cal, n=5):
    m = pd.Series([c[:7] for c in cal]); return (m.groupby(m).cumcount(ascending=False) < n).to_numpy()


def reglas(cal, X, dias):
    """Pesos con los que se ENTRA a cada rueda (deciden con el cierre anterior)."""
    T = len(cal); W = {k: np.zeros((T, len(ACT))) for k in ("BONOS", "ROTACION", "FERIADOS", "NASDAQ")}; j = ACT.index
    W["BONOS"][fin_de_mes(cal), j("TLT")] = 1; W["FERIADOS"][feriados(cal), j("IWM")] = 1
    I, D = diario(X, cal, dias), diario(X - X.shift(4), cal, dias)
    on = ((I.QQQ > 50) & (D.QQQ > 0)).to_numpy(); W["NASDAQ"][1:, j("QQQ")] = on[:-1]
    d = D[ROT].to_numpy(); ok = np.isfinite(d).any(axis=1); q = np.where(np.isfinite(d), d, -999)
    b = q.argmax(1); s = ok & (q.max(1) >= -10)
    for t in range(1, T):
        if s[t - 1]: W["ROTACION"][t, b[t - 1]] = 1
    return W


def juntar(W):
    S = sum(W.values()) * .5; return S / np.maximum(S.sum(1, keepdims=True), 1)


def corre(W, R, cj, costo):
    v = np.abs(np.diff(W, axis=0, prepend=np.zeros((1, W.shape[1])))).sum(1); return (1 + (W * R).sum(1) + (1 - W.sum(1)) * cj) * (1 - v * costo / 200) - 1


def ficha(x, cj):
    v = np.concatenate([[1], np.cumprod(1 + x)]); e = x - cj
    return {"anual": r2((v[-1] ** (252 / len(x)) - 1) * 100), "sharpe": r2(e.mean() / e.std() * 252 ** .5), "peor_caida": r2((v / np.maximum.accumulate(v) - 1).min() * 100)}


def rango(x, g, R, a=99):
    u, i = np.unique(g, return_inverse=True); s, c = np.bincount(i, x), np.bincount(i); k = R.integers(0, len(u), (10000, len(u)))
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [(100 - a) / 2, 100 - (100 - a) / 2])]


sems = lambda f: np.array([int(x[:4]) * 2 + (int(x[5:7]) > 6) for x in f])


def cartera(cal, R, cj, X, per, dias, nom, detalle=False):
    W = reglas(cal, X, dias); W["COMBINADA"] = juntar(W); Rp, cp = R[per], cj[per]; f = np.array(cal)[per]; spy = Rp[:, 0]; c = int(len(spy) * .7); ok = None
    for k, w in W.items():
        w = w[per]; s = {str(z): corre(w, Rp, cp, z) for z in (0, .1, 1.2, 2.4)}
        vueltas = np.abs(np.diff(w, axis=0, prepend=np.zeros((1, w.shape[1])))).sum() / 2 / (len(w) / 252)
        dice(nom, regla=k, invertido_pct=r2(w.sum(1).mean() * 100), idas_y_vueltas_por_anio=r2(vueltas), sin_costo=ficha(s["0"], cp), costo_01=ficha(s["0.1"], cp), costo_12=ficha(s["1.2"], cp))
        if detalle:
            dice(nom, regla=k, tramos_sin_costo={t: ficha(s["0"][m], cp[m]) for t, m in (("2005-2014", f < "2015"), ("2015-2019", (f >= "2015") & (f < "2020")), ("2020-", f >= "2020"))}, final_30={"sin_costo": ficha(s["0"][c:], cp[c:]), "costo_doble": ficha(s["2.4"][c:], cp[c:])}, anio_2008=r2((np.prod(1 + s["0"][(f >= "2008") & (f < "2009")]) - 1) * 100))
        if k == "COMBINADA" and detalle:
            a, b, e, g = ficha(s["1.2"], cp), ficha(spy, cp), ficha(s["2.4"][c:], cp[c:]), ficha(spy[c:], cp[c:]); ok = a["anual"] > b["anual"] and a["sharpe"] > b["sharpe"] and e["anual"] > g["anual"] and e["sharpe"] > g["sharpe"]
            dice("COSTO QUE EMPATA CON SPY", ida_y_vuelta_pct=next((r2(z) for z in np.arange(0, 3, .02) if ficha(corre(w, Rp, cp, z), cp)["anual"] <= b["anual"]), None))
    if detalle:
        fija = np.zeros((len(spy), len(ACT))); fija[:, :4] = .25; Q = R[per][:, 1]; dice(nom, SPY=ficha(spy, cp), QQQ=ficha(Q, cp), SPY_final_30=ficha(spy[c:], cp[c:]), canasta_fija_4_ETFs=ficha((fija * Rp).sum(1), cp), SPY_tramos={t: ficha(spy[m], cp[m]) for t, m in (("2005-2014", f < "2015"), ("2015-2019", (f >= "2015") & (f < "2020")), ("2020-", f >= "2020"))})
        dice(nom, empieza=f[0], termina=f[-1], tramo_final_desde=f[c])
    return ok


def azar(cal, R, cj, X, per, n=int(os.environ.get("N_AZAR", 1000))):
    """El mismo COT corrido en el tiempo (al menos un año): ¿cuántas veces el azar iguala el Sharpe?"""
    G = np.random.default_rng(20261230); D = lambda Z: {k: ficha(corre(w[per], R[per], cj[per], 0), cj[per])["sharpe"] for k, w in reglas(cal, Z, 6).items() if k in ("ROTACION", "NASDAQ")}
    Y = X[X.index >= "2004-10"]; real = D(Y); L = []
    for s in G.integers(52, len(Y) - 52, n): L.append(D(pd.DataFrame(np.roll(Y.to_numpy(), s, axis=0), Y.index, Y.columns)))
    for k in real: v = np.array([x[k] for x in L]); dice("AZAR", regla=k, sharpe_real=real[k], sharpe_azar_tipico=r2(np.median(v)), azar_iguala_o_supera_pct=r2((v >= real[k]).mean() * 100))


def evento(nom, s, marca, desde, hasta="9999"):
    """Rendimiento diario adentro contra afuera, por semestres."""
    cal = np.array(s.index); x = np.concatenate([[0], np.diff(s.to_numpy()) / s.to_numpy()[:-1]]) * 100; m = marca(list(cal)); p = (cal >= desde) & (cal <= hasta); p[0] = False
    if (m & p).sum() < 60: dice(nom, pocos=True); return
    G = np.random.default_rng(20261230); a = x[m & p]; b = x[~m & p]; dice(nom, desde=str(cal[p][0]), hasta=str(cal[p][-1]), ruedas_adentro=len(a), por_rueda_adentro=round(a.mean(), 3), por_rueda_afuera=round(b.mean(), 3), ventaja_por_rueda=r2(a.mean() - b.mean()), rango99=rango(a - b.mean(), sems(cal[m & p]), G))


def filtro(nom, s, x, h=20, desde="1990", hasta="9999", cond=None):
    """VARA B. Una observación por informe, comprando al cierre del día en que se puede (lunes)."""
    cal = np.array(s.index); c = s.to_numpy(); x = x.dropna(); d = x - x.shift(4); F = []
    for f in x.index[4:]:
        if disponible(f, 6) < cal[0]: continue  # el ETF todavía no existía (corregido tras la 1ª corrida: antes contaba el primer día muchas veces)
        k = np.searchsorted(cal, disponible(f, 6))
        if k + h < len(cal) and desde <= cal[k] <= hasta: F.append((cal[k], (c[k + h] / c[k] - 1) * 100, x[f], d[f]))
    if len(F) < 100: dice(nom, pocos=len(F)); return False
    f = np.array([z[0] for z in F]); r, i, dd = np.array([z[1:] for z in F]).T; on = (cond or (lambda i, d: (i > 50) & (d > 0)))(i, dd); q = int(len(r) * .7); G = np.random.default_rng(20261230)
    if on.sum() < 30 or on[q:].sum() < 8: dice(nom, pocas_señales=int(on.sum())); return False
    e = r[on] - r.mean(); a = rango(e, sems(f[on]), G); fin = r[q:][on[q:]].mean() - r[q:].mean()
    dice(nom, ruedas=h, desde=str(f[0]), semanas=len(r), con_señal=int(on.sum()), gana_con_señal=r2(r[on].mean()), gana_cualquier_semana=r2(r.mean()), ventaja=r2(e.mean()), rango99=a, final_30_ventaja=r2(fin), final_desde=str(f[q]), sube_con_señal_pct=r2((r[on] > 0).mean() * 100), sube_cualquiera_pct=r2((r > 0).mean() * 100))
    return bool(a[0] > 0 and fin > 0)


def main():
    P = {s: yahoo(s) for s in ACT}; irx = yahoo("^IRX"); N = cot(); cal = [d for d in P["SPY"].index if d >= "2003"]
    ext = cal + [d for d in ("2026-12-30", "2026-12-31", "2027-01-04") if d > cal[-1]]  # para saber que falta poco para fin de mes y feriado
    C = pd.DataFrame(P).reindex(ext).ffill()[ACT].to_numpy(); R = np.nan_to_num(np.vstack([np.zeros(len(ACT)), C[1:] / C[:-1] - 1])); cj = irx.reindex(ext).ffill().fillna(0).to_numpy() / 25200
    per = np.array([("2005" <= d <= cal[-1]) for d in ext]); X = indice(N, 156)
    A = cartera(ext, R, cj, X, per, 6, "PRINCIPAL", True)
    cartera(ext, R, cj, X, per, 3, "CIERRE_DEL_VIERNES")
    for v in (26, 52, 104): cartera(ext, R, cj, indice(N, v), per, 6, f"VENTANA_{v}")
    azar(ext, R, cj, X, per)
    rut, gs, vus = yahoo("^RUT"), yahoo("^GSPC"), yahoo("VUSTX")
    evento("FERIADOS IWM", P["IWM"], feriados, "2005"); evento("FERIADOS IWM desde 2015", P["IWM"], feriados, "2015"); evento("FERIADOS RUSSELL antes de 2005", rut, feriados, "1987", "2004-12-31")
    evento("FERIADOS SPY", P["SPY"], feriados, "2005"); evento("FERIADOS SP500 1953-2004", gs, feriados, "1953", "2004-12-31")
    evento("FIN DE MES TLT", P["TLT"], fin_de_mes, "2005"); evento("FIN DE MES TLT desde 2015", P["TLT"], fin_de_mes, "2015"); evento("FIN DE MES VUSTX antes de 2005", vus, fin_de_mes, "1986", "2004-12-31")
    B = {a: filtro("FILTRO " + a, P[a], X[a]) for a in ROT}
    for a in ("SPY", "QQQ"):
        filtro(f"FILTRO {a} 60 ruedas", P[a], X[a], 60); filtro(f"FILTRO {a} antes de 2005", P[a], X[a], hasta="2004-12-31"); filtro(f"FILTRO {a} comerciales vendiendo", P[a], X[a], cond=lambda i, d: (i < 50) & (d < 0))
        for v in (26, 52, 104): filtro(f"FILTRO {a} ventana {v}", P[a], indice(N, v)[a])
    I, D = X.ffill().iloc[-1], (X - X.shift(4)).ffill().iloc[-1]; dice("HOY", informe=X.index[-1], indice={a: r2(I[a]) for a in ROT}, cambio_4_semanas={a: r2(D[a]) for a in ROT})
    dice("VARA", A_cartera=A, B_filtro=B, B_pasa=B["SPY"] and B["QQQ"])


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
