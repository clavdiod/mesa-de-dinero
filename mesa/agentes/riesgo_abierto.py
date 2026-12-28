"""Cuánto perderías si saltaran todas tus alarmas juntas y cuánto ganarías si todo llegara a su objetivo (27/12/2026, pedido de Clau).

Suma las cuentas de recorrido.medir (las mismas del gráfico «Mi plan») para las acciones y CEDEARs de la cartera, desde el precio de HOY
y descontando solo la comisión de vender. También dice cómo quedarías contra lo que pagaste.

SOLO INFORMA: no vota, no frena, no cambia cantidades ni alarmas, no entra al debate de la cartera ni al aviso del celular. No hay tope:
ningún límite está probado con la historia. No usa IOL, IA ni guarda nada nuevo.
Lo que no se puede contar (sin alarma, sin precio, en dólares, bonos) se nombra: nunca se supone cero.
Los logs son públicos: acá no se imprime nada de la cartera.
"""
from __future__ import annotations

from ..nucleo.config import config
from .recorrido import _m, _num, medir

GRUPOS = ("acciones", "cedears")
# 28/12: lo que midió la historia desde 2013 (rama claude/prueba-saltos-apertura). Texto fijo: el cálculo por papel no pasó la prueba.
SALTO = {"cedears": "en CEDEARs, 22 de cada 100 alarmas saltaron ya en la apertura y se vendió 1% más abajo (1 de cada 20 de esas, más de 7%)",
         "acciones": "en argentinas, 9 a 12 de cada 100, y 1,3% a 2% más abajo (1 de cada 20 de esas, más de 15%)"}


def activo() -> bool:
    return str((config().get("riesgo_abierto") or {}).get("modo") or "apagado") == "visible"


def calcular(cartera: list, precios: dict, proyeccion: dict | None = None) -> dict | None:
    """None si no hay ninguna acción o CEDEAR para medir."""
    com = float(config()["capital"]["comision_ida_vuelta_pct"]) / 2 / 100
    r = {"valor": 0.0, "n": 0, "a_alarmas": 0.0, "v_alarmas": 0.0, "a_objetivos": 0.0, "v_objetivos": 0.0, "contra_compra": 0.0, "n_compra": 0, "n_alarma": 0,
         "n_objetivo": 0, "sin_alarma": [], "piso_mesa": [], "tocadas": [], "sin_objetivo": [], "pasados": [], "faltan": [], "bonos": 0, "saltan": set()}
    for c in cartera or []:
        tk = str((c or {}).get("ticker") or "").upper()
        q = _num((c or {}).get("cantidad"))
        if not tk:
            continue
        p = precios.get(tk) or {}
        base = tk[:-1] if tk[-1:] in ("D", "C") and (precios.get(tk[:-1]) or {}).get("grupo") in GRUPOS else None
        if base or not p.get("grupo"):  # línea en dólares (la alarma está en pesos) o papel sin precio
            r["faltan"].append(tk)
            continue
        if p["grupo"] not in GRUPOS:
            r["bonos"] += 1
            continue
        d = medir(c, p.get("ultimo"), (proyeccion or {}).get(tk))
        if not d or not q:
            r["faltan"].append(tk)
            continue
        pr, al, ob = d["precio"], d["alarma"], d["objetivo"]
        neto = lambda x: q * (x * (1 - com) - pr)  # vender a x, contra lo que vale hoy
        r["n"] += 1
        r["valor"] += q * pr
        if not al:
            r["sin_alarma"].append(tk)
        else:
            r["n_alarma"] += 1
            r["v_alarmas"] += q * pr
            r["a_alarmas"] += neto(min(al, pr))  # ya tocada: se vende a lo que vale hoy, no a la alarma
            if d["tocada"]:
                r["tocadas"].append(tk)
            else:
                r["saltan"].add(p["grupo"])
            if d["alarma_origen"] == "mesa":
                r["piso_mesa"].append(tk)
            if d["compra"]:
                r["n_compra"] += 1
                r["contra_compra"] += q * (min(al, pr) * (1 - com) - d["compra"] * (1 + com))
        if not ob:
            r["sin_objetivo"].append(tk)
        elif ob <= pr:
            r["pasados"].append(tk)
        else:
            r["n_objetivo"] += 1
            r["v_objetivos"] += q * pr
            r["a_objetivos"] += neto(ob)
    return r if r["n"] or r["faltan"] else None


def _plata(x: float) -> str:
    return ("-" if x < 0 else "+") + "$" + _m(abs(x), 0)


def _lista(xs: list[str]) -> str:
    return ", ".join(sorted(set(xs)))


def lineas(r: dict | None) -> list[str]:
    if not r:
        return []
    out = []
    pct = lambda x, v: ("+" if x > 0 else "") + _m(x / v * 100) + "%"
    if r["n_alarma"]:
        t = f"🛡️ Si saltaran todas las alarmas juntas: {_plata(r['a_alarmas'])} desde hoy ({pct(r['a_alarmas'], r['v_alarmas'])} de lo que valen esos {r['n_alarma']} papeles)."
        if r["n_compra"] and r["n_compra"] == r["n_alarma"]:
            t += f" Contra lo que pagaste quedarías en {_plata(r['contra_compra'])}."
        elif r["n_compra"]:
            t += f" Contra lo que pagaste, {_plata(r['contra_compra'])} en los {r['n_compra']} que tienen precio de compra comparable."
        if r["saltan"]:
            t += " La cuenta supone vender justo en la alarma. En la historia: " + "; ".join(SALTO[g] for g in SALTO if g in r["saltan"]) + "."
        out.append(t)
    if r["n_objetivo"]:
        out.append(f"🎯 Si todo llegara a su objetivo: {_plata(r['a_objetivos'])} desde hoy ({pct(r['a_objetivos'], r['v_objetivos'])} de lo que valen esos {r['n_objetivo']} papeles).")
    ojo = []
    if r["sin_alarma"]:
        ojo.append(f"sin alarma, su pérdida no está contada: {_lista(r['sin_alarma'])}")
    if r["piso_mesa"]:
        ojo.append(f"sin alarma cargada, usé el piso de la mesa: {_lista(r['piso_mesa'])}")
    if r["tocadas"]:
        ojo.append(f"ya tocaron la alarma, los cuento al precio de hoy: {_lista(r['tocadas'])}")
    if r["pasados"]:
        ojo.append(f"ya pasaron el objetivo, no suman: {_lista(r['pasados'])}")
    if r["sin_objetivo"]:
        ojo.append(f"sin objetivo: {_lista(r['sin_objetivo'])}")
    if r["faltan"]:
        ojo.append(f"no los pude medir (sin precio, sin cantidad o en dólares): {_lista(r['faltan'])}")
    if r["bonos"]:
        ojo.append("los bonos y demás no entran")
    if ojo:
        out.append("⚠️ Ojo: " + "; ".join(ojo) + ".")
    return out


def agregar(inf: dict, cartera: list, estado: dict) -> dict:
    """Lo que llama la revisión de la mañana. Clave aparte: no toca líneas, texto ni aviso. Si falla, queda como estaba."""
    if not activo():
        return inf
    try:
        ls = lineas(calcular(cartera, estado.get("precios") or {}, estado.get("proyeccion_cartera") or {}))
        return {**inf, "riesgo_abierto": {"lineas": ls}} if ls else inf
    except Exception as ex:
        print(f"[riesgo abierto] {type(ex).__name__}")
        return inf
