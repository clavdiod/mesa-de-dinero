"""23/12/2026: cuánto comprar sin concentrar de más ni quedar atrapado en un papel que opera poco.

1. Tope por posición en el Comité. La cantidad sale de lo que se arriesga (1R / distancia al stop): con un stop cercano
   daba compras muy grandes. Las posiciones a meses y las compras grandes ya tenían tope; el Comité no.
2. Tu orden contra lo que ese papel opera en un día típico (mediana de las últimas 20 ruedas con volumen, para que un
   solo día raro no la infle). SOLO AVISA: no frena ni cambia la cantidad. Los umbrales (2% y 5%) salen de la historia:
   13.641 salidas por alarma en 210 papeles de BYMA, 2013-2026 (scripts/probar_liquidez.py, rama claude/prueba-liquidez).
   La prueba no ve el efecto de la propia orden ni las puntas de cada época: el costo real es mayor.
3. 31/12/2026 (Clau): cuánto cuesta entrar y salir hoy (comisión + diferencia entre puntas), a la vista en la tarjeta.
   SOLO INFORMA. Usa las puntas que ya trajo el panel en la ronda: no gasta consultas de IOL.
"""
from __future__ import annotations

import statistics as st

from ..nucleo.config import config
from ..nucleo.simulacion import _factor, _moneda, _tc

TOPE_PCT = 25.0       # % del capital por posición si no hay uno cargado (el pedido el 20/11)
MAX_PCT_OPERADO = 2.0
MAX_PCT_FUERTE = 5.0
RUEDAS = 20
MIN_RUEDAS = 10
# el volumen de estas velas no es el de BYMA: MAE es otro mercado; eeuu_x_ccl es Nueva York en pesos
FUENTES_AJENAS = ("mae", "eeuu_x_ccl")


def _n(x: float, d: int = 0) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tope_cantidad(ctx, tk: str, cantidad: int | None, entrada: float, cap: dict) -> tuple[int | None, str | None]:
    """(cantidad que entra en el tope por posición, explicación si se recortó)."""
    monto = float(cap.get("monto_ars") or 0)
    if not cantidad or not entrada or not monto:
        return cantidad, None
    t = ctx.titulo(tk) or {}
    mon = _moneda(tk, t)
    tc = _tc(ctx, mon)
    if mon == "USD" and tc <= 1:
        return cantidad, "No se pudo controlar el tope por posición: falta el dólar MEP."
    pct = float(cap.get("tope_posicion_pct") or TOPE_PCT)
    maximo = int(monto * pct / 100 / (entrada * _factor(t.get("grupo")) * tc))
    if cantidad <= maximo:
        return cantidad, None
    if maximo <= 0:
        return 0, f"Una sola unidad ya pasa el tope de {_n(pct)}% del capital por posición."
    return maximo, f"Cantidad recortada de {_n(cantidad)} a {_n(maximo)}: tope de {_n(pct)}% del capital por posición."


def liquidez(velas: list[dict] | None, cantidad: int | None, hoy: str | None = None) -> dict | None:
    """Tu cantidad contra la mediana de nominales por rueda. Compara nominales con nominales: no importa la moneda ni
    si cotiza cada 100. None si no hay cantidad que comparar."""
    if not cantidad:
        return None
    vols = [float(v["volumen"]) for v in velas or [] if v.get("volumen") and v.get("fuente") not in FUENTES_AJENAS
            and (not hoy or str(v.get("fecha") or "") < hoy)][-RUEDAS:]
    if len(vols) < MIN_RUEDAS:
        return {"pct": None, "alerta": False,
                "texto": f"Liquidez: sin dato suficiente ({len(vols)} ruedas con volumen). Mirá cuánto opera antes de comprar."}
    tipico = st.median(vols)
    pct = cantidad / tipico * 100
    c = config().get("riesgo") or {}
    tope, fuerte = float(c.get("max_pct_operado", MAX_PCT_OPERADO)), float(c.get("max_pct_operado_fuerte", MAX_PCT_FUERTE))
    if pct <= tope:
        como = "menos de 0,1%" if pct < 0.1 else f"{_n(pct, 1)}%"
        return {"pct": round(pct, 3), "alerta": False, "texto": f"Liquidez: tu orden es {como} de lo que opera en un día típico."}
    menos = f"Para quedar en {_n(tope)}% serían {_n(int(tipico * tope / 100))} unidades."
    if pct >= fuerte:
        return {"pct": round(pct, 3), "alerta": True, "fuerte": True,
                "texto": f"MUY POCA LIQUIDEZ: tu orden es {_n(pct, 1)}% de lo que opera en un día típico. En la historia, desde "
                         f"{_n(fuerte)}%, al menos 3 de cada 10 veces la orden pesaba más del 10% de lo operado el día de salir: "
                         f"podés no lograr vender al precio de la alarma. {menos}"}
    return {"pct": round(pct, 3), "alerta": True, "fuerte": False,
            "texto": f"Ojo, liquidez: tu orden es {_n(pct, 1)}% de lo que opera en un día típico. Salir rápido puede costarte precio. {menos}"}


def anotar(ctx, p: dict, hoy: str | None = None) -> dict:
    """Agrega p['liquidez'] a una propuesta (Comité o posición a meses)."""
    x = liquidez(ctx.cache.velas(p["ticker"]) if ctx.cache else [], p.get("cantidad_sugerida"), hoy)
    return {**p, "liquidez": x} if x else p


def costo_puntas(ctx, p: dict) -> dict:
    """Lo que se pierde comprando a la punta vendedora y vendiendo enseguida a la compradora, más la comisión."""
    from ..nucleo.calc import spread_pct
    tk, cant = p["ticker"], p.get("cantidad_sugerida")
    t = ctx.titulo(tk) or {}
    com = float(config()["capital"]["comision_ida_vuelta_pct"])
    sp = spread_pct(t, getattr(ctx, "hora", None))
    if sp is None:
        return {"spread_pct": None, "costo_pct": None, "alerta": False,
                "texto": f"Entrar y salir cuesta {_n(com, 1)}% de comisión más la diferencia entre puntas, que ahora no se pudo leer: "
                         "mirala en tu broker antes de poner la orden."}
    costo = com + sp
    plata = ""
    if cant and _moneda(tk, t) != "USD":
        plata = f", unos ${_n(cant * t['venta'] * _factor(t.get('grupo')) * costo / 100)} en tu orden"
    txt = f"Entrar y salir hoy te cuesta {_n(costo, 1)}%{plata}: {_n(com, 1)}% de comisión y {_n(sp, 1)}% por las puntas."
    en_punta = ((t.get("puntas_venta") or [{}])[0]).get("cantidad") or 0
    corta = bool(cant and en_punta and cant > en_punta)
    if corta:
        txt += f" A ese precio venden {_n(en_punta)} y tu orden es de {_n(cant)}: usá orden límite, el resto puede salir más caro."
    return {"spread_pct": sp, "costo_pct": round(costo, 2), "alerta": corta, "texto": txt}


def anotar_costo(ctx, p: dict) -> dict:
    """Agrega p['costo_puntas']. No toca el plan, la cantidad ni la decisión."""
    return {**p, "costo_puntas": costo_puntas(ctx, p)}
