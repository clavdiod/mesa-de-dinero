"""18/12/2026 (Clau: "¿puede ser que desde el 14-12 no haya propuestas de compra?").
La línea de posiciones (3 a 12 meses, alarma a -25%) se frena si la ficha en frío dice "entrada cara" (PR #66). Pero dos
reglas de la ficha miden a UN mes contra el stop: "lo que suele subir en un mes no paga 1,5 veces el riesgo" (pide +37,5%
en un mes) y "hasta el máximo del año no hay 2 veces el riesgo" (pide +50%). Del 15 al 18/12 frenaron 21 de 25 papeles.

Esta prueba (10 años, CEDEARs y acciones argentinas en dólares, sin mirar el futuro) opera como una posición de la mesa:
entra a la apertura siguiente, alarma -25%, objetivo +20%, 63 ruedas, 1,2% de comisiones. Compara:
- lo que pasa con las reglas de hoy (a un mes) contra lo que pasa medido al plazo de la posición (63 ruedas: subida típica
  contra la caída típica en el camino de los casos parecidos; lugar hasta el máximo del año contra el objetivo).
- lo que frenan SOLO las reglas a un mes: si rinde igual o mejor que lo que pasa, esas reglas frenan de más.
No imprime la cartera (log público)."""
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.agentes import anticipadores as A
from mesa.agentes.control_frio import _sma
from mesa.datos import gratis
from mesa.cierre import _universo_cedears

COM, STOP, OBJ, H = 0.012, 0.25, 0.20, 63


def filas(ser, cedear):
    out = []
    for f in ser.values():
        c = np.array([x["c"] for x in f], float); o = np.array([x.get("o") or x["c"] for x in f], float)
        hi = np.array([x.get("h") or x["c"] for x in f], float); lo = np.array([x.get("l") or x["c"] for x in f], float)
        n = len(c)
        if n < 520 or (c <= 0).any():
            continue
        m20 = _sma(c, 20); d = c / m20 - 1
        r20 = np.full(n, np.nan); r20[20:] = c[20:] / c[:-20] - 1
        mx20 = np.full(n, np.nan); mx63 = np.full(n, np.nan); mn63 = np.full(n, np.nan)
        for i in range(n - H):
            mx20[i] = c[i + 1:i + 21].max() / c[i] - 1
            mx63[i] = c[i + 1:i + H + 1].max() / c[i] - 1; mn63[i] = 1 - c[i + 1:i + H + 1].min() / c[i]
        for i in range(400, n - H - 1, 3):
            ent = o[i + 1]
            if not ent or np.isnan(d[i]) or np.isnan(r20[i]):
                continue
            idx20 = np.arange(max(40, i - 400), i - 20)
            s20 = idx20[(np.abs(d[idx20] - d[i]) <= 0.03) & (np.abs(r20[idx20] - r20[i]) <= 0.06)]
            idx63 = np.arange(max(40, i - 400), i - H)
            s63 = idx63[(np.abs(d[idx63] - d[i]) <= 0.03) & (np.abs(r20[idx63] - r20[i]) <= 0.06)]
            win = c[i - 249:i + 1]; hasta = win.max() / c[i] - 1
            hi60, lo60 = c[i - 59:i + 1].max(), c[i - 59:i + 1].min()
            pos60 = (c[i] - lo60) / (hi60 - lo60) if hi60 > lo60 else 0.5
            g = {"R": pos60 >= 0.85, "T": cedear and (win < c[i]).mean() >= 0.80,
                 "P1": len(s20) >= 8 and np.median(mx20[s20]) < 1.5 * STOP, "M1": hasta < 2 * STOP}
            if len(s63) >= 8:
                tip, caida = float(np.median(mx63[s63])), float(np.median(mn63[s63]))
                g["P3"] = tip < 1.5 * min(STOP, caida)
                g["P3b"] = tip < min(STOP, caida)
            else:
                g["P3"] = g["P3b"] = False
            g["M3"] = hasta < OBJ
            st_, ob, res = ent * (1 - STOP), ent * (1 + OBJ), None
            for j in range(i + 1, i + H + 1):
                if lo[j] <= st_:
                    res = -STOP; break
                if hi[j] >= ob:
                    res = OBJ; break
            if res is None:
                res = c[i + H] / ent - 1
            out.append((g, res - COM, res == -STOP))
    return out


def st(xs):
    if not xs:
        return "0 casos"
    r = np.array([x[1] for x in xs])
    return (f"{len(xs)} casos · neto {r.mean() * 100:+.2f}% · típico {np.median(r) * 100:+.1f}% · ganan {np.mean(r > 0) * 100:.0f}% "
            f"· alarma {np.mean([x[2] for x in xs]) * 100:.0f}%")


def informe(nombre, fs):
    hoy_ = lambda g: g["R"] or g["T"] or g["P1"] or g["M1"]
    for var, nuevo in (("P3+M3", lambda g: g["R"] or g["T"] or g["P3"] or g["M3"]),
                       ("P3b+M3", lambda g: g["R"] or g["T"] or g["P3b"] or g["M3"])):
        print(f"::notice::{nombre} [{var}] todos: {st(fs)}")
        print(f"::notice::{nombre} [{var}] pasa HOY (a un mes): {st([x for x in fs if not hoy_(x[0])])}")
        print(f"::notice::{nombre} [{var}] frena HOY: {st([x for x in fs if hoy_(x[0])])}")
        print(f"::notice::{nombre} [{var}] pasa AL PLAZO: {st([x for x in fs if not nuevo(x[0])])}")
        print(f"::notice::{nombre} [{var}] frena AL PLAZO: {st([x for x in fs if nuevo(x[0])])}")
        print(f"::notice::{nombre} [{var}] frenados solo por la vara de un mes (pasan al plazo): "
              f"{st([x for x in fs if hoy_(x[0]) and not nuevo(x[0])])}")
    for k in ("R", "T", "P1", "M1", "P3", "P3b", "M3"):
        print(f"::notice::{nombre} regla {k}: frena {st([x for x in fs if x[0][k]])} | no frena {st([x for x in fs if not x[0][k]])}")


a = almacen_por_defecto()
panel = (a.get("ui/panel") or {}).get("titulos") or {}
try:
    acc = A.datos_arg(sorted(tk for tk, x in panel.items() if x and x[4] == "acciones"), 10)[0]
    informe("Acciones ARG", filas(acc, False))
except Exception as ex:
    print(f"::notice::ARG error {ex}")
try:
    uni = _universo_cedears(a)
    with ThreadPoolExecutor(8) as ex:
        ced = {tk: f for tk, f in zip(uni, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), uni)) if len(f) > 520}
    informe("CEDEARs", filas(ced, True))
except Exception as ex:
    print(f"::notice::CEDEARs error {ex}")
