"""Foto de hoy de la regla de probar_goma.py (no propone nada): despegue de 5 ruedas contra el grupo y volumen de la semana. SOLO PRUEBA."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probar_volumen_corto as P
g = {}; P.examinar = lambda n, D, F, A=None, FA=None: g.update(D=D); P.modelo = P.mercado = lambda *a: None; P.main(); D = g["D"]
lv = np.log(D["M"]); v5 = np.exp(lv.rolling(5, min_periods=4).mean() - lv.rolling(60, min_periods=45).mean().shift(5)); s5 = np.expm1(D["e"].rolling(5, min_periods=5).sum()) * 100; su = (D["c"] / D["c"].shift(5) - 1) * 100
for f in D["c"].index[-3:]:
    o = D["ok"].loc[f]; t = s5.loc[f][o[o].index].sort_values(ascending=False); P.dice("FOTO", f, {k: [P.r2(x), P.r2(v5.loc[f, k]), P.r2(su.loc[f, k])] for k, x in t.items()})
