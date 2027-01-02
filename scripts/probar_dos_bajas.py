"""2/1/2027 (pedido de Clau, por un tweet de @AEY_Capital sobre una regla de @ZenomTrader): comprar tras dos cierres en baja arriba de la media de 200.
SOLO PRUEBA, fuentes públicas: sin IOL, sin IA, sin la base de la mesa. NO mezclar en main.

Definido ANTES de mirar resultados en CEDEARs y argentinas; no se ajusta. Usa la misma vara, costos y datos que probar_doble_siete.py.
REGLA: cierre arriba de su media de 200 y dos cierres seguidos más bajos -> comprar. Primer cierre arriba de su media de 9 -> vender.
El tweet compra a la apertura siguiente; acá se opera al cierre siguiente (principal) y se informa también el mismo cierre: la apertura queda entre los dos.
La versión inversa (vender en corto debajo de la media) no se prueba: Clau no opera en corto.
Informan: desde 2020, desde 2024, año por año, máximo de 10 ruedas, alarma de -8%, SPY y QQQ contra mantener.
"""
import csv, io, time

import numpy as np
import pandas as pd

import probar_doble_siete as D
from probar_momentum_tendencia import bajar_adj, limpiar, panel, dice


def señales(C):
    X = pd.DataFrame(C); arriba = (X > X.rolling(200).mean()).to_numpy(); d = X.diff() < 0
    return (d & d.shift(1, fill_value=False)).to_numpy() & arriba, (X > X.rolling(9).mean()).to_numpy(), arriba


D.señales = señales


def grupo(nom, X, cal):
    p = D.grupo(nom, X, cal); C = X.to_numpy(float); baja, alta, arriba = señales(C); cal = np.array(cal)
    for dem in (1, 0):
        O = [o for o in D.operaciones(C, baja, alta, demora=dem) if cal[o[1]] >= "2024"]
        D.medir(nom, C, list(cal), arriba, O, version="desde_2024" + ("" if dem else "_mismo_cierre"))
    return p


def main():
    import probar_permutacion as PP
    from mesa.datos import gratis
    from mesa.agentes import anticipadores as AA
    irx = D.larga("^IRX")
    for s in ("SPY", "QQQ"):
        x = D.larga(s)
        for d in ("1993", "2020", "2024"): D.estrategia(s, x, irx, d)
    cal = list(bajar_adj("SPY").index)
    if len(cal) < 6000: raise SystemExit("Yahoo no dio SPY largo")
    ced = PP.universo("cedears"); a = grupo("CEDEARS", panel(ced, cal), cal)
    tx = gratis._S.get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv", timeout=30).text
    otras = sorted({r["Symbol"] for r in csv.DictReader(io.StringIO(tx))} - set(ced) - {"BRK.B", "GOOG"})
    b = grupo("SP_FUERA", panel(otras, cal), cal); print("@@ VARA DOS BAJAS", {"cedears": a, "sp": b, "pasa": a and b}, flush=True)
    acc = AA.datos_arg(PP.universo("acciones"), 10)[0]; cu = pd.Series([q["fecha"] for f in acc.values() for q in f]).value_counts(); fa = sorted(cu[cu >= len(acc) * .4].index)
    grupo("ARGENTINAS", limpiar({t: pd.Series({x["fecha"]: x["c"] for x in v if x.get("c")}, dtype=float) for t, v in acc.items()}, fa), fa)


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
