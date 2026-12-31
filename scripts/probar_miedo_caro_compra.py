"""31/12/2026 (Clau: "si conviene comprar, avisame vos"): la señal de miedo caro convertida en UNA compra real. SOLO PRUEBA. Definido ANTES de mirar.
Compra: SPY (con dividendos aparte: no se suman), en la apertura siguiente al primer día con miedo caro, si no hay otra compra abierta. Se vende a las 60 ruedas.
Comisión 1,2%. Salidas: SIN alarma; alarma fija 8% y 15% debajo de la compra (cierre, vende en la apertura siguiente). Si al vencer la señal sigue, se vuelve a comprar.
Contra: comprar SPY cualquier día de la misma época, misma salida y comisión. Épocas 1993-2009 y 2010-2026.
VARA para PROPONER: en las dos épocas la ganancia neta media de las compras supera a la de cualquier día por 1 punto o más, gana 65 de cada 100 o más en 2010-2026,
y el azar (mismas compras corridas en el tiempo, 2010-2026) iguala o supera menos de 10 de cada 100 veces. Pocos casos: la vara es más floja que la del índice y se dice.
La salida se elige por regla fija: SIN alarma no se propone nunca; de 8% y 15% queda la de mejor promedio neto de 1993-2009."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_miedo_caro as M
from mesa.datos import gratis
r2, dice, H, COM = M.r2, M.dice, 60, 1.2


def salida(o, c, i, al):
    b = o[i + 1]
    if al:
        for t in range(i + 1, i + H):
            if c[t] <= b * (1 - al / 100): return (o[t + 1] / b - 1) * 100 - COM, t + 1
    return (c[i + H] / b - 1) * 100 - COM, i + H


def compras(s, o, c, a, b, al):
    out, i = [], a
    while i < b:
        if s[i] > .5: g, f = salida(o, c, i, al); out.append((i, g)); i = max(f, i + H)
        else: i += 1
    return out


Y = {t: M.cierres(t) for t in ("^GSPC", "^VIX")}; fe = np.array(sorted(set(Y["^GSPC"]) & set(Y["^VIX"])))
sen, p, _ = M.senales(*(np.array([Y[t][f] for f in fe], float) for t in ("^GSPC", "^VIX")))
import time
from urllib.parse import quote
x = gratis._S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=725846400&period2={int(time.time())}&interval=1d", headers=gratis._UA_JSON, timeout=40).json()["chart"]["result"][0]
import pandas as pd
ff = pd.to_datetime(x["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"); q = x["indicators"]["quote"][0]
D = {f: (a, b) for f, a, b in zip(ff, q["open"], q["close"]) if a and b}; ok = np.array([f in D for f in fe]); fs = fe[ok]; o, c = (np.array([D[f][k] for f in fs]) for k in (0, 1)); S = np.nan_to_num(sen["CARO"][ok])
for al in (0, 8, 15):
    for nom, d, h in (("1993-2009", "1993", "2010"), ("2010-2026", "2010", "2099")):
        a, b = int(np.searchsorted(fs, d)), min(int(np.searchsorted(fs, h)), len(fs) - H - 2); z = compras(S, o, c, a, b, al); g = np.array([w[1] for w in z]); cu = np.array([salida(o, c, i, al)[0] for i in range(a, b)])
        L = b - a; idx = np.array([w[0] - a for w in z]); az = np.array([cu[(idx + k) % L].mean() for k in range(H, L - H)])
        dice(str(al), nom, {"compras": len(g), "neto_medio": r2(g.mean()), "cualquier_dia": r2(cu.mean()), "ganan": int((g > 0).sum()), "cualquier_dia_ganan_pct": r2((cu > 0).mean() * 100), "peor": r2(g.min()), "mejor": r2(g.max()), "azar_iguala_pct": r2((az >= g.mean()).mean() * 100), "lista": [[str(fs[w[0]]), r2(w[1])] for w in z]})
