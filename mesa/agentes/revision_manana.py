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


def de_la_empresa(s: dict) -> bool:
    """11/12 (YPFD y GGAL "noticia de la empresa en contra" por el sacudón de EE.UU.): el Corresponsal (agente "mundo")
    también firma temas del país o del mundo sobre cada papel ligado. Eso es contexto, no una noticia de la empresa:
    cuenta solo si su tema es de la empresa (empresa_hecho, empresa_rumor) o la búsqueda de noticias del papel."""
    if s.get("agente") != "mundo":
        return True
    d = s.get("datos") or {}
    temas = [t for t in (d.get("temas") or [d.get("tema")]) if t]
    if not temas:
        return True  # señal vieja sin tema: como antes
    return any(str(t).startswith("empresa") or t == "papel" for t in temas)


def _contexto(estado: dict, tk: str) -> list[dict]:
    """Temas del país o del mundo que el Corresponsal liga al papel (no votan como noticia de la empresa)."""
    base = tk[:-1] if tk[-1:] in ("D", "C") else tk
    return [s for s in estado.get("senales") or [] if s.get("ticker") in (tk, base) and s.get("agente") == "mundo"
            and abs(s.get("direccion") or 0) and (s.get("fuerza") or 0) >= 0.3 and not de_la_empresa(s)][:1]


def _noticias(estado: dict, tk: str) -> list[dict]:
    base = tk[:-1] if tk[-1:] in ("D", "C") else tk
    out = []
    for s in estado.get("senales") or []:
        if s.get("ticker") in (tk, base) and s.get("agente") in AGENTES_NOTICIAS and abs(s.get("direccion") or 0) and (s.get("fuerza") or 0) >= 0.3 \
                and de_la_empresa(s):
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
    from .veredicto_alarma import esperando, precio_recupero
    espera = esperando(c, precio)  # 03/12 (BBAR): la mantiene hasta recuperar la compra
    largo = largo or espera
    deb, bal = (info or {}).get("debate") or {}, (info or {}).get("balance") or {}
    # 01/12: un balance flojo recién presentado es un hecho de la empresa: se mira (no vende solo)
    bal_malo = bal.get("nuevo") and bal.get("veredicto") == "malo"
    # 03/12 (Clau: "no me interesan mis alarmas, me interesa el análisis diario de todos los analistas más las noticias"):
    # el VENDER sale del análisis de todos los analistas y noticias con ok del supervisor, no de la alarma.
    from .veredicto_alarma import diario
    ver = diario(tk, c, precio, estado, {"balance": bal, "buffett": (info or {}).get("buffett")}, deb or None)
    if ver["veredicto"] == "salir" and not largo:
        acc, nivel = "VENDER (✅ ok del supervisor): " + ver["linea"].split(". ", 1)[1].rstrip("."), 3
        if ver["motivos_salir"]:
            acc += f" ({', '.join(ver['motivos_salir'])})"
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
        acc, nivel = "LLEGÓ AL OBJETIVO: dejala correr", 0
    elif ver["veredicto"] == "atento":
        acc, nivel = f"ATENTO: {ver['linea'].split('. ', 1)[1].rstrip('.')} ({', '.join(ver['motivos_salir'])})", 1
    elif vence and ruedas_entre(hoy, date.fromisoformat(vence)) <= 2:
        acc, nivel = f"ATENTO: el plazo vence el {_f(vence, hoy)}", 1
    else:
        acc, nivel = (f"MANTENER hasta recuperar tu compra ({_p(precio_recupero(c))}, decidiste esperar)" if espera else
                      "MANTENER (largo plazo, decidiste no vender)" if largo else "MANTENER" + (f" hasta el {_f(vence, hoy)}" if vence else "")), 0
        if ver["motivos_seguir"] and not largo:
            acc += f" ({', '.join(ver['motivos_seguir'])})"
        if obj:
            acc += f" · objetivo {_p(float(obj))} (+{_n((float(obj) / precio - 1) * 100, 1)}%)"
    extra = []
    if proy.get("rango_1m") and len(proy["rango_1m"]) == 2:
        extra.append(f"rango a un mes {_p(proy['rango_1m'][0])}-{_p(proy['rango_1m'][1])}")
    for s in news:
        extra.append(("🔴 " if (s.get("direccion") or 0) < 0 else "🟢 ") + str(s.get("texto") or "")[:140])
    for s in _contexto(estado, tk):
        extra.append("🌎 Contexto (no es de la empresa): " + str(s.get("texto") or "")[:120])
    if bal.get("veredicto") in ("bueno", "malo", "mixto"):
        f = bal.get("fecha")
        extra.append("📊 balance " + {"bueno": "bueno", "malo": "flojo", "mixto": "mixto"}[bal["veredicto"]]
                     + (f" ({'recién presentado, ' if bal.get('nuevo') else ''}{_f(f, hoy)})" if f else ""))
    if deb.get("pesa"):
        extra.append("⚖️ " + {"alcista": "pesa lo alcista", "bajista": "pesa lo bajista", "parejo": "alcistas y bajistas parejos"}[deb["pesa"]])
    bf = _resumen_buffett((info or {}).get("buffett"))
    if bf:
        extra.append(bf)
    aud = ver.get("auditor") or {}  # 11/12: el auditor frenó o marcó el salir del supervisor
    if aud.get("hallazgos"):
        extra.append(("🕵️ Auditor frenó el VENDER: " if aud.get("frena") else "🕵️ Auditor: ") + "; ".join(aud["hallazgos"]))
    jz = ver.get("juicio")  # 05/12: juicio de salida del día con lo que dice la historia (no vende nada)
    if jz and not largo:
        extra.append(jz["frase"])
        if info is not None:
            info["_juicio"] = {"ticker": tk, "juicio": jz["juicio"], "precio": precio, "grupo": grupo}
    linea = f"{cab}: {acc}." + (" " + ". ".join(e.rstrip(".") for e in extra) + "." if extra else "")
    return linea, nivel, grupo


def _parecidos(info: dict, renta: dict | None, tengo: set[str], hoy: date, n: int = 2) -> str:
    """01/12 (Clau): la plata de un vencimiento es suya; si quiere renovarla, algo parecido: misma moneda, con pagos
    mensuales o trimestrales primero (o una LECAP/BONCAP si es en pesos)."""
    if not renta:
        return ""
    mon = str(info.get("moneda") or "").upper()
    pesos = mon in ("ARS", "$", "PESOS") or mon.startswith("PESO")
    orden = {"mensual": 0, "trimestral": 1, "cuatrimestral": 2, "semestral": 2}
    if pesos:
        cand = list(renta.get("pesos") or []) + [x for x in renta.get("lecaps") or [] if 30 <= (x.get("dias") or 0) <= 400]
    else:
        cand = list(renta.get("ons") or []) + list(renta.get("soberanos") or [])
    cand = [x for x in cand if x.get("ticker") and str(x["ticker"]).upper() not in tengo and x.get("tir") is not None]
    cand.sort(key=lambda x: (bool((x.get("noticias") or {}).get("grave")), orden.get(x.get("frecuencia"), 3), -float(x["tir"])))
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
    filas, papeles, juicios = [], [], []
    for c in cartera:
        tk = str(c.get("ticker") or "").upper()
        ex = dict((extras or {}).get(tk) or {})
        linea, nivel, grupo = _accion(c, estado, hoy, ex)
        if ex.get("_juicio"):
            juicios.append(ex["_juicio"])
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
    # 11/12: lo que ya compraste no sigue en "Tu lista para entrar" (VIST aparecía dos veces)
    _tengo = {str(c.get("ticker") or "").upper() for c in cartera}
    lista = [x for x in lista or [] if str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() not in _tengo]
    vigilar = _lista(lista, estado, hoy, extras)
    for x, l in zip([x for x in lista or [] if str((x.get("ticker") if isinstance(x, dict) else x) or "")], vigilar):
        tk = str(x.get("ticker") if isinstance(x, dict) else x).upper()
        papeles.append(_papel(tk, l, 0, (extras or {}).get(tk) or {}, "lista"))
    papeles.sort(key=lambda p: (p["de"] != "cartera", -p["nivel"]))
    lineas = [l for _, l in filas] + (["Tu lista para entrar:"] + vigilar if vigilar else [])
    return {"fecha": hoy.isoformat(), "ticker": "🌅 Revisión de la mañana", "tipo": "informe",
            "texto": (corto + " " + " ".join(lineas))[:6000], "lineas": lineas,
            "atencion": len(mirar), "corto": corto, "urgente": any(n >= 2 for n, _ in filas), "papeles": papeles,
            "juicios": juicios}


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
            "buffett_margen": (bf.get("margen_pct") if bf else None),
            "exigido": ex.get("exigido") or None}  # 24/12: solo para leer, no cambia la acción
