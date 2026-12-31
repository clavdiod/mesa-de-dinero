"""30/12/2026 (Clau autorizó usar IOL este mes dejando 100 sin tocar): cuánto queda y hasta dónde llega la historia. 4 consultas. No imprime secretos."""
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pandas", "scikit-learn"], check=True)
import numpy as np, pandas as pd
from datetime import date
from mesa.datos.consumo import Consumo
from mesa.datos.iol import IOL
from mesa.datos import gratis
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto(); c = Consumo(a); print("consumo antes", c.total, "de", c.tope, "quedan", c.tope - c.total)
if c.tope - c.total < 1100: raise SystemExit("poco margen: no se consulta")
iol = IOL(c, almacen=a)
try:
    for t in ("GGAL", "ALUA", "COME", "MIRG"):
        v = [x for x in iol.historial(t, date(1990, 1, 1), date(2026, 12, 30)) if x.get("cierre")]; v = {x["fecha"][:10]: x for x in v}; f = sorted(v)
        if not f: print(t, "nada"); continue
        y = pd.Series({x["fecha"]: x["c"] for x in gratis.yahoo_ohlcv(t + ".BA", "max")}); i = pd.Series({k: v[k]["cierre"] for k in f}); q = (y / i).dropna(); print(t, "IOL desde", f[0], "hasta", f[-1], len(f), "coinciden", len(q), "yahoo/iol por año", {k: round(float(z), 3) for k, z in q.groupby(q.index.str[:4]).median().items()}, "distinto >3% contra la mediana del año", int((np.log(q / q.groupby(q.index.str[:4]).transform("median")).abs() > .03).sum()))
        print("  muestra", v[f[len(f) // 2]].keys())
finally:
    c.guardar(); print("consumo después", c.total)
