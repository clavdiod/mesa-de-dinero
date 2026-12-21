"""21/12/2026 (Clau: "cómo se escaparon MOLI y SUPV"). En 8 de los 10 "no entrar" de compras grandes desde el 03/12 aparece
"el objetivo queda fuera del rango normal de un mes": el objetivo lo arma la propia revisión (2 veces la distancia a la
alarma, alarma entre 5% y 12%) y en papeles volátiles queda siempre lejos. ¿Frena de más?

Prueba (10 años, acciones argentinas en pesos como opera la mesa, sin mirar el futuro): cada día con compra grande
(volumen 2,5x, sube 2%+, cierra en el 30% alto del día, no en el máximo del año) se arma el plan de revision_compra y se
pasa por la ficha en frío. Se opera desde el cierre: alarma/objetivo con máximos y mínimos de cada día, 20 ruedas, 1,2%
de comisiones. Variantes:
  HOY: objetivo = 2x alarma; entra si la ficha dice "acompañan".
  RANGO: objetivo recortado al techo del rango normal de un mes.
  SIN_REGLA: objetivo 2x alarma, pero no cuenta la alerta "objetivo fuera del rango".
Referencia: un día cualquiera y todas las compras grandes. Solo imprime números agregados (log público)."""
import math
import statistics as st
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.datos import gratis
from mesa.agentes import ficha_frio, estructura

COM, H = 0.012, 20
RANGO_TXT = "el objetivo queda fuera del rango normal de un mes"


def simular(c, h, l, i, ent, stop, obj):
    for j in range(i + 1, i + H + 1):
        if l[j] <= stop:
            return stop / ent - 1 - COM, "alarma"
        if h[j] >= obj:
            return obj / ent - 1 - COM, "objetivo"
    return c[i + H] / ent - 1 - COM, "plazo"


def veredicto(f, ignorar_rango=False):
    if not f:
        return False
    if f.get("entrada_cara"):
        return False
    malas = [m for m in (f.get("alertas") or []) if not (ignorar_rango and m == RANGO_TXT)]
    return not malas


def casos(tk, v):
    out, base = [], []
    v = [x for x in v if x.get("c") and x.get("h") and x.get("l")]
    if len(v) < 520:
        return out, base
    c = np.array([x["c"] for x in v], float); hi = np.array([x["h"] for x in v], float); lo = np.array([x["l"] for x in v], float)
    vol = np.array([x.get("v") or 0 for x in v], float)
    vel = [{"fecha": x["fecha"], "cierre": x["c"], "maximo": x["h"], "minimo": x["l"], "volumen": x.get("v") or 0} for x in v]
    for i in range(400, len(c) - H - 1):
        if i % 5 == 0:
            base.append(c[i + H] / c[i] - 1 - COM)
        b = vol[i - 20:i]
        if (b > 0).sum() < 15 or not b.mean():
            continue
        rel, var = vol[i] / b.mean(), c[i] / c[i - 1] - 1
        posd = (c[i] - lo[i]) / (hi[i] - lo[i]) if hi[i] > lo[i] else 0.5
        if not (rel >= 2.5 and var >= 0.02 and posd >= 0.7) or c[i] >= c[i - 252:i].max():
            continue
        pr = float(c[i])
        caida = c[i - 1] / c[i - 60:i].max() - 1
        atr = st.mean([vel[k]["maximo"] - vel[k]["minimo"] for k in range(i - 14, i)])
        dist = min(0.12, max(0.05, 2 * atr / pr))
        stop, obj = pr * (1 - dist), pr * (1 + 2 * dist)
        cs = c[i - 64:i + 1]
        r = [math.log(b_ / a_) for a_, b_ in zip(cs[:-1], cs[1:]) if a_ > 0 and b_ > 0]
        techo = pr * math.exp(st.pstdev(r) * math.sqrt(20))
        obj_r = min(obj, techo)
        ve = vel[i - 400:i]
        try:
            est = estructura.leer(ve[-300:], pr, "acciones") or {}
            f_hoy = ficha_frio.ficha(ve, pr, {"ticker": tk, "entrada": pr, "stop": stop, "objetivo": obj}, est, [], "acciones")
            f_ran = ficha_frio.ficha(ve, pr, {"ticker": tk, "entrada": pr, "stop": stop, "objetivo": obj_r}, est, [], "acciones")
        except Exception:
            continue
        out.append({"caida20": caida <= -0.20,
                    "hoy": veredicto(f_hoy), "rango": veredicto(f_ran), "sin_regla": veredicto(f_hoy, True),
                    "tiene_rango": RANGO_TXT in (f_hoy or {}).get("alertas", []),
                    "solo_rango": RANGO_TXT in (f_hoy or {}).get("alertas", []) and veredicto(f_hoy, True),
                    "r_hoy": simular(c, hi, lo, i, pr, stop, obj), "r_ran": simular(c, hi, lo, i, pr, stop, obj_r),
                    "r20": c[i + H] / pr - 1 - COM, "riesgo_pct": dist * 100, "obj_ran_pct": (obj_r / pr - 1) * 100})
    return out, base


def res(xs, k):
    if not xs:
        return "0 casos"
    r = np.array([x[k][0] for x in xs]); sal = [x[k][1] for x in xs]
    return (f"{len(xs)} casos · neto {r.mean() * 100:+.2f}% · típico {np.median(r) * 100:+.1f}% · ganan {np.mean(r > 0) * 100:.0f}% · "
            f"alarma {sal.count('alarma') / len(sal) * 100:.0f}% · objetivo {sal.count('objetivo') / len(sal) * 100:.0f}%")


a = almacen_por_defecto()
panel = (a.get("ui/panel") or {}).get("titulos") or {}
tks = sorted(tk for tk, x in panel.items() if x and x[4] == "acciones")
with ThreadPoolExecutor(8) as ex:
    datos = dict(zip(tks, ex.map(lambda t: gratis.yahoo_ohlcv(t + ".BA", "10y"), tks)))
todos, base = [], []
for tk, v in datos.items():
    o, b = casos(tk, v or [])
    todos += o; base += b
print(f"::notice::{len(datos)} acciones · día cualquiera (20 ruedas, neto): {len(base)} casos, {np.mean(base) * 100:+.2f}%, ganan {np.mean(np.array(base) > 0) * 100:.0f}%")
for nom, xs in (("TODAS", todos), ("TRAS CAÍDA 20%", [x for x in todos if x["caida20"]])):
    print(f"::notice::{nom} compras grandes, plan de HOY sin filtro: {res(xs, 'r_hoy')}")
    print(f"::notice::{nom} HOY entra: {res([x for x in xs if x['hoy']], 'r_hoy')}")
    print(f"::notice::{nom} HOY frena: {res([x for x in xs if not x['hoy']], 'r_hoy')}")
    print(f"::notice::{nom} RANGO entra: {res([x for x in xs if x['rango']], 'r_ran')}")
    print(f"::notice::{nom} RANGO frena: {res([x for x in xs if not x['rango']], 'r_ran')}")
    print(f"::notice::{nom} RANGO agrega (HOY las frenaba): {res([x for x in xs if x['rango'] and not x['hoy']], 'r_ran')}")
    print(f"::notice::{nom} SIN_REGLA entra: {res([x for x in xs if x['sin_regla']], 'r_hoy')}")
    print(f"::notice::{nom} frenadas SOLO por el rango, con plan de hoy: {res([x for x in xs if x['solo_rango']], 'r_hoy')}"
          f" | con objetivo recortado: {res([x for x in xs if x['solo_rango']], 'r_ran')}")
    rk = [x["riesgo_pct"] for x in xs]; ok = [x["obj_ran_pct"] for x in xs]
    if rk:
        print(f"::notice::{nom} alarma típica -{np.median(rk):.1f}% · objetivo recortado típico +{np.median(ok):.1f}% · "
              f"la alerta del rango aparece en {np.mean([x['tiene_rango'] for x in xs]) * 100:.0f}% de las compras grandes")
