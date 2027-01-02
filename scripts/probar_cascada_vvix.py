"""2/1/2027 (Clau, tweet de @julie_wade con siete estudios de volatilidad). SOLO PRUEBA. NO mezclar en main. Yahoo, data912, listas de Wikipedia: sin IOL, sin IA, sin la base de la mesa.
Dos ideas que no estaban en la memoria. Definido ANTES de mirar resultados; no se ajusta. Entre corchetes, lo que el tweet no dice y se completó.

A) CASCADA: después de un golpe vienen otros; esperar 3 ruedas seguidas sin golpe antes de comprar.
  GOLPE = baja del día de [2 desvíos o más, con el desvío de las 250 ruedas anteriores]. Cada cascada empieza en un golpe sin otros en las 3 ruedas previas.
  Describe: chance de otro golpe en 3 ruedas después del 1º, 2º, 3º y 4º, contra cualquier día; cuánto se mueven los días del medio.
  REGLA: comprar enseguida (rueda siguiente al primer golpe) contra comprar después de 3 ruedas sin golpe. Se compara el precio pagado: la comisión es la misma.
  VARA A1 (mercado): esperar consigue un precio más bajo, con rango 99% (por cascada, en bloques de año) bajo cero, en S&P 500 1928-1999 Y desde 2000. Informan: otros índices y ADR argentinos.
  VARA A2 (papel por papel): golpe del propio papel; precio de esperar contra el de comprar ya, descontando lo que hizo el grupo (la plata espera en el grupo), rango 99% por semestres bajo cero,
    en CEDEARs desde 12/2016 Y S&P 500 fuera de CEDEARs desde 2002. Informan: S&P 400 y argentinas (dólares CCL, US$ 100.000 por día).
B) VVIX: con miedo alto (VIX en el 20% más alto de sus 250 ruedas), si el VVIX también está en su 20% más alto es "confusión"; si no, "convicción".
  VARA B1 (freno): comprar el grupo en confusión rinde menos a 20 ruedas que los demás días, diferencia con rango 99% (por semestres) bajo cero, en CEDEARs desde 12/2016 Y S&P fuera de CEDEARs desde 2007.
  B2 (lo que dice el estudio): confusión contra convicción: cuánto avanza el SPY derecho en las 20 ruedas siguientes (neto sobre lo caminado), cuántas compras tocan una alarma de 8%, y qué rinde.
  Informan: 5 y 60 ruedas, y argentinas.
Testigo: un mercado inventado sin memoria no tiene que pasar. Límite: los papeles son los que hoy existen."""
import json, os, sys, time
from datetime import datetime, timezone
from urllib.parse import quote

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_alarmas as A
import probar_permutacion as PP
from probar_permutacion import atras, rol
from probar_retroceso_sano import lista

r2 = A.r2
dice = lambda nom, o: print("@@", nom, json.dumps(o, ensure_ascii=False), flush=True)


def golpes(C):
    """Con datos hasta el cierre: el desvío es el de las 250 ruedas anteriores."""
    with np.errstate(all="ignore"): r = C / atras(C, 1) - 1; return r <= -2 * atras(rol(r, 250, "std"), 1)


def cascadas(g):
    """[(primer golpe, rueda en que se cumplen 3 sin golpe, [golpes])] de un papel."""
    out, t, T = [], 0, len(g); ix = np.flatnonzero(g); k = 0
    while k < len(ix):
        xs = [ix[k]]; k += 1
        while k < len(ix) and ix[k] - xs[-1] <= 3: xs.append(ix[k]); k += 1
        if xs[-1] + 3 < T: out.append((xs[0], xs[-1] + 3, xs))
    return out


def rango(x, blo, R, n=4000, p=99):
    u, inv = np.unique(blo, return_inverse=True); s, c = np.bincount(inv, x), np.bincount(inv); k = R.integers(0, len(u), (n, len(u))); q = (100 - p) / 2
    return [r2(v) for v in np.percentile(s[k].sum(1) / c[k].sum(1), [q, 100 - q])]


def dif(x, m1, m2, blo, R, n=4000):
    """Promedio de x en m1 menos en m2, con bloques."""
    u, inv = np.unique(blo, return_inverse=True); ok = np.isfinite(x); z = np.where(ok, x, 0.); b = [np.bincount(inv, w, len(u)) for w in (z * (m1 & ok), (m1 & ok) * 1., z * (m2 & ok), (m2 & ok) * 1.)]; k = R.integers(0, len(u), (n, len(u)))
    with np.errstate(all="ignore"): v = b[0][k].sum(1) / b[1][k].sum(1) - b[2][k].sum(1) / b[3][k].sum(1)
    return [r2(b[0].sum() / b[1].sum() - b[2].sum() / b[3].sum()), [r2(q) for q in np.nanpercentile(v, [.5, 99.5])]]


def mercado(nom, c, fe, desde="0", hasta="9"):
    """Una serie. Compra al cierre de la rueda siguiente (las aperturas viejas de los índices no sirven)."""
    c = np.array(c, float); g = golpes(c[:, None])[:, 0]; r = np.r_[np.nan, c[1:] / c[:-1] - 1] * 100; R = np.random.default_rng(20270102); a, z = np.searchsorted(fe, desde), np.searchsorted(fe, hasta); T = len(c)
    prox = np.array([g[t + 1:t + 4].any() for t in range(T)]); v = [x for x in cascadas(g) if a <= x[0] < z and x[1] + 1 < T and x[0] > 251]
    if len(v) < 20: dice(nom, {"cascadas": len(v)}); return {"pasa": False}
    et = {i: [prox[x[2][i - 1]] for x in v if len(x[2]) >= i] for i in (1, 2, 3, 4)}; medio = [r[t] for x in v if len(x[2]) > 1 for t in range(x[2][0], x[2][-1]) if not g[t]]
    d = np.array([(c[x[1] + 1] / c[x[0] + 1] - 1) * 100 for x in v]); an = np.array([int(fe[x[0]][:4]) for x in v]); largo = np.array([len(x[2]) for x in v]); dia = np.arange(T); m = (dia >= max(a, 252)) & (dia < z)
    hoy = [(c[min(x[0] + 61, T - 1)] / c[x[0] + 1] - 1) * 100 for x in v if x[0] + 61 < T]; esp = [(c[x[0] + 61] / c[x[1] + 1] - 1) * 100 for x in v if x[0] + 61 < T and x[1] < x[0] + 60]
    o = {"desde": fe[max(a, 252)], "cascadas": len(v), "otro_golpe_en_3_pct": {"cualquier_dia": r2(prox[m].mean() * 100), **{f"tras_{i}": [r2(np.mean(q) * 100), len(q)] for i, q in et.items() if q}}, "dias_del_medio": {"n": len(medio), "promedio": r2(np.mean(medio)) if medio else None, "tamano_medio": r2(np.mean(np.abs(medio))) if medio else None, "tamano_normal": r2(np.nanmean(np.abs(r[m])))},
         "precio_de_esperar_pct": [r2(d.mean()), rango(d, an, R)], "mediana": r2(np.median(d)), "consigue_mejor_precio_pct": r2((d < 0).mean() * 100), "si_fue_un_solo_golpe": [int((largo == 1).sum()), r2(d[largo == 1].mean())], "si_hubo_mas": [int((largo > 1).sum()), r2(d[largo > 1].mean()) if (largo > 1).any() else None], "hasta_60_ruedas": {"comprando_ya": r2(np.mean(hoy)), "esperando": r2(np.mean(esp))}}
    o["pasa"] = bool(o["precio_de_esperar_pct"][1][1] < 0); dice(nom, o); return o


def papeles(nom, P, fe, desde="0"):
    C = P["C"]; X = P[PP.OPC["entrada"]]; T, N = C.shape; op = np.isfinite(PP.futuro(P, 2)); g = golpes(C) & (P["V"] > 0); a = max(260, int(np.searchsorted(fe, desde))); R = np.random.default_rng(20270102)
    with np.errstate(all="ignore"): I = np.exp(np.log1p(np.nan_to_num(np.nanmean(np.clip(X / atras(X, 1) - 1, -.6, .6), axis=1))).cumsum())
    w = [(t, j, (X[f + 1, j] / X[t + 1, j] - 1) * 100, (I[f + 1] / I[t + 1] - 1) * 100, len(xs)) for j in range(N) for t, f, xs in cascadas(g[:, j]) if t >= a and f + 1 < T and op[t, j] and op[f, j]]
    if len(w) < 100: dice(nom, {"cascadas": len(w)}); return {"pasa": False}
    t, _, d, i, n = (np.array(q) for q in zip(*w)); sem = np.array([int(fe[q][:4]) * 2 + (int(fe[q][5:7]) > 6) for q in t]); x = d - i
    o = {"papeles": N, "cascadas": len(w), "precio_de_esperar_pct": [r2(d.mean()), rango(d, sem, R)], "consigue_mejor_precio_pct": r2((d < 0).mean() * 100), "descontando_el_grupo": [r2(x.mean()), rango(x, sem, R)], "un_golpe": [int((n == 1).sum()), r2(x[n == 1].mean())], "dos_o_mas": [int((n > 1).sum()), r2(x[n > 1].mean())]}
    o["pasa"] = bool(o["descontando_el_grupo"][1][1] < 0); dice(nom, o); return o


def miedo(vix, vvix, fe):
    """(miedo alto con VVIX alto, miedo alto con VVIX tranquilo), con datos hasta ese cierre."""
    f = lambda d: pd.Series(d).reindex(sorted(set(d) | set(fe))).ffill(limit=3).reindex(fe); alto = lambda s: (s.rolling(250, min_periods=200).rank(pct=True) >= .8).to_numpy(); v, w = f(vix), f(vvix); ok = w.rolling(250, min_periods=200).count().ge(200).to_numpy()
    return alto(v) & alto(w) & ok, alto(v) & ~alto(w) & ok, ok


def vvix_prueba(nom, P, fe, E, desde="0"):
    conf, conv, ok = E; C = P["C"]; T = len(C); a = max(260, int(np.searchsorted(fe, desde))); ok = ok & (np.arange(T) >= a); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); R = np.random.default_rng(20270102); X = P[PP.OPC["entrada"]]
    o = {"dias": {"confusion": int((conf & ok).sum()), "conviccion": int((conv & ok).sum()), "total": int(ok.sum())}}
    with np.errstate(all="ignore"):
        mn = np.full(C.shape, np.nan); mn[:T - 21] = np.lib.stride_tricks.sliding_window_view(C, 20, axis=0)[1:T - 20].min(-1) / X[1:T - 20] - 1; toca = np.nanmean(np.where(np.isfinite(mn) & np.isfinite(PP.futuro(P, 20)), (mn <= -.08) * 100., np.nan), axis=1)
        for h in (20, 5, 60):
            f = np.nanmean(PP.futuro(P, h), axis=1); q = lambda m: r2(np.nanmean(f[m & ok])); o[h] = {"confusion": q(conf), "conviccion": q(conv), "resto": q(~conf & ~conv), "confusion_menos_los_demas": dif(f, conf & ok, ~conf & ok, sem, R), "confusion_menos_conviccion": dif(f, conf & ok, conv & ok, sem, R)}
    o["tocan_alarma_de_8_en_20"] = {"confusion": r2(np.nanmean(toca[conf & ok])), "conviccion": r2(np.nanmean(toca[conv & ok])), "resto": r2(np.nanmean(toca[~conf & ~conv & ok])), "confusion_menos_conviccion": dif(toca, conf & ok, conv & ok, sem, R)}
    o["pasa"] = bool(o[20]["confusion_menos_los_demas"][1][1] < 0); dice(nom, o); return o


def derecho(c, E, fe):
    """Neto sobre lo caminado en 20 ruedas del SPY: cerca de 0 es serrucho, 1 es derecho."""
    conf, conv, ok = E; c = np.array(c, float); l = np.log(c); T = len(c); p = np.r_[0, np.abs(np.diff(l)).cumsum()]; e = np.full(T, np.nan); e[:-20] = np.abs(l[20:] - l[:-20]) / (p[20:] - p[:-20]); sem = np.array([int(f[:4]) * 2 + (int(f[5:7]) > 6) for f in fe]); R = np.random.default_rng(1)
    dice("SPY DERECHO O SERRUCHO", {k: r2(np.nanmean(e[m & ok])) for k, m in (("confusion", conf), ("conviccion", conv), ("resto", ~conf & ~conv))} | {"confusion_menos_conviccion": dif(e, conf & ok, conv & ok, sem, R), "desde": fe[int(np.argmax(ok))]})


def largo(s, p1=-1500000000):
    from mesa.datos import gratis
    for _ in range(3):
        try:
            x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?period1={p1}&period2={int(time.time())}&interval=1d", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]; q = x["indicators"]["quote"][0]["close"]
            return {datetime.fromtimestamp(t, timezone.utc).date().isoformat(): v for t, v in zip(x["timestamp"], q) if v}
        except Exception as ex: print(s, type(ex).__name__, str(ex)[:80]); time.sleep(3)
    return {}


def main():
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    sp = largo("^GSPC"); fe = sorted(sp); c = [sp[f] for f in fe]; A1 = [mercado("MERCADO S&P 1928-1999", c, fe, hasta="2000"), mercado("MERCADO S&P DESDE 2000", c, fe, desde="2000")]
    for s in ("^IXIC", "^GDAXI", "^FTSE", "^N225", "^HSI", "^BVSP"):
        x = largo(s)
        if len(x) > 1000: mercado("MERCADO " + s, [x[f] for f in sorted(x)], sorted(x))
    ad = pd.DataFrame({s: pd.Series(largo(s, 946684800)) for s in ("GGAL", "YPF", "BMA", "BBAR", "PAM", "TGS", "TEO", "CRESY", "IRS", "EDN", "CEPU", "LOMA", "SUPV")}).sort_index(); m = (1 + ad.pct_change(fill_method=None).clip(-.5, .5).mean(axis=1, skipna=True).fillna(0)).cumprod(); mercado("MERCADO ADR ARGENTINOS", m.to_list(), list(m.index))
    PP.OPC.update(entrada="O", monto=0.0); w = "https://en.wikipedia.org/wiki/List_of_S%26P_{}_companies"; ced, g5, g4 = PP.universo("cedears"), lista(w.format(500)), lista(w.format(400)); spy = [x for x in gratis.yahoo_ohlcv("SPY", "max") if x["fecha"] >= "2001"]; cal = [x["fecha"] for x in spy]
    if len(cal) < 5000: raise SystemExit("Yahoo no dio velas diarias largas")
    def pan(g): return PP.panel({t: x for t, v in A.bajar(sorted(g), "max").items() if len(x := [q for q in v if q["fecha"] >= "2001"]) > 320}, cal)[0]
    vix, vv = largo("^VIX", 946684800), largo("^VVIX", 946684800); print("@@ VVIX desde", min(vv), len(vv)); E = miedo(vix, vv, cal); derecho([x["c"] for x in spy], E, cal)
    A2, B1 = [], []
    for nom, u, d in (("CEDEARS", ced, "2016-12-27"), ("S&P 500", set(g5) - set(ced) - {"BRK.B", "GOOG"}, "0"), ("S&P 400", set(g4) - set(g5) - set(ced), "0")):
        P = pan(u); A2.append(papeles("PAPELES " + nom, P, cal, d)); B1.append(vvix_prueba("VVIX " + nom, P, cal, E, d))
    print("@@ VARA", {"A1 mercado [1928-1999, desde 2000]": [x["pasa"] for x in A1], "A2 papeles [CEDEARs, S&P, S&P 400 informa]": [x["pasa"] for x in A2], "B1 VVIX [CEDEARs, S&P, S&P 400 informa]": [x["pasa"] for x in B1]}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index); P, _ = PP.panel(acc, fa); PP.OPC.update(entrada="C", monto=1e5); papeles("PAPELES ARGENTINAS", P, fa); vvix_prueba("VVIX ARGENTINAS", P, fa, miedo(vix, vv, fa))


def inventado():
    g = np.zeros(40, bool); g[[5, 7, 10, 20, 24]] = True; x = cascadas(g); print(x); assert [(a, b, len(c)) for a, b, c in x] == [(5, 13, 3), (20, 23, 1), (24, 27, 1)]
    R = np.random.default_rng(5); T, N = 5500, 150; m = R.normal(.0004, .011, (T, 1)); C = 50 * np.exp((m + R.normal(0, 1, (T, N)) * np.linspace(.01, .03, N)).cumsum(0)); O = np.vstack([C[:1], C[:-1]]); P = {"O": O, "H": np.maximum(O, C), "L": np.minimum(O, C), "C": C, "V": np.ones((T, N))}; fe = [str(q)[:10] for q in pd.bdate_range("2003-01-01", periods=T)]
    Q = C.copy(); Q[3001:] *= 2; assert (golpes(C)[:3001] == golpes(Q)[:3001]).all(); print("no mira el futuro: ok"); mercado("INVENTADO", 50 * np.exp(m.cumsum()), fe); papeles("INVENTADO", P, fe)
    v = pd.Series(15 + 5 * np.sin(np.arange(T) / 30) + R.normal(0, 2, T), fe); w = pd.Series(90 + R.normal(0, 8, T), fe); E = miedo(v.to_dict(), w.to_dict(), fe); vvix_prueba("INVENTADO VVIX", P, fe, E); derecho(C[:, 0], E, fe)


if __name__ == "__main__":
    t0 = time.time(); inventado() if "--inventado" in sys.argv else main(); print("segundos", round(time.time() - t0))
