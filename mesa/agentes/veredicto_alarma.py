"""Antes de decir "salir" cuando suena una alarma de venta de tu cartera (03/12, pedido de Clau: "antes de salir merece
un análisis detallado de todos los agentes y ok del supervisor, y aviso con o sin ok, pero no salir y listo").

Hasta el 03/12 la alarma de venta mandaba su nota tal cual ("Stop (lo subiste el 03/12): salir."). Ahora, cuando suena:
1. Se junta lo que dice TODA la mesa del papel en ese momento: los agentes (a favor / en contra), las noticias y hechos de
   la empresa, el último balance (analista de balances), lo que diría Buffett, la proyección a un mes y el debate
   alcista/bajista (con IA si hay, una consulta; si no, por reglas).
2. El supervisor mira todo y da (o no) el ok para salir:
   - con ok: la alarma tocó y los agentes no ven más motivos para quedarse que para salir → "salir".
   - sin ok: la alarma tocó pero pesa claramente seguir (más motivos a favor que en contra) → "no salir todavía",
     y la mesa vuelve a analizar si baja hasta la segunda línea (3% debajo de la alarma).
   - posiciones de largo plazo (decidiste no venderlas, como YPFD): nunca "salir".
3. El aviso llega SIEMPRE, con ok o sin ok, y explica el veredicto en palabras simples.

Criterio de Clau: las posiciones a meses se venden por alarma, objetivo, fin de plazo o hecho relevante; nunca para
asegurar ganancia por regla; las noticias de la empresa siempre importan.
"""
from __future__ import annotations

SEGUNDA_LINEA = 0.97  # sin ok del supervisor, se vuelve a analizar si baja 3% más


def _m(x, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _p(x) -> str:
    return _m(x, 0 if float(x).is_integer() and abs(x) >= 100 else 2)


def _base(tk: str) -> str:
    return tk[:-1] if tk[-1:] in ("D", "C") and len(tk) > 3 else tk


def _noticias(estado: dict, tk: str) -> list[dict]:
    try:
        from .revision_manana import _noticias as n
        return n(estado, tk)
    except Exception:
        return []


def supervisor(motivos_salir: list[str], motivos_seguir: list[str], largo: bool = False) -> dict:
    """El ok del supervisor. La alarma ya es un motivo para salir (es del plan): sin ok solo si seguir pesa CLARAMENTE más."""
    if largo:
        return {"ok": False, "veredicto": "mantener",
                "frase": "Es una posición de largo plazo que decidiste no vender: la alarma te avisa, no te saca."}
    if len(motivos_seguir) >= len(motivos_salir) + 2:
        return {"ok": False, "veredicto": "no_salir",
                "frase": "La alarma tocó, pero la mesa ve claramente más motivos para que siga que para que baje."}
    return {"ok": True, "veredicto": "salir",
            "frase": ("Tocó la alarma del plan y los agentes ven más motivos para que baje." if motivos_salir else
                      "Tocó la alarma del plan y nadie en la mesa ve un motivo fuerte para quedarse.")}


def analizar(tk: str, c: dict, precio: float, nivel: float, estado: dict | None = None, extras: dict | None = None,
             debate: dict | None = None) -> dict:
    """{ok, veredicto, texto, segunda} para una alarma de venta que tocó. `estado` = lo que dejó la ronda (senales como
    dicts, seguimiento_cartera, opinion_cartera, proyeccion_cartera, precios). `extras` = {"balance", "buffett"}."""
    estado, extras = estado or {}, extras or {}
    tk = str(tk).upper()
    salir, seguir, detalle = [], [], []
    op = (estado.get("opinion_cartera") or {}).get(tk) or {}
    fav, con = op.get("a_favor") or [], op.get("en_contra") or []
    if fav or con:
        detalle.append(f"Agentes: {len(fav)} a favor" + (f" ({', '.join(fav[:3])})" if fav else "")
                       + f", {len(con)} en contra" + (f" ({', '.join(con[:3])})" if con else ""))
        if len(con) > len(fav):
            salir.append("más agentes en contra")
        elif len(fav) > len(con):
            seguir.append("más agentes a favor")
    sal = ((estado.get("seguimiento_cartera") or {}).get(tk) or {}).get("salida") or {}
    sf, sc = sal.get("a_favor") or [], sal.get("en_contra") or []
    if sf or sc:
        # el analista de salida (MACD, gráfico, recorrido, volumen...) de esta misma ronda
        detalle.append("Análisis de salida: " + (f"a favor de seguir: {'; '.join(sf[:3])}" if sf else "nada a favor de seguir")
                       + (f"; en contra: {'; '.join(sc[:3])}" if sc else ""))
        if len(sf) > len(sc):
            seguir.append("el análisis de salida ve recorrido")
        elif len(sc) > len(sf):
            salir.append("el análisis de salida ve más riesgo")
    for s in _noticias(estado, tk):
        d = s.get("direccion") or 0
        detalle.append(("🔴 " if d < 0 else "🟢 ") + "Empresa: " + str(s.get("texto") or "")[:140])
        (salir if d < 0 else seguir).append("noticia de la empresa " + ("en contra" if d < 0 else "a favor"))
    bal = extras.get("balance") or {}
    if bal.get("veredicto") in ("bueno", "malo"):
        detalle.append("📊 Balance: " + str(bal.get("frase") or bal["veredicto"])[:160])
        (seguir if bal["veredicto"] == "bueno" else salir).append(f"balance {'bueno' if bal['veredicto'] == 'bueno' else 'flojo'}")
    bf = extras.get("buffett")
    if bf:
        try:
            from .biblioteca import resumen_buffett
            r = resumen_buffett(bf)
            if r:
                detalle.append(r)
        except Exception:
            pass  # Buffett es lectura de fondo: no suma ni resta para la salida de hoy
    proy = (estado.get("proyeccion_cartera") or {}).get(tk) or {}
    r1 = proy.get("rango_1m")
    if r1 and len(r1) == 2 and precio:
        detalle.append(f"Rango normal a un mes: {_p(r1[0])} a {_p(r1[1])}")
        if r1[1] < nivel:
            salir.append("ni el techo del rango a un mes vuelve a la alarma")
    if debate:
        from .debate_cartera import linea
        detalle.append(linea(debate))
        if debate.get("pesa") == "alcista":
            seguir.append("en el debate pesa lo alcista")
        elif debate.get("pesa") == "bajista":
            salir.append("en el debate pesa lo bajista")
    sup = supervisor(salir, seguir, bool(c.get("largo_plazo")))
    compra = float(c.get("precio") or 0)
    res = (precio / compra - 1) * 100 if compra and 0.2 < precio / compra < 5 else None
    va = f" Vas {'+' if res >= 0 else ''}{_m(res, 1)}% de tu compra ({_p(compra)})." if res is not None else ""
    segunda = round(nivel * SEGUNDA_LINEA, 2) if sup["veredicto"] == "no_salir" else None
    corto = {"salir": "✅ Supervisor: ok para salir", "mantener": "🧑‍⚖️ Supervisor: mantener (largo plazo)",
             "no_salir": "✋ Supervisor: sin ok, no salir todavía"}[sup["veredicto"]]
    cab = sup["frase"] + (f" Si baja a {_p(segunda)}, la mesa vuelve a analizar y te avisa." if segunda else "")
    motivos = ""
    if salir or seguir:
        motivos = (" Para salir: " + (", ".join(salir) if salir else "solo la alarma") + "."
                   + " Para seguir: " + (", ".join(seguir) if seguir else "nada fuerte") + ".")
    texto = cab + va + motivos + (" Lo que miró la mesa: " + " · ".join(x.rstrip(".") for x in detalle) + "." if detalle else
                                  " La mesa no tiene opiniones de los agentes sobre este papel en esta ronda.")
    return {"ok": sup["ok"], "veredicto": sup["veredicto"], "corto": corto, "texto": texto, "segunda": segunda,
            "motivos_salir": salir, "motivos_seguir": seguir}


def armar_debate(tk: str, c: dict, estado: dict, extras: dict | None, ia=None) -> dict | None:
    """Debate alcista/bajista del papel en este momento (una consulta de IA si hay; si no, por reglas)."""
    try:
        from . import debate_cartera
        fund = ""
        if (extras or {}).get("buffett"):
            from .biblioteca import frase_buffett
            fund = frase_buffett(extras["buffett"])
        return debate_cartera.armar([(tk, c)], estado, {tk: (extras or {}).get("balance")} if (extras or {}).get("balance") else None,
                                    {tk: fund} if fund else None, ia).get(str(tk).upper())
    except Exception as ex:
        print(f"[veredicto alarma] debate {tk}: {ex}")
        return None


def extras_de(almacen, tk: str, hoy) -> dict:
    """Último balance y Buffett del papel (lo que ya está guardado; balances refresca solo si hace falta)."""
    out = {}
    if almacen is None:
        return out
    try:
        from . import balances
        out["balance"] = balances.actualizar(almacen, [tk], hoy, maximo=1).get(str(tk).upper())
    except Exception as ex:
        print(f"[veredicto alarma] balance {tk}: {ex}")
    try:
        from .biblioteca import buffett_de
        out["buffett"] = buffett_de(almacen, tk)
    except Exception:
        pass
    return out
