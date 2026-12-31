"""31/12/2026 (Clau, por un robot gratis de MQL5 para oro): canal de las Tortugas en GLD. SOLO PRUEBA, Yahoo, sin IOL. NO mezclar en main.
Definido ANTES de mirar; no se ajusta. Velas diarias (la de 1 hora del ejemplo no tiene historia larga gratis). Solo compra: en Cocos no se vende en corto.
Entra si cierra arriba del máximo de las 20 ruedas previas y de la media exponencial de 200; sale si cierra abajo del mínimo de las 10 previas o de
compra - 3 ATR(14) (o del mínimo de 20 ruedas al comprar, el más cercano). Opera en la apertura siguiente. Ida y vuelta 1,2%; afuera, efectivo al 0%.
VARA: en 2006-2015 y en 2016-2026, neto: rinde más por año que mantener GLD, O achica la peor caída a la mitad o menos costando 1 punto por año o menos;
y en 2006-2026 las mismas posiciones corridas en el tiempo la igualan 5 de cada 100 veces o menos.
Informan: sin comisión; sin media de 200; canales 55/20; SLV; velas de 1 hora de los últimos 2 años (GC=F) con 1,2%."""
import json, time
from urllib.parse import quote
import numpy as np, pandas as pd
from mesa.datos import gratis
r2 = lambda v: round(float(v), 2)


def velas(s, p1=1072915200, iv="1d"):
    q = f"period1={p1}&period2={int(time.time())}" if iv == "1d" else "range=2y"
    x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(s)}?{q}&interval={iv}", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
    d = pd.DataFrame(x["indicators"]["quote"][0]); d["f"] = pd.to_datetime(x["timestamp"], unit="s").strftime("%Y-%m-%d"); return d.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)


def regla(d, n=20, m=10, ema=True):
    """pos[i] = 1 si estás comprado desde la apertura de i hasta la de i+1; y las operaciones (entrada, salida)."""
    o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close")); s = pd.Series
    mx, mn, piso = s(h).rolling(n).max().shift().to_numpy(), s(l).rolling(m).min().shift().to_numpy(), s(l).rolling(n).min().shift().to_numpy()
    pc = s(c).shift(); atr = s(np.maximum(h - l, np.maximum((s(h) - pc).abs(), (s(l) - pc).abs()))).rolling(14).mean().to_numpy(); e = s(c).ewm(span=200, adjust=False).mean().to_numpy()
    pos, ops, en = np.zeros(len(c)), [], None
    for i in range(200, len(c) - 1):
        if en is None:
            if c[i] > mx[i] and (not ema or c[i] > e[i]): en = i + 1; st = max(o[i + 1] - 3 * atr[i], piso[i])
        elif c[i] < mn[i] or c[i] < st: ops.append((en, i + 1)); en = None
        if en is not None: pos[i + 1] = 1
    if en is not None: ops.append((en, len(c) - 1))
    return pos, ops


def curva(o, pos, costo):
    """Riqueza de apertura a apertura; medio costo en cada cambio de posición."""
    r = np.append(o[1:] / o[:-1], 1.); ca = np.abs(np.diff(pos, prepend=0)); return np.where(pos > 0, r, 1.) * (1 - ca * costo / 200)


def resumen(w, an):
    q = np.cumprod(w); return [r2((q[-1] ** (1 / an) - 1) * 100), r2((q / np.maximum.accumulate(np.maximum(q, 1)) - 1).min() * 100)]


def ver(nom, d, costo=1.2, tramos=(("2006-2015", "2006", "2016"), ("2016-2026", "2016", "2099"), ("todo", "2006", "2099")), dia=252, **k):
    pos, ops = regla(d, **k); o, f = d["open"].to_numpy(float), d["f"].to_numpy(); w, b, out = curva(o, pos, costo), curva(o, np.ones(len(o)), 0), {}
    for t, a, z in tramos:
        q = (f >= a) & (f < z); an = q.sum() / dia; g = np.array([(o[y] / o[x] - 1) * 100 - costo for x, y in ops if a <= f[x] < z])
        out[t] = {"regla": resumen(w[q], an), "mantener": resumen(b[q], an), "compras": len(g), "ganan": int((g > 0).sum()), "neto_por_compra": r2(g.mean()), "peor": r2(g.min()), "mejor": r2(g.max()), "tiempo_comprado_pct": r2(pos[q].mean() * 100)}
    if dia == 252:
        i = np.flatnonzero(f >= "2006"); real = np.log(w[i]).sum(); az = [np.log(curva(o[i], np.roll(pos[i], z), costo)).sum() for z in range(20, len(i) - 20, 7)]; out["azar_iguala_pct"] = r2((np.array(az) >= real).mean() * 100)
    print("@@", nom, json.dumps(out, ensure_ascii=False), flush=True); return out


g = velas("GLD"); x = ver("GLD 20/10 EMA200", g)
ok = lambda t: x[t]["regla"][0] > x[t]["mantener"][0] or (x[t]["regla"][1] >= x[t]["mantener"][1] / 2 and x[t]["regla"][0] >= x[t]["mantener"][0] - 1)
print("@@ VARA", {t: ok(t) for t in ("2006-2015", "2016-2026")}, "PASA", ok("2006-2015") and ok("2016-2026") and x["azar_iguala_pct"] <= 5)
ver("GLD sin comisión", g, 0); ver("GLD sin media 200", g, ema=False); ver("GLD 55/20", g, n=55, m=20); ver("SLV 20/10", velas("SLV"))
try: h = velas("GC=F", iv="1h"); [ver(f"ORO 1 hora, costo {c}", h, c, (("2 años", "2000", "2099"),), len(h) / 2) for c in (1.2, 0)]
except Exception as ex: print("1 hora:", repr(ex))
