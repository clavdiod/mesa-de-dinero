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


def precio_recupero(c: dict) -> float | None:
    """03/12 (Clau, BBAR: "la voy a mantener hasta recuperar, pero si el análisis de ese día es bueno para tenerla
    seguimos como con el resto"): el precio en que recupera lo que puso (compra + gastos de compra por acción).
    None si la posición no está marcada para esperar."""
    m = c.get("hasta_recuperar")
    if not m:
        return None
    if isinstance(m, (int, float)) and not isinstance(m, bool) and m > 0:
        return float(m)
    compra, cant = float(c.get("precio") or 0), float(c.get("cantidad") or 0)
    if not compra:
        return None
    return round(compra + (float(c.get("gastos_compra") or 0) / cant if cant else 0), 2)


def vender_en(c: dict, precio: float | None) -> str | None:
    """14/12 (Clau, SPCE: "avisame, decime VENDER"): Clau ya decidió salir y espera un rebote. La marca `vender_en`
    ({"sube": nivel, "baja": piso}) se mira cuando el precio llega al rebote o cae al piso. 17/12 (Clau): ahí analiza la
    mesa y el VENDER sale solo si no dice mantener (ronda._veredictos_cartera). Devuelve "sube", "baja" o None."""
    m = c.get("vender_en") or {}
    if not (m and precio):
        return None
    p = float(precio)
    if m.get("sube") and p >= float(m["sube"]):
        return "sube"
    if m.get("baja") and p <= float(m["baja"]):
        return "baja"
    return None


def esperando(c: dict, precio: float | None) -> bool:
    """La posición se mantiene sin pedir salir hasta recuperar la compra."""
    r = precio_recupero(c)
    return bool(r and precio and float(precio) < r)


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


def _motivos(tk: str, c: dict, precio: float, estado: dict | None, extras: dict | None, debate: dict | None,
             nivel: float | None = None) -> tuple[list, list, list, bool]:
    """(motivos para salir, motivos para seguir, lo que miró la mesa, hay un hecho grave de la empresa). `estado` = lo que
    dejó la ronda (senales como dicts, seguimiento_cartera, opinion_cartera, proyeccion_cartera, precios)."""
    estado, extras = estado or {}, extras or {}
    tk = str(tk).upper()
    salir, seguir, detalle = [], [], []
    op = (estado.get("opinion_cartera") or {}).get(tk) or {}
    fav, con = op.get("a_favor") or [], op.get("en_contra") or []
    from .revision import NOMBRES
    from .revision_manana import AGENTES_NOTICIAS
    if not op:  # sin la opinión armada (revisión de la mañana vieja): las señales de los agentes sobre el papel
        ss = [x for x in estado.get("senales") or [] if x.get("ticker") in (tk, _base(tk)) and (x.get("fuerza") or 0) >= 0.2
              and x.get("agente") not in AGENTES_NOTICIAS]
        fav = sorted({NOMBRES.get(x["agente"], x["agente"]) for x in ss if (x.get("direccion") or 0) > 0})
        con = sorted({NOMBRES.get(x["agente"], x["agente"]) for x in ss if (x.get("direccion") or 0) < 0})
    # 09/12 (NVDA): las noticias de la empresa se cuentan abajo como motivo propio; si también entran en "más agentes en
    # contra" (el Corresponsal está en la opinión de la cartera), un mismo titular suma dos veces.
    _nn = {NOMBRES.get(a, a) for a in AGENTES_NOTICIAS} | set(AGENTES_NOTICIAS)
    fav, con = [x for x in fav if x not in _nn], [x for x in con if x not in _nn]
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
    grave = False
    for s in _noticias(estado, tk):
        d = s.get("direccion") or 0
        grave = grave or (d < 0 and (s.get("fuerza") or 0) >= 0.5 and s.get("agente") in ("hechos_emisor", "noticias"))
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
    # 03/12 (Clau: "si recupero el 10% y puedo ganar el 20 y pico en un mes, me conviene no salir"): cuánto le ven de recorrido
    pot, obj_ = proy.get("potencial_pct"), proy.get("objetivo")
    if pot is not None and obj_:
        detalle.append(f"Recorrido que le ven: {'+' if pot >= 0 else ''}{_m(float(pot), 1)}% hasta {_p(float(obj_))}"
                       + (f" ({proy['fuente_objetivo']})" if proy.get("fuente_objetivo") else ""))
        if float(pot) >= 10:
            seguir.append(f"le ven +{_m(float(pot), 0)}% de recorrido")
        elif float(pot) <= 0:
            # 17/12 (Clau: en el objetivo, analizar si conviene mantener): pasar el objetivo del plan no es por sí solo un
            # motivo para salir; lo es si tampoco el rango normal a un mes le ve suba.
            r1_ = proy.get("rango_1m")
            if not (r1_ and len(r1_) == 2 and precio and float(r1_[1]) > precio * 1.03):
                salir.append("no le ven más recorrido")
    r1 = proy.get("rango_1m")
    if r1 and len(r1) == 2 and precio:
        detalle.append(f"Rango normal a un mes: {_p(r1[0])} a {_p(r1[1])}")
        if nivel and r1[1] < nivel:
            salir.append("ni el techo del rango a un mes vuelve a la alarma")
    if not nivel:  # 23/12: el plan de la posición como DATO del análisis diario. No vota: el recorrido ya se contó arriba
        try:
            from . import recorrido
            rec = recorrido.frase(recorrido.medir(c, precio, proy), con_objetivo=False)
            if rec:
                detalle.append("Tu plan: " + rec)
        except Exception as ex:
            print(f"[veredicto] recorrido: {type(ex).__name__}")
    # 05/12: la prueba histórica de las reglas de salida (reglas_historia) como dato para la situación del papel
    rh = estado.get("reglas_historia")
    if rh and precio and nivel:  # al sonar una alarma; el análisis diario usa el juicio de salida completo (diario)
        from .reglas_historia import situacion, dato
        d = dato(rh, ((estado.get("precios") or {}).get(tk) or {}).get("grupo"), situacion(c, precio, alarma_toco=bool(nivel)))
        if d:
            detalle.append(d)
    if debate:
        from .debate_cartera import linea
        detalle.append(linea(debate))
        # 09/12 (METR, NVDA): el debate por reglas (sin IA) sale de las mismas señales que "más agentes en contra/a favor":
        # contarlo otra vez convertía un solo analista en contra en "SALIR con ok". Solo el debate con IA (que pesa
        # también balance, proyección y fundamentos) es una opinión aparte.
        if debate.get("fuente") == "reglas":
            pass
        elif debate.get("pesa") == "alcista":
            seguir.append("en el debate pesa lo alcista")
        elif debate.get("pesa") == "bajista":
            salir.append("en el debate pesa lo bajista")
    return salir, seguir, detalle, grave


def analizar(tk: str, c: dict, precio: float, nivel: float, estado: dict | None = None, extras: dict | None = None,
             debate: dict | None = None) -> dict:
    """{ok, veredicto, texto, segunda} para una alarma de venta que tocó. `extras` = {"balance", "buffett"}."""
    tk = str(tk).upper()
    salir, seguir, detalle, _ = _motivos(tk, c, precio, estado or {}, extras or {}, debate, nivel)
    sup = supervisor(salir, seguir, bool(c.get("largo_plazo")) or esperando(c, precio))
    if esperando(c, precio) and not c.get("largo_plazo"):
        sup["frase"] = f"Decidiste mantenerla hasta recuperar tu compra ({_p(precio_recupero(c))}): la alarma te avisa, no te saca."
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
    out = {"ok": sup["ok"], "veredicto": sup["veredicto"], "corto": corto, "texto": texto, "segunda": segunda,
           "motivos_salir": salir, "motivos_seguir": seguir}
    try:  # 11/12: el auditor también revisa el ok del supervisor cuando suena una alarma
        from . import auditor
        v_ = auditor.auditar_salida(tk, c, precio, {**out, "_alarma": True, "_noticias": [d for d in detalle if "Empresa:" in d]})
        if (v_.get("auditor") or {}).get("frena"):
            v_["veredicto"], v_["ok"], v_["corto"] = "no_salir", False, "✋ Supervisor: sin ok del auditor, no salir todavía"
        v_.pop("_noticias", None), v_.pop("_alarma", None)
        out = v_
    except Exception as ex:
        print(f"[auditor] alarma {tk}: {ex}")
    return out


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


def supervisor_diario(motivos_salir: list[str], motivos_seguir: list[str], largo: bool = False, grave: bool = False,
                      recupero: float | None = None, decidido: str | None = None) -> dict:
    """03/12 (Clau: "no me interesan mis alarmas, me interesa el análisis diario de todos los analistas más las noticias"):
    sin alarma de por medio, se sale solo si hay un hecho grave de la empresa o si los motivos para salir superan
    claramente (2 o más) a los de seguir. Si no, mantener."""
    if largo:
        return {"ok": False, "veredicto": "mantener", "frase": "Posición de largo plazo que decidiste no vender."}
    if recupero:  # 03/12 (BBAR): hasta recuperar la compra no se pide salir; una noticia grave se avisa igual
        if grave:
            return {"ok": False, "veredicto": "atento",
                    "frase": f"Hay un hecho relevante de la empresa en contra: mirá si cambia la idea (decidiste esperar a {_p(recupero)})."}
        return {"ok": False, "veredicto": "mantener", "frase": f"Decidiste mantenerla hasta recuperar tu compra ({_p(recupero)})."}
    if decidido:  # 09/12 (Clau, METR y NVDA: "mantengo"): no se vuelve a pedir salir por el conteo; una noticia grave se avisa
        f = str(decidido)[:10]
        f = f"{f[8:10]}/{f[5:7]}" if len(f) == 10 else f
        if grave:
            return {"ok": False, "veredicto": "atento",
                    "frase": f"Hay un hecho relevante de la empresa en contra: mirá si cambia la idea (el {f} decidiste mantenerla)."}
        return {"ok": False, "veredicto": "mantener", "frase": f"El {f} decidiste mantenerla; la mesa avisa si aparece algo nuevo de la empresa."}
    if grave and len(motivos_salir) >= 2 and len(motivos_salir) > len(motivos_seguir):
        return {"ok": True, "veredicto": "salir", "frase": "Hay un hecho relevante de la empresa en contra y la mesa lo confirma."}
    if grave:
        return {"ok": False, "veredicto": "atento", "frase": "Hay un hecho relevante de la empresa en contra: mirá si cambia la idea."}
    if len(motivos_salir) >= len(motivos_seguir) + 2:
        return {"ok": True, "veredicto": "salir", "frase": "Los analistas y las noticias ven claramente más motivos para que baje."}
    if motivos_salir and len(motivos_salir) > len(motivos_seguir):
        return {"ok": False, "veredicto": "atento", "frase": "Hay algo más en contra que a favor, pero no alcanza para salir."}
    return {"ok": False, "veredicto": "mantener",
            "frase": ("Pesa más seguir." if motivos_seguir else "Nadie en la mesa ve motivos fuertes para salir.")}


def diario(tk: str, c: dict, precio: float, estado: dict | None = None, extras: dict | None = None,
           debate: dict | None = None, motivo: str = "") -> dict:
    """Veredicto del día de un papel tuyo, sin mirar tus alarmas: {veredicto, ok, linea, texto}."""
    tk = str(tk).upper()
    salir, seguir, detalle, grave = _motivos(tk, c, precio, estado or {}, extras or {}, debate)
    sup = supervisor_diario(salir, seguir, bool(c.get("largo_plazo")), grave,
                            precio_recupero(c) if esperando(c, precio) else None, c.get("mantener_decidido"))
    ve_ = c.get("vender_en") or {}
    if ve_.get("sube"):  # 14/12 (SPCE): decidiste salir en un rebote; mientras tanto el análisis sigue, sin contradecirte
        sup = {**sup, "frase": f"Decidiste venderla en un rebote: te aviso VENDER si llega a {_p(ve_['sube'])}"
               + (f" o si cae a {_p(ve_['baja'])}" if ve_.get("baja") else "") + ", si la mesa lo confirma. " + sup["frase"]}
    compra = float(c.get("precio") or 0)
    res = (precio / compra - 1) * 100 if compra and 0.2 < precio / compra < 5 else None
    va = f" ({'+' if res >= 0 else ''}{_m(res, 1)}%)" if res is not None else ""
    nom = {"salir": "SALIR (✅ ok del supervisor)", "atento": "ATENTO", "mantener": "MANTENER"}[sup["veredicto"]]
    linea = f"{tk} {_p(precio)}{va}: {nom}. {sup['frase']}"
    motivos = (" Para salir: " + (", ".join(salir) if salir else "nada fuerte") + "."
               + " Para seguir: " + (", ".join(seguir) if seguir else "nada fuerte") + ".")
    jz = None
    if not esperando(c, precio):  # 05/12: juicio de salida de cada día (seguir / dejar correr / estirar / salir), con la historia
        try:
            from . import reglas_historia as _rh
            from .seguimiento_cartera import ruedas_entre
            from ..nucleo.reloj import ahora
            st = estado or {}
            proy = (st.get("proyeccion_cartera") or {}).get(tk) or {}
            vence = c.get("vence") or ((st.get("seguimiento_cartera") or {}).get(tk) or {}).get("vence")
            hoy = ahora().date()
            rv = None
            if vence:
                from datetime import date as _d
                v_ = _d.fromisoformat(str(vence)[:10])
                rv = ruedas_entre(hoy, v_) if v_ >= hoy else 0
            jz = _rh.juicio(st.get("reglas_historia"), c, precio, ((st.get("precios") or {}).get(tk) or {}).get("grupo"),
                            sup["veredicto"], (debate or {}).get("pesa"), proy.get("potencial_pct"), rv, st.get("juicios_eval"))
        except Exception as ex:
            print(f"[veredicto] juicio de salida {tk}: {ex}")
    texto = (motivo + " " if motivo else "") + linea + motivos + (" " + jz["frase"] if jz else "") + (
        " Lo que miró la mesa: " + " · ".join(x.rstrip(".") for x in detalle) + "." if detalle else "")
    out = {"ticker": tk, "veredicto": sup["veredicto"], "ok": sup["ok"], "linea": linea, "texto": texto.strip(),
           "motivos_salir": salir, "motivos_seguir": seguir, "juicio": jz}
    # 11/12 (Clau: "un auditor que esté controlando al supervisor por alguna regla que se le pase"): todo salir pasa por
    # el auditor antes de llegarte, venga de la ronda, de la revisión de la mañana o del aviso de cierre.
    try:
        from . import auditor
        st_ = estado or {}
        proy_ = (st_.get("proyeccion_cartera") or {}).get(tk) or {}
        out = auditor.auditar_salida(tk, c, precio, {**out, "_noticias": [d for d in detalle if "Empresa:" in d],
                                                     "_potencial": proy_.get("potencial_pct"),
                                                     "_vence": ((st_.get("seguimiento_cartera") or {}).get(tk) or {}).get("vence")})
        for k_ in ("_noticias", "_potencial", "_vence"):
            out.pop(k_, None)
    except Exception as ex:
        print(f"[auditor] salida {tk}: {ex}")
    return out
