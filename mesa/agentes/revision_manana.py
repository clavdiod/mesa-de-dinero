"""Revisión de la mañana (01/12, pedido de Clau: "todas las mañanas revisá la tenencia de acciones, CEDEARs y ONs y
revisemos qué conviene").

Corre los días hábiles a las 8:15 (antes de que abra el mercado), con lo que dejó la última ronda de ayer: precio de
cierre, alarma, objetivo, plazo, lo que dicen los agentes y las noticias de la empresa. Por cada papel dice una cosa:
MANTENER, ATENTO, REVISAR o VENDER. Criterio de Clau para posiciones a meses: solo se vende por la alarma, por llegar al
objetivo (y ahí se deja correr con la alarma más arriba), por fin de plazo o por un hecho relevante de la empresa. No hay
"asegurar ganancia" por regla. Las noticias de la empresa siempre se muestran, a favor o en contra.

No consulta precios nuevos (antes de las 11 no hay operaciones reales): todo sale del almacén.
"""
from __future__ import annotations

from datetime import date

from .seguimiento_cartera import ruedas_entre

AGENTES_NOTICIAS = ("hechos_emisor", "noticias", "mundo")


def _n(x, d=0):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _p(x):
    return _n(x, 2 if x < 100 else 0 if float(x).is_integer() else 1)


def _f(iso: str, hoy: date) -> str:
    return f"{iso[8:10]}/{iso[5:7]}" + (f"/{iso[2:4]}" if iso[:4] != str(hoy.year) else "")


def _noticias(estado: dict, tk: str) -> list[dict]:
    base = tk[:-1] if tk[-1:] in ("D", "C") else tk
    out = []
    for s in estado.get("senales") or []:
        if s.get("ticker") in (tk, base) and s.get("agente") in AGENTES_NOTICIAS and abs(s.get("direccion") or 0) and (s.get("fuerza") or 0) >= 0.3:
            out.append(s)
    for x in ((estado.get("seguimiento_cartera") or {}).get(tk) or {}).get("revision") or []:
        if isinstance(x, str) and x.startswith(("Noticias de", "Hecho relevante", "Hechos del emisor")):
            out.append({"agente": "hechos_emisor", "direccion": -1 if "contra" in x.lower() else 1, "fuerza": 0.4, "texto": x})
    vistos, unicas = set(), []
    for s in sorted(out, key=lambda s: -(s.get("fuerza") or 0)):
        k = str(s.get("texto"))[:60]
        if k not in vistos:
            vistos.add(k)
            unicas.append(s)
    return unicas[:2]


def _resumen_buffett(q: dict | None) -> str:
    from .biblioteca import resumen_buffett
    try:
        return resumen_buffett(q)
    except Exception:
        return ""


def _accion(c: dict, estado: dict, hoy: date, info: dict | None = None) -> tuple[str, int, str]:
    """(línea del papel, nivel 0 mantener / 1 atento / 2 revisar / 3 vender, grupo).
    `info` = {"debate": ..., "balance": ..., "buffett": ...} del papel (01/12): el debate alcista/bajista, el último
    balance y (02/12) lo que diría Buffett: ventaja duradera y precio. Buffett es lectura: no cambia la acción del día."""
    tk = str(c.get("ticker") or "").upper()
    pr_info = (estado.get("precios") or {}).get(tk) or {}
    seg = (estado.get("seguimiento_cartera") or {}).get(tk) or {}
    proy = (estado.get("proyeccion_cartera") or {}).get(tk) or {}
    grupo = pr_info.get("grupo") or ""
    precio = pr_info.get("ultimo") or seg.get("precio") or proy.get("precio")
    compra = float(c.get("precio") or 0)
    if not precio:
        return f"• {tk}: sin precio de ayer en la mesa.", 0, grupo
    precio = float(precio)
    res = (precio / compra - 1) * 100 if compra and 0.2 < precio / compra < 5 else None
    cab = f"{tk} {_p(precio)}" + (f" ({'+' if res >= 0 else ''}{_n(res, 1)}%)" if res is not None else "")
    if grupo not in ("acciones", "cedears") and not seg:
        return cab, 0, grupo or "renta_fija"
    bajas = [a for a in c.get("alertas") or [] if a.get("tipo") == "baja" and a.get("nivel")]
    alarmas = [float(a["nivel"]) for a in bajas]
    al = max(alarmas) if alarmas else None
    # 02/12: la alarma subida desde el cartel "Decidir" (nota "lo subiste") para asegurar ganancia no es la del plan.
    # Si es la que manda y hay una del plan más abajo, el aviso dice REVISAR (no VENDER) y muestra las dos.
    subidas = [a for a in bajas if "lo subiste" in str(a.get("nota") or "") and not a.get("dejar_correr")]
    del_plan = [float(a["nivel"]) for a in bajas if not any(a is x for x in subidas)]
    plan_al = max(del_plan) if del_plan else (float(proy["piso"]) if proy.get("piso") else None)  # piso = stop del plan
    subida = next((a for a in subidas if float(a["nivel"]) == al), None)
    obj = c.get("objetivo_idea") or seg.get("objetivo")
    vence = c.get("vence") or seg.get("vence")
    news = _noticias(estado, tk)
    mala = next((s for s in news if (s.get("direccion") or 0) < 0 and (s.get("fuerza") or 0) >= 0.4), None)
    sube = next((o.get("nivel") for o in seg.get("opciones") or [] if o.get("accion") == "subir_stop" and o.get("nivel")), None)
    largo = bool(c.get("largo_plazo"))  # 01/12: Clau decidió mantenerla (YPFD): la alarma no pide vender
    deb, bal = (info or {}).get("debate") or {}, (info or {}).get("balance") or {}
    # 01/12: un balance flojo recién presentado es un hecho de la empresa: se mira (no vende solo)
    bal_malo = bal.get("nuevo") and bal.get("veredicto") == "malo"
    if al and precio <= al and largo:
        acc, nivel = f"MANTENER (largo plazo, decidiste no vender) · está {_n((1 - precio / al) * 100, 1)}% debajo de tu alarma de revisión ({_p(al)})", 0
    elif al and precio <= al and subida and plan_al and plan_al < al and precio > plan_al:
        cuando = _f(subida.get("creada"), hoy) if subida.get("creada") else ""
        acc, nivel = (f"REVISAR: cerró debajo de la alarma que subiste{' el ' + cuando if cuando else ''} ({_p(al)}), "
                      f"pero arriba de la del plan ({_p(plan_al)}). Si no querés asegurar ganancia, volvé a la del plan"), 2
    elif al and precio <= al:
        # 03/12 (Clau: "antes de salir, análisis de todos los agentes y ok del supervisor"): la alarma sola no dice VENDER
        from .veredicto_alarma import supervisor
        op = (estado.get("opinion_cartera") or {}).get(tk) or {}
        salir_ = (["noticia en contra"] if any((s.get("direccion") or 0) < 0 for s in news) else []) \
            + (["balance flojo"] if bal.get("veredicto") == "malo" else []) + (["pesa lo bajista"] if deb.get("pesa") == "bajista" else []) \
            + (["más agentes en contra"] if len(op.get("en_contra") or []) > len(op.get("a_favor") or []) else [])
        seguir_ = (["noticia a favor"] if any((s.get("direccion") or 0) > 0 for s in news) else []) \
            + (["balance bueno"] if bal.get("veredicto") == "bueno" else []) + (["pesa lo alcista"] if deb.get("pesa") == "alcista" else []) \
            + (["más agentes a favor"] if len(op.get("a_favor") or []) > len(op.get("en_contra") or []) else [])
        sal_ = seg.get("salida") or {}
        if len(sal_.get("a_favor") or []) > len(sal_.get("en_contra") or []):
            seguir_.append("el análisis de salida ve recorrido")
        elif len(sal_.get("en_contra") or []) > len(sal_.get("a_favor") or []):
            salir_.append("el análisis de salida ve más riesgo")
        if supervisor(salir_, seguir_)["ok"]:
            acc, nivel = (f"VENDER: cerró debajo de tu alarma de {_p(al)} y el supervisor da el ok"
                          + (f" ({', '.join(salir_)})" if salir_ else " (nadie ve motivos fuertes para quedarse)"), 3)
        else:
            acc, nivel = (f"REVISAR: cerró debajo de tu alarma de {_p(al)}, pero el supervisor no da el ok para salir "
                          f"({', '.join(seguir_)}). Si baja a {_p(round(al * 0.97, 2))}, la mesa vuelve a analizar"), 2
    elif vence and vence <= hoy.isoformat() and not largo:
        acc, nivel = "REVISAR: hoy vence el plazo (decidí si salir o estirarlo)", 2
        if deb.get("pesa") == "alcista":
            acc = "REVISAR: hoy vence el plazo; en el debate pesa lo alcista: conviene estirarlo"
    elif mala:
        acc, nivel = "REVISAR: noticia de la empresa en contra", 2
    elif bal_malo:
        acc, nivel = ("ATENTO: presentó un balance flojo (largo plazo: no se vende por esto)", 1) if largo else \
            ("REVISAR: presentó un balance flojo (mirá si cambia la idea; no vende solo)", 2)
    elif obj and precio >= float(obj):
        lvl = max(x for x in (sube, al) if x) if (sube or al) else None
        acc, nivel = "LLEGÓ AL OBJETIVO: dejala correr" + (f", alarma en {_p(lvl)}" if lvl else ""), 1 if sube and al and sube > al else 0
        if sube and al and sube > al:
            acc += " (subila desde " + _p(al) + ")"
    elif al and precio <= al * 1.03 and not largo:
        acc, nivel = f"ATENTO: a {_n((precio / al - 1) * 100, 1)}% de la alarma ({_p(al)})", 1
    elif vence and ruedas_entre(hoy, date.fromisoformat(vence)) <= 2:
        acc, nivel = f"ATENTO: el plazo vence el {_f(vence, hoy)}", 1
    else:
        acc, nivel = "MANTENER" + (f" hasta el {_f(vence, hoy)}" if vence else ""), 0
        if al:
            acc += f" · alarma {_p(al)} ({_n((precio / al - 1) * 100, 1)}% abajo)"
        if obj:
            acc += f" · objetivo {_p(float(obj))} (+{_n((float(obj) / precio - 1) * 100, 1)}%)"
    extra = []
    if proy.get("rango_1m") and len(proy["rango_1m"]) == 2:
        extra.append(f"rango a un mes {_p(proy['rango_1m'][0])}-{_p(proy['rango_1m'][1])}")
    for s in news:
        extra.append(("🔴 " if (s.get("direccion") or 0) < 0 else "🟢 ") + str(s.get("texto") or "")[:140])
    if bal.get("veredicto") in ("bueno", "malo", "mixto"):
        f = bal.get("fecha")
        extra.append("📊 balance " + {"bueno": "bueno", "malo": "flojo", "mixto": "mixto"}[bal["veredicto"]]
                     + (f" ({'recién presentado, ' if bal.get('nuevo') else ''}{_f(f, hoy)})" if f else ""))
    if deb.get("pesa"):
        extra.append("⚖️ " + {"alcista": "pesa lo alcista", "bajista": "pesa lo bajista", "parejo": "alcistas y bajistas parejos"}[deb["pesa"]])
    bf = _resumen_buffett((info or {}).get("buffett"))
    if bf:
        extra.append(bf)
    linea = f"{cab}: {acc}." + (" " + ". ".join(e.rstrip(".") for e in extra) + "." if extra else "")
    return linea, nivel, grupo


def _parecidos(info: dict, renta: dict | None, tengo: set[str], hoy: date, n: int = 2) -> str:
    """01/12 (Clau): la plata de un vencimiento es suya; si quiere renovarla, algo parecido: misma moneda, con pagos
    mensuales o trimestrales primero (o una LECAP/BONCAP si es en pesos)."""
    if not renta:
        return ""
    mon = str(info.get("moneda") or "").upper()
    pesos = mon in ("ARS", "$", "PESOS") or mon.startswith("PESO")
    orden = {"mensual": 0, "trimestral": 1, "semestral": 2}
    if pesos:
        cand = list(renta.get("pesos") or []) + [x for x in renta.get("lecaps") or [] if 30 <= (x.get("dias") or 0) <= 400]
    else:
        cand = list(renta.get("ons") or []) + list(renta.get("soberanos") or [])
    cand = [x for x in cand if x.get("ticker") and str(x["ticker"]).upper() not in tengo and x.get("tir") is not None]
    cand.sort(key=lambda x: (orden.get(x.get("frecuencia"), 3), -float(x["tir"])))
    if not cand:
        return ""
    txt = lambda x: (f"{x['ticker']} ({'paga ' + x['frecuencia'] if x.get('frecuencia') in orden else x.get('tipo') or x.get('frecuencia') or ''}"
                     f", {_n(float(x['tir']), 1)}% anual" + (f", vence {_f(str(x['vence']), hoy)}" if x.get("vence") else "") + ")")
    return "si querés renovarla en algo parecido: " + ", ".join(txt(x) for x in cand[:n])


def _renta_fija(c: dict, estado: dict, hoy: date, flujos: dict, renta: dict | None = None, tengo: set[str] | None = None) -> tuple[str, int]:
    tk = str(c.get("ticker") or "").upper()
    info = flujos.get(tk) or (estado.get("flujos_bonos") or {}).get(tk) or {}
    fut = [f for f in info.get("flujos") or [] if str(f.get("fecha")) > hoy.isoformat()]
    vence = info.get("vence")
    partes = [f"{tk}: MANTENER"]
    if fut:
        partes.append(f"próximo cobro el {_f(str(fut[0]['fecha']), hoy)}")
    if info.get("tir") not in (None, ""):
        partes.append(f"rinde {_n(float(info['tir']), 1)}% anual")
    if vence and hoy.isoformat() < str(vence) <= date.fromordinal(hoy.toordinal() + 30).isoformat():
        # 01/12 (Clau): la plata del vencimiento la dispone él; no es "plata libre para oportunidades"
        partes[0] = f"{tk}: VENCE el {_f(str(vence), hoy)}"
        partes = [partes[0]] + [p for p in partes[1:] if not p.startswith("próximo cobro")]
        alt = _parecidos(info, renta, tengo or set(), hoy)
        if alt:
            partes.append(alt)
    elif vence:
        partes.append(f"vence el {_f(str(vence), hoy)}")
    return " · ".join(partes) + ".", 0


def _lista(lista: list, estado: dict, hoy: date, extras: dict | None = None) -> list[str]:
    """Lo que seguís para entrar (Mi lista): precio de ayer, cuántos agentes están a favor y en contra, y noticias."""
    out = []
    for x in lista or []:
        tk = str((x.get("ticker") if isinstance(x, dict) else x) or "").upper()
        if not tk:
            continue
        pr = (estado.get("precios") or {}).get(tk) or {}
        base = tk[:-1] if tk[-1:] in ("D", "C") else tk
        ss = [s for s in estado.get("senales") or [] if s.get("ticker") in (tk, base) and abs(s.get("direccion") or 0) and (s.get("fuerza") or 0) >= 0.3]
        fav, con = sum(1 for s in ss if s["direccion"] > 0), sum(1 for s in ss if s["direccion"] < 0)
        if fav >= con + 2:
            acc = f"MIRAR PARA ENTRAR: {fav} agentes a favor y {con} en contra (lo confirma la ronda de las 11)"
        elif con > fav:
            acc = f"ESPERAR: {con} agentes en contra y {fav} a favor"
        else:
            acc = "ESPERAR: sin señal clara para entrar" + (f" ({fav} a favor, {con} en contra)" if ss else "")
        cab = tk + (f" {_p(float(pr['ultimo']))}" if pr.get("ultimo") else "") + \
            (f" ({'+' if pr['variacion'] >= 0 else ''}{_n(pr['variacion'], 1)}% ayer)" if pr.get("variacion") is not None else "")
        news = [("🔴 " if (s.get("direccion") or 0) < 0 else "🟢 ") + str(s.get("texto") or "")[:140] for s in _noticias(estado, tk)]
        ex = (extras or {}).get(tk) or {}
        if (ex.get("balance") or {}).get("veredicto") in ("bueno", "malo", "mixto"):
            news.append("📊 balance " + {"bueno": "bueno", "malo": "flojo", "mixto": "mixto"}[ex["balance"]["veredicto"]])
        if (ex.get("debate") or {}).get("pesa"):
            news.append("⚖️ " + {"alcista": "pesa lo alcista", "bajista": "pesa lo bajista", "parejo": "alcistas y bajistas parejos"}[ex["debate"]["pesa"]])
        if _resumen_buffett(ex.get("buffett")):
            news.append(_resumen_buffett(ex.get("buffett")))
        out.append(f"🔭 {cab}: {acc}." + (" " + ". ".join(n.rstrip(".") for n in news) + "." if news else ""))
    return out


def armar(cartera: list[dict], estado: dict, hoy: date, flujos: dict | None = None, lista: list | None = None,
          extras: dict | None = None, renta: dict | None = None) -> dict | None:
    """El informe de la mañana: {texto, lineas, atencion, corto, papeles} o None si no hay cartera.
    `extras` = {ticker: {"debate": ..., "balance": ...}} (01/12): debate alcista/bajista y último balance de cada papel."""
    if not cartera:
        return None
    filas, papeles = [], []
    for c in cartera:
        tk = str(c.get("ticker") or "").upper()
        ex = (extras or {}).get(tk) or {}
        linea, nivel, grupo = _accion(c, estado, hoy, ex)
        if grupo not in ("acciones", "cedears") and not ((estado.get("seguimiento_cartera") or {}).get(str(c.get("ticker") or "").upper())):
            linea, nivel = _renta_fija(c, estado, hoy, flujos or {}, renta, {str(x.get("ticker") or "").upper() for x in cartera})
        marca = {3: "🚨 ", 2: "⚠️ ", 1: "👀 "}.get(nivel, "• ")
        filas.append((nivel, marca + linea))
        papeles.append(_papel(tk, marca + linea, nivel, ex, "cartera"))
    filas.sort(key=lambda x: -x[0])
    mirar = [l for n, l in filas if n > 0]
    tks = lambda ls: ", ".join(l.split(" ", 2)[1].rstrip(":") for l in ls)
    corto = (f"Para mirar: {tks(mirar)}. El resto, mantener." if mirar else
             f"Nada que hacer: tus {len(filas)} papeles siguen con su plan.")
    vigilar = _lista(lista or [], estado, hoy, extras)
    for x, l in zip([x for x in lista or [] if str((x.get("ticker") if isinstance(x, dict) else x) or "")], vigilar):
        tk = str(x.get("ticker") if isinstance(x, dict) else x).upper()
        papeles.append(_papel(tk, l, 0, (extras or {}).get(tk) or {}, "lista"))
    papeles.sort(key=lambda p: (p["de"] != "cartera", -p["nivel"]))
    lineas = [l for _, l in filas] + (["Tu lista para entrar:"] + vigilar if vigilar else [])
    return {"fecha": hoy.isoformat(), "ticker": "🌅 Revisión de la mañana", "tipo": "informe",
            "texto": (corto + " " + " ".join(lineas))[:6000], "lineas": lineas,
            "atencion": len(mirar), "corto": corto, "urgente": any(n >= 2 for n, _ in filas), "papeles": papeles}


def _papel(tk: str, linea: str, nivel: int, ex: dict, de: str) -> dict:
    """Detalle de un papel para la app: la línea, el debate alcista/bajista, el último balance y Buffett (02/12)."""
    from .biblioteca import frase_buffett
    from .debate_cartera import linea as linea_debate
    deb, bal, bf = ex.get("debate") or None, ex.get("balance") or None, ex.get("buffett") or None
    return {"ticker": tk, "linea": linea, "nivel": nivel, "de": de,
            "debate": ({k: deb.get(k) for k in ("alcista", "bajista", "pesa", "por_que", "fuente")} if deb else None),
            "debate_txt": linea_debate(deb) if deb else "",
            "balance": (bal.get("frase") if bal else None), "balance_veredicto": (bal.get("veredicto") if bal else None),
            "buffett": (frase_buffett(bf) or None) if bf else None, "buffett_foso": (bool(bf.get("foso")) if bf else None),
            "buffett_margen": (bf.get("margen_pct") if bf else None)}
