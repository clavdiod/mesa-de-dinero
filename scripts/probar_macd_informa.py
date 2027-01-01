"""01/01/2027 (Clau aprobó preparar que el MACD diario solo informe): ¿qué cambia si deja de contar? SOLO PRUEBA, fuentes públicas, sin IOL ni base
de la mesa. NO mezclar en main. Definido ANTES de mirar. Se usan las funciones de la mesa (control_frio.casos y salida.analizar).

1 COMPRAS EN ARGENTINAS. Hoy el MACD negativo (o que cruza hacia abajo) es una alerta: con una sola la compra no pasa. Casos que frena SOLO el MACD, contra los que pasan:
  neto con 1,2%, alarma y objetivo de la mesa, 20 ruedas, 10 años en dólares, un día cada 2. También contra todos los papeles del mismo día, por mitades y t por trimestres.
  VARA: se apaga el freno si lo frenado rinde 0 o más neto, o no rinde menos (0,5 puntos) que lo que pasa. Si rinde menos y el rango por trimestres no toca el cero, el freno se queda.
  En CEDEARs el MACD no frena compras (no se mide).
2 VENTAS, los dos mercados. Ganadora = la primera vez que sube 25% contra 60 ruedas antes. analizar() con el MACD y sin él (sin votos de la mesa). Según la acción se guarda todo,
  la mitad o nada desde la apertura (argentinas: el cierre) siguiente, 20 y 60 ruedas; lo vendido queda en 0. Diferencia = sin MACD menos con MACD, en puntos sobre la posición.
  VARA: se saca si la diferencia no es peor que -0,25 puntos con t <= -2 en ninguno de los dos mercados y plazos.
Agregado DESPUES de la primera corrida, con la misma vara (@3): en la mesa, si los agentes están divididos se mantiene (30/11 y 17/12), no se vende la mitad. Ahí solo
  cuenta si el puntaje llega a -1 (vender todo) o no.
Límites: solo papeles que hoy existen; sin votos ni noticias; la regla de dejar correr con alarma no se simula.
"""
import os, sys, time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esceptico as E
import probar_permutacion as PP
from esceptico import p


def rango(x, f, n=4000):
    """Rango 95% sorteando trimestres enteros."""
    q = pd.Series([f"{z[:4]}-{(int(z[5:7]) - 1) // 3}" for z in f]); g = pd.DataFrame({"x": x, "q": q.to_numpy()}).groupby("q")["x"].agg(["sum", "count"]).to_numpy(float)
    R = np.random.default_rng(1); i = R.integers(0, len(g), (n, len(g))); s = g[i].sum(1); return [round(float(z), 2) for z in np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])]


def compras(acc):
    from mesa.agentes import control_frio as CF
    filas = []
    for t, f in acc.items():
        if len(f) < 520 or min(x["c"] for x in f) <= 0: continue
        r = CF.casos({t: f}, False); ii = [i for i in range(400, len(f) - 21, 2)]
        if len(r) != len(ii): p("@AVISO", papel=t, filas=len(r), esperadas=len(ii)); continue
        for (rg, neto, _, _), i in zip(r, ii): filas.append((f[i]["fecha"], t, neto * 100, tuple(k for k, v in rg.items() if v and k not in CF.REGLAS_APAGADAS)))
    d = pd.DataFrame(filas, columns=["f", "t", "neto", "act"]); d["dia"] = d.groupby("f")["neto"].transform("mean"); d["ex"] = d["neto"] - d["dia"]
    M = {"MN", "MX"}; d["solo"] = [bool(a) and set(a) <= M for a in d["act"]]; d["pasa"] = [not a for a in d["act"]]; med = d["f"].sort_values().iloc[len(d) // 2]; m = lambda x: round(float(x.mean()), 2)
    for k, x in (("todos", d), ("pasa hoy", d[d.pasa]), ("frena solo el MACD", d[d.solo]), ("pasaría sin el MACD", d[d.pasa | d.solo])):
        p("@1", grupo=k, casos=len(x), papeles=x.t.nunique(), dias=x.f.nunique(), neto=m(x.neto), rango=rango(x.neto.to_numpy(), list(x.f)), ganan=round(float((x.neto > 0).mean() * 100)), contra_mismo_dia=m(x.ex), rango_mismo_dia=rango(x.ex.to_numpy(), list(x.f)),
          mitades=[m(x.neto[x.f < med]), m(x.neto[x.f >= med])], por_anio={y: [len(v), m(v.neto)] for y, v in x.groupby(x.f.str[:4])} if k != "todos" else None)
    R = np.random.default_rng(2); q = d.f.str[:4] + "-" + ((d.f.str[5:7].astype(int) - 1) // 3).astype(str); tr = sorted(q.unique())
    a = pd.DataFrame({"sx": d.neto.where(d.solo).groupby(q).sum(), "nx": d.solo.groupby(q).sum(), "sp": d.neto.where(d.pasa).groupby(q).sum(), "np": d.pasa.groupby(q).sum()}).reindex(tr).to_numpy(float)
    z = a[R.integers(0, len(a), (4000, len(a)))].sum(1); z = z[(z[:, 1] > 0) & (z[:, 3] > 0)]; df = z[:, 0] / z[:, 1] - z[:, 2] / z[:, 3]; r = [round(float(v), 2) for v in np.percentile(df, [2.5, 97.5])]
    fr, pa = d.neto[d.solo].mean(), d.neto[d.pasa].mean()
    p("@1", frenado_menos_lo_que_pasa=round(float(fr - pa), 2), rango=r, apagar=bool(fr >= 0 or fr - pa > -.5), se_queda=bool(fr < 0 and fr - pa <= -.5 and r[1] < 0))


def ventas(g, ser, ent):
    una_venta(g, ser, ent, .5, "@2"); una_venta(g, ser, ent, 1., "@3")


def una_venta(g, ser, ent, mitad, eti):
    from mesa.agentes import salida
    F = {"dejar_correr": 1., "vender_mitad": mitad, "vender_todo": 0.}; accion = lambda z: F["dejar_correr"] if z >= 2 else F["vender_todo"] if z <= -1 else F["vender_mitad"]; out = []; cam = {}
    for t, v in ser.items():
        c = [x["cierre"] for x in v]; ult = -99
        for i in range(260, len(v) - 62):
            if c[i] < 1.25 * c[i - 60] or i - ult < 60: continue
            ult = i; r = salida.analizar(t, c[i], c[i - 60], c[i], v[max(0, i - 400):i], {"volumen": v[i]["volumen"], "maximo": v[i]["maximo"], "minimo": v[i]["minimo"], "variacion": (c[i] / c[i - 1] - 1) * 100}, g, hora="17:00")
            k = sum("MACD" in x for x in r["a_favor"]) - sum("MACD" in x for x in r["en_contra"]); a, b = accion(r["puntaje"]), accion(r["puntaje"] - k); e = v[i + 1][ent]
            cam[a, b] = cam.get((a, b), 0) + 1; out.append((v[i]["fecha"], k, a, b, (c[i + 20] / e - 1) * 100, (c[i + 60] / e - 1) * 100))
    d = pd.DataFrame(out, columns=["f", "k", "a", "b", "r20", "r60"]); m = lambda x: round(float(x.mean()), 2); res = {}
    for h in ("r20", "r60"):
        x = ((d.b - d.a) * d[h].clip(-80, 150)).to_numpy(); tt = E.t_trim(x, list(d.f))[0]; s = x[(d.a != d.b).to_numpy()]
        res[h] = dict(dif=m(x), t=tt, rango=rango(x, list(d.f)), dif_en_los_que_cambian=round(float(s.mean()), 2) if len(s) else None, macd_positivo=m(d[h][d.k > 0]), macd_negativo=m(d[h][d.k < 0]), peor=bool(x.mean() <= -.25 and (tt or 0) <= -2))
    p(eti, mercado=g, ganadoras=len(d), cambian=int((d.a != d.b).sum()), de_a={f"{a} a {b}": n for (a, b), n in sorted(cam.items())}, **res)


def main():
    from mesa.agentes import anticipadores as A
    acc = A.datos_arg(PP.universo("acciones"), 10)[0]; p("@I", argentinas=len(acc), hasta=max(f[-1]["fecha"] for f in acc.values())); compras(acc)
    en = lambda f: [dict(fecha=x["fecha"], cierre=x["c"], maximo=x["h"], minimo=x["l"], apertura=x.get("o") or x["c"], volumen=x.get("v") or 0) for x in f]
    ventas("acciones", {t: en(f) for t, f in acc.items()}, "cierre")
    ced = PP.universo("cedears"); D = {t: E.sin_rotos(v) for t, v in E.varias(ced).items()}
    ventas("cedears", {t: [dict(fecha=f, cierre=x.close, maximo=x.high, minimo=x.low, apertura=x.open, volumen=x.volume) for f, x in zip(v.index, v.itertuples())] for t, v in D.items() if len(v) > 400}, "apertura")


if __name__ == "__main__":
    t0 = time.time(); main(); print("segundos", round(time.time() - t0))
