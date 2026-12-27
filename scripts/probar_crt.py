"""23/12/2026 (video "CRT strategy", pedido de Clau): ruptura falsa del mínimo de la vela anterior, solo compra.

Regla fijada ANTES de mirar resultados:
- Vela 1 grande: su rango (máximo - mínimo) es al menos M veces el rango promedio de las 20 anteriores.
- Vela 2 perfora el mínimo de la vela 1 y cierra adentro del rango.
- Compra en la apertura siguiente. Stop: mínimo de la vela 2. Objetivo: máximo de la vela 1. Tope: 20 ruedas (diaria) o 40 (semanal).
- Si en un día toca stop y objetivo, cuenta stop. Si abre pasado el nivel, sale a la apertura. Comisión 1,2% ida y vuelta.
Comparación justa: el MISMO papel, comprado otros días al azar (hasta 120 ruedas antes o después) con el mismo % de stop y de
objetivo. Así no se confunde la estrategia con "el papel subía" ni con "un stop corto pierde poco".
Datos gratis (Yahoo y los de la mesa); no usa IOL ni IA, no guarda nada. Universo: todo el panel, no la cartera.
"""
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np

COM, AZAR, VENTANA = 0.012, 10, 120


def salida(o, h, l, c, i, stop, obj, tope):
    """Compra en la apertura de la rueda i. Devuelve (resultado neto, ruedas, cómo salió) o None si no hay datos hasta el final."""
    e = o[i]
    for k in range(i, min(i + tope, len(c))):
        if o[k] <= stop:
            return o[k] / e - 1 - COM, k - i + 1, "stop"
        if k > i and o[k] >= obj:
            return o[k] / e - 1 - COM, k - i + 1, "objetivo"
        if l[k] <= stop:
            return stop / e - 1 - COM, k - i + 1, "stop"
        if h[k] >= obj:
            return obj / e - 1 - COM, k - i + 1, "objetivo"
    return (c[i + tope - 1] / e - 1 - COM, tope, "tiempo") if i + tope <= len(c) else None


def velas_semana(fe, o, h, l, c):
    """[(H, L, C, índice de la primera rueda de la semana siguiente)]"""
    out, ini = [], 0
    sem = [date.fromisoformat(x).isocalendar()[:2] for x in fe]
    for k in range(1, len(fe)):
        if sem[k] != sem[k - 1]:
            out.append((h[ini:k].max(), l[ini:k].min(), c[k - 1], k)); ini = k
    return out


def casos(f, marco, mult, rng):
    f = [x for x in f if x.get("h") and x.get("l") and x.get("o") and x["c"]]
    if len(f) < 400:
        return
    fe = [x["fecha"] for x in f]
    o, h, l, c = (np.array([x[k] for x in f], float) for k in "ohlc")
    h, l = np.maximum.reduce([h, o, c]), np.minimum.reduce([l, o, c])
    salto = np.r_[False, np.abs(c[1:] / c[:-1] - 1) > 0.5]  # split o dato roto
    m200 = np.r_[np.full(199, np.nan), np.convolve(c, np.ones(200) / 200, "valid")]
    V = velas_semana(fe, o, h, l, c) if marco == "semanal" else [(h[k], l[k], c[k], k + 1) for k in range(len(f) - 1)]
    H, L, C = (np.array([v[j] for v in V]) for j in range(3))
    rg, tope = H - L, 20 if marco == "diaria" else 40
    for j in range(21, len(V)):
        i = V[j][3]
        if i < 200 or i >= len(f) or rg[j - 1] < mult * rg[j - 21:j - 1].mean():
            continue
        if not (L[j] < L[j - 1] < C[j] < H[j - 1]):
            continue
        stop, obj, e = L[j], H[j - 1], o[i]
        if not stop < e < obj or salto[max(0, i - 25):i + tope].any():
            continue
        r = salida(o, h, l, c, i, stop, obj, tope)
        if not r:
            continue
        ps, po, az = stop / e, obj / e, []
        for _ in range(AZAR * 3):
            z = i + rng.randint(-VENTANA, VENTANA)
            if z < 200 or z >= len(f) or abs(z - i) <= 2 or salto[max(0, z - 25):z + tope].any():
                continue
            x = salida(o, h, l, c, z, o[z] * ps, o[z] * po, tope)
            if x:
                az.append(x[0])
            if len(az) == AZAR:
                break
        if len(az) == AZAR:
            yield {"f": fe[i], "r": r[0], "d": r[1], "s": r[2], "az": float(np.mean(az)), "azg": float(np.mean([x > 0 for x in az])),
                   "rr": (obj - e) / (e - stop), "alc": bool(c[i - 1] > m200[i - 1])}


def resumen(xs):
    if len(xs) < 30:
        return f"{len(xs)} casos (pocos)"
    r = np.array([x["r"] for x in xs]) * 100; dif = r - np.array([x["az"] for x in xs]) * 100
    mes = defaultdict(list)
    for x, y in zip(xs, dif):
        mes[x["f"][:7]].append(y)
    su, n = np.array([sum(v) for v in mes.values()]), np.array([len(v) for v in mes.values()])
    g = np.random.default_rng(7).integers(0, len(su), (4000, len(su)))  # remuestreo por mes: los casos del mismo mes no son independientes
    lo, hi = np.percentile(su[g].sum(1) / n[g].sum(1), [2.5, 97.5])
    gan, per = r[r > 0], r[r <= 0]
    sal = [x["s"] for x in xs]
    return (f"{len(xs)} casos en {len(su)} meses · gana {np.mean(r > 0) * 100:.0f}% (azar {np.mean([x['azg'] for x in xs]) * 100:.0f}%) · promedio {r.mean():+.2f}% mediana {np.median(r):+.2f}%"
            f" · ganadora {gan.mean() if len(gan) else 0:+.1f}% perdedora {per.mean() if len(per) else 0:+.1f}% · {np.mean([x['d'] for x in xs]):.0f} ruedas"
            f" · objetivo {sal.count('objetivo') / len(xs) * 100:.0f}% stop {sal.count('stop') / len(xs) * 100:.0f}% · azar {np.mean([x['az'] for x in xs]) * 100:+.2f}%"
            f" · VENTAJA {dif.mean():+.2f} [{lo:+.2f} a {hi:+.2f}]")


def probar(nombre, series):
    for marco in ("diaria", "semanal"):
        for mult in (1.0, 1.5):
            rng = random.Random(7)
            xs = sorted((x for f in series.values() for x in casos(f, marco, mult, rng)), key=lambda x: x["f"])
            print(f"::notice::{nombre} {marco}, vela 1 x{mult}: {resumen(xs)}")
            if mult == 1.0 and len(xs) >= 60:
                m = xs[len(xs) // 2]["f"]
                for t, g in ((f"1ª mitad (hasta {m})", [x for x in xs if x["f"] < m]), ("2ª mitad", [x for x in xs if x["f"] >= m]),
                             ("objetivo ≥2 veces el riesgo", [x for x in xs if x["rr"] >= 2]),
                             ("arriba del promedio de 200", [x for x in xs if x["alc"]]), ("abajo del promedio de 200", [x for x in xs if not x["alc"]])):
                    print(f"::notice::   {nombre} {marco} · {t}: {resumen(g)}")


def main():
    from mesa.agentes import anticipadores as A
    from mesa.agentes.ficha_frio import COBERTURAS
    from mesa.agentes.posiciones import APALANCADOS
    from mesa.datos import gratis
    from mesa.nucleo.almacen import almacen_por_defecto
    pan = (almacen_por_defecto().get("ui/panel") or {}).get("titulos") or {}
    uni = [t for t, x in pan.items() if x and len(x) > 4 and x[4] == "cedears" and t.isalpha() and not t.endswith(("D", "C")) and t not in APALANCADOS | COBERTURAS][:250]
    with ThreadPoolExecutor(8) as ex:
        ced = {t: v for t, v in zip(uni, ex.map(lambda t: gratis.yahoo_ohlcv(t.replace(".", "-"), "10y"), uni)) if len(v) > 400}
    print(f"::notice::CEDEARs con historia: {len(ced)}")
    probar("CEDEARs", ced)
    acc = A.datos_arg(sorted(tk for tk, x in pan.items() if x and x[4] == "acciones"), 10)[0]
    print(f"::notice::acciones argentinas: {len(acc)}, con apertura {sum(1 for f in acc.values() if f and f[-1].get('o'))}")
    probar("ARG en USD", acc)


if __name__ == "__main__":
    main()
