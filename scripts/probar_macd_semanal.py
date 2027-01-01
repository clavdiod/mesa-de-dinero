"""01/01/2027 (Clau, a partir de un tweet de @MelissaPouosgp): las cuatro láminas del MACD semanal (12, 26, 9). SOLO PRUEBA, fuentes públicas,
sin IOL, IA, secretos ni base de la mesa. NO mezclar en main. Definido ANTES de mirar resultados.

Semana cerrada: la señal sale en la última rueda de la semana y se compra en la rueda siguiente (CEDEARs y S&P a la apertura, argentinas al cierre).
COMPRA: sobre_cero (pasa de abajo a arriba de cero) · cruce_alcista (MACD pasa arriba de su señal) · cruce_alcista_bajo_cero (como el círculo de la lámina) ·
  rojo_se_achica (histograma negativo que sube dos semanas seguidas) · estar_sobre_cero (estado).
VENTA (sirve si después rinde MENOS que el grupo): bajo_cero · cruce_bajista · divergencia_bajista (máximo de cierre de 26 semanas con un MACD al menos 10% más bajo
  que el mayor MACD de las 26 semanas anteriores, que era positivo) · divergencia_y_cruce (la divergencia en las últimas 8 semanas y ahora cruce bajista) · estar_bajo_cero.
Plazos: 20 y 60 ruedas. Ventaja = rendimiento menos el promedio del grupo en los mismos días. Comisión 1,2%. t por trimestres. Una compra por papel a la vez.
VARA compra: a un mismo plazo, ventaja CON comisión mayor a 0 con t >= 2 en CEDEARs Y en S&P 500 fuera de CEDEARs, y positiva en las dos mitades de ambos.
VARA venta: a un mismo plazo, ventaja SIN comisión de -0,5 o menos con t <= -2 en los dos, y negativa en las dos mitades. Argentinas: informa (menos papeles y años).
Testigos: azar (no pasa) y tramposa (sabe las 20 ruedas siguientes: pasa).
LECTURA DE HOY: la mesa dice que en argentinas el MACD DIARIO positivo (arriba de su señal) rindió +2,2% a un mes contra +0,2%. Se repite, y se mide además el mismo
  día entre papeles (para separar elegir papel de elegir momento), con t por trimestres y por mitades. VARA: la diferencia del mismo día es mayor a 0 con t >= 2.
Límites: solo empresas que hoy existen (en S&P y CEDEARs eso infla todo, también al grupo); sin dividendos ni alarmas.
"""
import io, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esceptico as E
import probar_permutacion as PP
from esceptico import p


def velas_desde(sym, desde=int(datetime(2002, 1, 1, tzinfo=timezone.utc).timestamp())):
    j = E.baja_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={desde}&period2={int(time.time())}&interval=1d")
    try: r = j["chart"]["result"][0]; q = r["indicators"]["quote"][0]; r["timestamp"]
    except Exception: return None
    df = pd.DataFrame({k: pd.to_numeric(pd.Series(q[k]), errors="coerce") for k in ("open", "high", "low", "close", "volume")})
    df.index = [datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d") for t in r["timestamp"]]
    df = df[df["close"] > 0]; df = df[~df.index.duplicated(keep="last")]; df["volume"] = df["volume"].fillna(0)
    for k in ("open", "high", "low"): df[k] = df[k].where(df[k] > 0, df["close"])
    return df.astype(float)


def macd(C):
    e = lambda x, n: x.ewm(span=n, adjust=False, min_periods=n).mean()
    m = e(C, 12) - e(C, 26); s = m.ewm(span=9, adjust=False, min_periods=9).mean(); return m, s, m - s


def reglas(C, cal):
    """Señales semanales puestas en la última rueda de cada semana. La última semana, si no cerró, no se usa."""
    sem = pd.Series([date.fromisoformat(f).isocalendar()[:2] for f in cal]); fin = np.flatnonzero((sem != sem.shift(-1)).to_numpy())[:-1]
    W = C.iloc[fin]; m, s, h = macd(W); a = lambda x: x.shift(1)
    div = (W >= W.rolling(26).max()) & (a(m).rolling(26).max() > 0) & (m < .9 * a(m).rolling(26).max()); cb = (h < 0) & (a(h) >= 0)
    R = {"sobre_cero": (m > 0) & (a(m) <= 0), "cruce_alcista": (h > 0) & (a(h) <= 0), "cruce_alcista_bajo_cero": (h > 0) & (a(h) <= 0) & (m < 0),
         "rojo_se_achica": (h < 0) & (h > a(h)) & (a(h) > h.shift(2)) & ~((a(h) > h.shift(2)) & (h.shift(2) > h.shift(3)) & (a(h) < 0)), "estar_sobre_cero": m > 0,
         "bajo_cero": (m < 0) & (a(m) >= 0), "cruce_bajista": cb, "divergencia_bajista": div, "divergencia_y_cruce": cb & (div.astype(float).rolling(8, min_periods=1).max() > 0), "estar_bajo_cero": m < 0}
    listo = s.notna() & a(s).notna()
    return {k: (x & listo).reindex(C.index).fillna(False).astype(bool) for k, x in R.items()}


VENTA = {"bajo_cero", "cruce_bajista", "divergencia_bajista", "divergencia_y_cruce", "estar_bajo_cero"}


def medir(g, k, M, S, h):
    R = M.ret(h); co = E.compras(S, R, h, 200)
    if len(co) < 30: p("@@", grupo=g, regla=k, plazo=h, n=len(co), sin="pocas"); return None
    d, _, x = (np.array(z) for z in zip(*co)); f = [M.cal[i] for i in d]; gr = R.mean(axis=1).to_numpy()[d]; ex = x - gr; mit = d < np.median(d)
    z = ex if k in VENTA else ex - E.CI; r = dict(n=len(x), rinde=round(float(x.mean()), 2), grupo_rinde=round(float(gr.mean()), 2), ventaja_sin=round(float(ex.mean()), 2), ventaja_con=round(float(ex.mean() - E.CI), 2),
        suben=round(float((x > 0).mean() * 100)), t_sin=E.t_trim(ex, f)[0], t_con=E.t_trim(ex - E.CI, f)[0], mitades=[round(float(z[q].mean()), 2) for q in (mit, ~mit)])
    r["pasa"] = bool(r["ventaja_sin"] <= -.5 and r["t_sin"] <= -2 and max(r["mitades"]) < 0) if k in VENTA else bool(r["ventaja_con"] > 0 and r["t_con"] >= 2 and min(r["mitades"]) > 0)
    p("@@", grupo=g, regla=k, lado="venta" if k in VENTA else "compra", plazo=h, **r); return r["pasa"]


def diario(g, M):
    """La lectura que usa la mesa: MACD diario arriba de su señal."""
    _, s, h = macd(M.C); R = M.ret(20); ok = R.notna() & s.notna(); ok.iloc[:200] = False; pos, neg = R.where(ok & (h > 0)), R.where(ok & (h < 0))
    dif = (pos.mean(axis=1) - neg.mean(axis=1)).where((pos.notna().sum(axis=1) >= 3) & (neg.notna().sum(axis=1) >= 3)).dropna(); med = dif.index[len(dif) // 2]; m = lambda x: round(float(np.nanmean(x.to_numpy())), 2)
    cr = {"cruza_arriba": (h > 0) & (h.shift(1) <= 0), "cruza_abajo": (h < 0) & (h.shift(1) >= 0)}; gr = R.where(ok).mean(axis=1)
    t = E.t_trim(dif.to_numpy(), list(dif.index))[0]
    anio = {y: round(float(v.mean()), 2) for y, v in dif.groupby([f[:4] for f in dif.index])}
    p("@D", grupo=g, positivo=m(pos), negativo=m(neg), cualquiera=m(R.where(ok)), mismo_dia=round(float(dif.mean()), 2), t=t, mitades=[round(float(dif[dif.index < med].mean()), 2), round(float(dif[dif.index >= med].mean()), 2)], por_anio=anio,
      cruces={k: {"n": int((x & ok).sum().sum()), "rinde": m(R.where(x & ok)), "contra_grupo": m(R.where(x & ok).sub(gr, axis=0))} for k, x in cr.items()}, pasa=bool(dif.mean() > 0 and (t or 0) >= 2))


def correr(g, D, cal, entrada, monto):
    M = E.Mercado(D, cal, entrada, monto); S = reglas(M.C.where(pd.DataFrame({t: D[t]["close"] for t in M.tks}).reindex(cal).bfill().notna()), cal); sem = S["estar_sobre_cero"] | S["estar_bajo_cero"]
    p("@I", grupo=g, papeles=len(D), desde=cal[0], hasta=cal[-1]); RNG = np.random.default_rng(7); fut = M.ret(20)
    S["testigo_azar"] = sem & (RNG.random(sem.shape) < .05); S["testigo_tramposa"] = sem & (fut.rank(axis=1, pct=True) > .7); r = {}
    for k, x in S.items():
        for h in (20, 60): r[k, h] = medir(g, k, M, x, h)
    diario(g, M); return r


def main():
    ced = PP.universo("cedears"); ht = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", headers=E.UA, timeout=40).text
    sp = [str(x).strip().upper() for x in next(t for t in pd.read_html(io.StringIO(ht)) if "Symbol" in t.columns and len(t) > 300)["Symbol"]]; sp = sorted(set(sp) - set(ced) - {"BRK.B", "GOOG"}); res = {}
    spy = velas_desde("SPY"); cal = list(spy.index); c10 = [f for f in cal if f >= "2016-12-01"]
    for g, tks, ca in (("cedears", ced, c10), ("sp500", sp, cal)):
        with ThreadPoolExecutor(6) as ex: D = dict(zip(tks, ex.map(lambda t: velas_desde(t.replace(".", "-")), tks)))
        D = {t: E.sin_rotos(v[v.index >= ca[0]]) for t, v in D.items() if v is not None}; res[g] = correr(g, {t: v for t, v in D.items() if len(v) > 320}, ca, "open", 0)
    B = {t: E.sin_rotos(v) for t, v in E.varias(PP.universo("acciones"), ".BA").items()}
    cs = pd.Series({x["fecha"]: float(x["venta"]) for x in E.baja_json("https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui") if x.get("venta")}).sort_index(); D = {}
    for t, v in B.items():
        k = cs.reindex(cs.index.union(v.index)).ffill().reindex(v.index); x = v.copy()
        for q in ("open", "high", "low", "close"): x[q] = v[q] / k
        x = x[k.notna()]
        if len(x) > 320: D[t] = x
    cu = pd.Series([f for v in D.values() for f in v.index]).value_counts(); res["argentinas"] = correr("argentinas", D, sorted(cu[cu >= .4 * len(D)].index), "close", 1e5)
    p("@VARA", pasan=[f"{k} a {h}" for (k, h), x in res["cedears"].items() if x and res["sp500"].get((k, h))])


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
