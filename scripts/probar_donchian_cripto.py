"""30/12/2026 (Clau, por un tweet de @MrRakun35): canal de Donchian en Bitcoin y Ethereum, versión diaria, contra comprar y mantener.
SOLO PRUEBA, fuente pública (Yahoo): sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados; no se ajusta.
Regla: compra si cierra arriba del máximo de las N ruedas previas y la media exponencial de 20 está arriba de la de 50; vende si cierra debajo del mínimo de
  las N previas. N = 20, 30, 40 y 50 (las del tweet), un cuarto de la plata en cada una: así no se elige la mejor mirando el pasado.
Solo compra, sin deuda. Solo días en que abre Nueva York (se operaría con los CEDEARs IBIT y ETHA); los máximos y mínimos incluyen el fin de semana.
  Se decide al cierre y se opera al cierre siguiente. 0,6% por lado; "doble" = 1,2%. La plata afuera queda al 0%.
Exámenes: BTC (Yahoo desde 9/2014) y ETH (desde 11/2017), toda la historia.
  GANA  = con costo doble rinde más por año que mantener, Y las fechas al azar rinden igual o más 5 de cada 100 veces o menos, en los dos.
   (Lo del azar se agregó con datos inventados, antes de la corrida real: sin eso, una serie sin tendencia daba GANA 15 de cada 100 veces.)
  CUIDA = con costo normal la peor caída baja un cuarto o más y cuesta 1 punto por año o menos, en los dos.
Informan: cada N sola; con objetivo de 4 veces el riesgo (R = compra menos mínimo de N); sin el filtro; antes y desde 2020; tener siempre la misma parte invertida
  ("misma_parte": la fracción promedio que la regla estuvo comprada, sin costo); azar = las mismas compras y ventas corridas en el tiempo (de cada 100, cuántas rinden
  igual o más); otras monedas (solo las que sobrevivieron); IBIT y ETHA desde que existen; y la versión de 1 hora del tweet (últimos 2 años, filtro con velas de 4
  horas) con tres costos."""
import json, os, sys, time

import numpy as np
import pandas as pd

LADO, NS = 0.006, (20, 30, 40, 50); r2 = lambda v: round(float(v), 2)
dice = lambda *a: print("@@", *[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)


def canal(D, n, filtro=None, tp=None):
    """1 = quiere estar comprado al cierre de esa rueda, con lo sabido en ese cierre."""
    C, H, L = (D[k].to_numpy() for k in "CHL"); up = pd.Series(H).rolling(n).max().shift().to_numpy(); lo = pd.Series(L).rolling(n).min().shift().to_numpy()
    f = np.ones(len(C), bool) if filtro is None else filtro; q = np.zeros(len(C)); on = False; meta = np.inf
    for t in range(n, len(C)):
        if on and (C[t] < lo[t] or C[t] >= meta): on = False
        elif not on and C[t] > up[t] and f[t]: on = True; meta = C[t] + tp * (C[t] - lo[t]) if tp else np.inf
        q[t] = on
    return q


def ema(D): c = D["C"]; return (c.ewm(span=20, adjust=False).mean() > c.ewm(span=50, adjust=False).mean()).to_numpy()


def ficha(x, an):
    v = np.cumprod(1 + x); pico = np.maximum.accumulate(np.r_[1, v])[1:]; s = x.std()
    return {"anual": r2((v[-1] ** (an / len(x)) - 1) * 100), "multiplica": r2(v[-1]), "peor_caida": r2((v / pico - 1).min() * 100), "sharpe": r2(x.mean() / s * an ** .5) if s else 0}


def neto(r, w, lado): return (1 + w * r) * (1 - np.abs(np.diff(w, prepend=0.)) * lado) - 1


def correr(D, qs, a, z, an, lado=LADO):
    """qs = señales por ventana. Señal en t, opera al cierre t+1, rinde desde t+2. Cada ventana lleva su cuarto de la plata aparte (rearmado por día)."""
    r = D["C"].pct_change().fillna(0).to_numpy()[a:z]; W = [np.r_[0, 0, q[:-2]][a:z] for q in qs]
    y = lambda l: np.mean([neto(r, w, l) for w in W], 0); w = np.mean(W, 0); return r, y, w, W


def medir(nom, D, an=252, desde="0", hasta="9", tp=None, filtro=True, ns=NS, azar=False, mostrar=True, **ex):
    f = ema(D) if filtro else None; ix = D.index.to_numpy(); a = max(52, int(np.searchsorted(ix, desde))); z = int(np.searchsorted(ix, hasta))
    if z - a < 120: dice(nom, {"pocas": z - a, **ex}); return None
    qs = [canal(D, n, f, tp) for n in ns]; r, y, w, W = correr(D, qs, a, z, an); H, N, B, S = ficha(r, an), ficha(y(LADO), an), ficha(y(2 * LADO), an), ficha(y(0), an)
    o = {**ex, "desde": ix[a], "hasta": ix[z - 1], "mantener": H, "regla": N, "doble_anual": B["anual"], "sin_costo_anual": S["anual"], "misma_parte": ficha(w.mean() * r, an), "comprado_pct": r2(w.mean() * 100),
         "compras": int(sum((np.diff(v, prepend=0.) > 0).sum() for v in W)), "GANA": B["anual"] > H["anual"], "CUIDA": bool(N["peor_caida"] >= .75 * H["peor_caida"] and H["anual"] - N["anual"] <= 1)}
    if azar:
        G = np.random.default_rng(20261230); L = len(r); g = lambda v: np.log1p(v).sum(); real = g(y(0)); sh = lambda v: v.mean() / v.std(); rs = sh(y(0)); x = []; u = []
        for k in G.integers(60, L - 60, 2000): v = np.mean([np.roll(q, k) * r for q in W], 0); x.append(g(v) >= real); u.append(sh(v) >= rs)
        o["azar_igual_o_mas_pct"] = [r2(np.mean(x) * 100), r2(np.mean(u) * 100)]; o["GANA"] = bool(o["GANA"] and np.mean(x) <= .05)
    if mostrar: dice(nom, o)
    return o


def diario(v, dias):
    """Velas de todos los días a los días de `dias`, juntando máximos y mínimos del fin de semana."""
    d = pd.DataFrame({"C": {x["fecha"]: x["c"] for x in v}, "H": {x["fecha"]: x.get("h") or x["c"] for x in v}, "L": {x["fecha"]: x.get("l") or x["c"] for x in v}}, dtype=float).sort_index(); d = d[d["C"] > 0]
    d["H"], d["L"] = d[["H", "C"]].max(axis=1), d[["L", "C"]].min(axis=1); dias = np.array(sorted(x for x in dias if d.index[0] <= x <= d.index[-1])); i = np.searchsorted(dias, d.index.to_numpy()); d = d[i < len(dias)]
    g = d.groupby(dias[i[i < len(dias)]]); return pd.DataFrame({"C": g["C"].last(), "H": g["H"].max(), "L": g["L"].min()})


def una_hora(sym):
    from mesa.datos import gratis
    j = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=730d&interval=60m", headers=gratis._UA_JSON, timeout=60).json()["chart"]["result"][0]; q = j["indicators"]["quote"][0]
    d = pd.DataFrame({"C": q["close"], "H": q["high"], "L": q["low"]}, index=pd.to_datetime(j["timestamp"], unit="s"), dtype=float).dropna(); d = d[~d.index.duplicated()]
    h = d["C"].resample("4h").last().dropna(); f = (h.ewm(span=20, adjust=False).mean() > h.ewm(span=50, adjust=False).mean()); f.index = f.index + pd.Timedelta(hours=3)  # recién se sabe al cerrar la vela de 4 horas
    f = f.astype(float).reindex(d.index, method="ffill").fillna(0).to_numpy() > 0; qs = [canal(d, n, f) for n in NS]; r, y, w, W = correr(d, qs, 210, len(d), 8760)
    dice(sym, "UNA_HORA", {"desde": str(d.index[210]), "hasta": str(d.index[-1]), "mantener": ficha(r, 8760), "compras_por_ventana_por_anio": r2(np.mean([(np.diff(v, prepend=0.) > 0).sum() for v in W]) / len(r) * 8760), **{k: ficha(y(l), 8760) for k, l in (("sin_costo", 0), ("0,1%_por_lado", .001), ("0,6%_por_lado", LADO))}})


def main():
    from mesa.datos import gratis
    baja = lambda s: gratis.yahoo_ohlcv(s, "max"); dias = {x["fecha"] for x in baja("SPY")}; res = {}
    for nom, s in (("BTC", "BTC-USD"), ("ETH", "ETH-USD")):
        D = diario(baja(s), dias)
        if len(D) < 2000: raise SystemExit(f"Faltan datos de {s}: {len(D)}")
        dice(nom, "DATOS", {"ruedas": len(D), "desde": D.index[0], "hasta": D.index[-1], "hoy_comprado": {n: int(canal(D, n, ema(D))[-1]) for n in NS}}); res[nom] = medir(nom, D, azar=True, caso="PRINCIPAL")
        for c, k in (("antes de 2020", {"hasta": "2020"}), ("desde 2020", {"desde": "2020"}), ("objetivo 4R", {"tp": 4}), ("sin filtro", {"filtro": False}), *((f"solo {n}", {"ns": (n,)}) for n in NS)): medir(nom, D, caso=c, **k)
    dice("VARA", {k: [bool(res[n][k]) for n in res] for k in ("GANA", "CUIDA")})
    for s in ("SOL-USD", "XRP-USD", "LTC-USD", "BNB-USD", "DOGE-USD", "ADA-USD", "IBIT", "ETHA"):
        try: medir(s, diario(baja(s), dias), informa=True)
        except Exception as e: dice(s, {"falla": f"{type(e).__name__}: {e}"[:120]})
    for s in ("BTC-USD", "ETH-USD"):
        try: una_hora(s)
        except Exception as e: dice(s, "UNA_HORA", {"falla": f"{type(e).__name__}: {e}"[:120]})


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
