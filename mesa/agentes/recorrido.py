"""Plan de cada posición, medido desde el precio de HOY (23/12, pedido de Clau).

Para cada acción o CEDEAR de la cartera: cuánto va ganando, cuánto queda si vende en la alarma, cuánto falta al objetivo y cuánto
hay hasta la alarma. Lo dibuja la app y lo reciben los analistas (el debate y el análisis diario).

Es un DATO, no un voto: ninguna de estas distancias está probada como señal, y el recorrido hasta el objetivo ya cuenta como
motivo en veredicto_alarma. Sumarlo otra vez repetiría el doble conteo del 09/12 (METR, NVDA). El precio de compra tampoco dice
si el papel sube o baja. No usa IOL ni guarda nada nuevo: sale de la cartera y de la proyección de la ronda.
"""
from __future__ import annotations


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v > 0 and v == v and v != float("inf") else None


def _m(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _p(x: float) -> str:
    return "$" + _m(x, 0 if float(x).is_integer() or x >= 1000 else 2)


def _s(x: float) -> str:
    return ("+" if x > 0 else "") + _m(x) + "%"


def alarma_cargada(pos: dict | None) -> float | None:
    """La alarma de venta más alta que tiene cargada la posición (en pesos). No confundir con la que la mesa SUGIERE subir."""
    pos = pos or {}
    xs = [_num(a.get("nivel")) for a in pos.get("alertas") or [] if isinstance(a, dict) and a.get("tipo") == "baja"
          and (a.get("moneda") or "ARS") == "ARS" and "cerca" not in str(a.get("nota") or "").lower()]
    xs.append(_num((pos.get("vender_en") or {}).get("baja")))  # "VENDER si cae a": también es un piso de salida
    return max((x for x in xs if x), default=None)


def medir(pos: dict | None, precio, proy: dict | None = None) -> dict | None:
    """Las cuentas del plan. Porcentajes brutos, sin comisiones."""
    pos, proy, pr = pos or {}, proy or {}, _num(precio)
    if not pr:
        return None
    compra, cant = _num(pos.get("precio")), _num(pos.get("cantidad"))
    if compra and not 0.2 < pr / compra < 5:
        compra = None  # split o carga en otra escala: no se compara
    al, origen = alarma_cargada(pos), "cargada"
    if not al:
        al, origen = _num(proy.get("piso")), "mesa"  # sin alarma cargada: el piso que usa la mesa
    if al and not 0.2 < pr / al < 5:
        al = None
    ob = _num(proy.get("objetivo"))
    out = {"precio": round(pr, 2), "compra": compra, "cantidad": cant, "alarma": al, "alarma_origen": origen if al else None,
           "objetivo": ob, "fuente_objetivo": proy.get("fuente_objetivo"), "salida": _num((pos.get("vender_en") or {}).get("sube")),
           "ganancia_pct": round((pr / compra - 1) * 100, 1) if compra else None,
           "ganancia": round((pr - compra) * cant) if compra and cant else None,
           "en_alarma_pct": round((al / compra - 1) * 100, 1) if compra and al else None,
           "en_alarma": round((al - compra) * cant) if compra and al and cant else None,
           "a_alarma_pct": round((al / pr - 1) * 100, 1) if al else None,
           "a_objetivo_pct": round((ob / pr - 1) * 100, 1) if ob else None,
           "tocada": bool(al and pr <= al)}
    # ¿un día normal la puede tocar? El rango a un mes es un desvío: el de un día es ese / raíz de 21 ruedas
    r = proy.get("rango_1m")
    out["alarma_cerca"] = None
    if al and not out["tocada"] and r and len(r) == 2 and _num(r[1]) and r[1] > pr:
        out["alarma_cerca"] = (1 - al / pr) <= 1.5 * (r[1] / pr - 1) / 21 ** 0.5
    return out


def frase(d: dict | None, con_objetivo: bool = True) -> str:
    """En criollo, para los analistas. Todo medido desde el precio de hoy."""
    if not d:
        return ""
    ps = []
    if con_objetivo and d.get("objetivo"):
        x = d["a_objetivo_pct"]
        ps.append(f"objetivo {_p(d['objetivo'])} ({_s(x)} desde hoy)" if x > 0 else f"ya pasó el objetivo ({_p(d['objetivo'])})")
    if d.get("alarma"):
        nom = "alarma de venta" if d["alarma_origen"] == "cargada" else "piso que usa la mesa (sin alarma cargada)"
        t = f"{nom} {_p(d['alarma'])} " + ("(ya la tocó" if d["tocada"] else f"({_s(d['a_alarma_pct'])} desde hoy")
        if d.get("en_alarma_pct") is not None:
            t += f"; vendiendo ahí queda {_s(d['en_alarma_pct'])} sin comisiones"
        ps.append(t + ")" + (", tan cerca que un día normal la puede tocar" if d.get("alarma_cerca") else ""))
    elif con_objetivo:
        ps.append("sin alarma de venta")
    return "; ".join(ps)
