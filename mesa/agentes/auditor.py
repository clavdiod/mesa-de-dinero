"""🕵️ Auditor de reglas: controla al supervisor, al Comité y a la línea de posiciones ANTES de que algo te llegue.

11/12/2026 (Clau: "poné un auditor que esté controlando al supervisor por alguna regla que se le pase"). En dos semanas se
pasaron reglas que la mesa ya tenía, cada una arreglada en su lugar:
- propuestas que la propia ficha en frío o el debate rechazaban (YPFD/SLV, PR #66);
- cuatro papeles del mismo tema = una sola apuesta (chips/IA, PR #67);
- BBAR comprada con riesgo país arriba del tope y balance malo (PR #41);
- noticias del país tomadas como de la empresa, ratio de SNDK y precios en otra escala (TTD26) (PR #68);
- plazos de 3 meses cargados como de 20 ruedas (PR #69);
- VENDER falsos por alarmas o conteos dobles (PAMP/EDN/IREN #32, NBIS #33, DGCU2 #37, METR/NVDA #59).

El auditor no opina del mercado: vuelve a pasar TODAS esas reglas, juntas, por cada propuesta de compra y por cada
"salir/vender", sea cual sea el camino por el que se armó. Si una regla no se cumple:
- grave: frena (la propuesta no sale; el salir pasa a ATENTO) y queda anotado;
- marca: sale igual, con la observación del auditor en el texto.
Todo hallazgo se guarda en auditor/hallazgos: se ve en La oficina y entra al informe de aprendizaje de los viernes.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

CLAVE = "auditor/hallazgos"
MAX_GUARDADOS = 400
_PENDIENTES: list[dict] = []  # lo que se encontró en esta corrida; volcar() lo guarda una sola vez

NOMBRE_REGLA = {
    "ficha_cara": "Ficha en frío dice entrada cara",
    "debate_evitar": "El debate de hoy dice evitar",
    "tema": "Más de dos papeles del mismo tema",
    "riesgo_pais": "Riesgo país arriba del tope (bancos/soberanos)",
    "noticia_contra": "Noticia fuerte de la empresa en contra",
    "plan": "Plan incoherente (entrada, stop, objetivo o plazo)",
    "precio_lejos": "Precio de hoy lejos de la entrada del plan",
    "ya_tenes": "Ya está en tu cartera",
    "largo_plazo": "Posición de largo plazo (no se vende)",
    "recuperar": "Decidiste esperar a recuperar la compra",
    "decidido": "Ya decidiste mantenerla",
    "datos": "Datos de la cartera que no cierran (escala, split)",
    "doble_conteo": "Un mismo motivo contado dos veces",
    "noticia_pais": "Noticia del país contada como de la empresa",
    "plazo": "Salir por plazo que todavía no vence",
    "suba": "Salir al vencer con proyección de suba",
    "sin_motivos": "Salir sin motivos de los analistas",
    "colas_ruido": "Colas: stop dentro del ruido normal",
    "colas_stop": "Colas: el stop es mucho más probable que el objetivo",
    "colas_tamano": "Colas: cantidad más grande de lo que aguanta la cola",
    "colas_venta_ruido": "Colas: la caída está dentro del ruido normal",
}

# 15/12 (Clau: "que el auditor use también estos análisis"): el Analista de Colas (valores extremos) en el auditor.
# Por ahora sus reglas MARCAN (no frenan): quedan anotadas en auditor/hallazgos y el informe de los viernes mide si
# los marcados salieron peor. Si lo confirma, se pasan a graves. La ronda y el cierre cargan de dónde sacar las velas.
FUENTE_VELAS = None  # función ticker -> velas (CacheHistorico.velas)


def _colas_papel(tk: str, precio: float | None) -> dict | None:
    if not FUENTE_VELAS or not precio:
        return None
    try:
        from .colas import analizar
        c = [v["cierre"] for v in FUENTE_VELAS(tk) or [] if v.get("cierre")] + [float(precio)]
        return analizar(tk, c, caminos=4000)
    except Exception as ex:
        print(f"[auditor] colas {tk}: {ex}")
        return None

# titulares de país o del mundo: si el único motivo para salir es "noticia de la empresa" y suena a esto, no es de la empresa
_PAIS = re.compile(r"(riesgo pa[ií]s|\bfed\b|reserva federal|tasas? (de )?(ee\.? ?uu|estados unidos)|aranceles?|elecciones|"
                   r"\bfmi\b|d[oó]lar (oficial|blue|mep|ccl)|inflaci[oó]n|bcra|banco central|wall street|merval|sacud[oó]n|"
                   r"gobierno nacional|congreso|milei|caputo|recesi[oó]n)", re.I)


def _base(tk: str) -> str:
    tk = str(tk or "").upper()
    return tk[:-1] if tk[-1:] in ("D", "C") and len(tk) > 3 else tk


def _hallazgo(tipo: str, tk: str, regla: str, texto: str, grave: bool, quien: str, hoy_s: str, hora: str = "") -> dict:
    return {"fecha": hoy_s, "hora": hora, "tipo": tipo, "ticker": str(tk).upper(), "regla": regla,
            "nombre": NOMBRE_REGLA.get(regla, regla), "texto": texto, "grave": grave,
            "accion": ("frenó" if grave else "marcó"), "de": quien}


# ------------------------------------------------------------------------------------------------ propuestas de compra
def revisar_propuesta(p: dict, hoy: date, debates: dict | None = None, tomados: list[str] | None = None,
                      riesgo_pais: float | None = None, tope_rp: float | None = None,
                      senales: list[dict] | None = None, cartera: list[dict] | None = None,
                      capital_ars: float | None = None) -> list[dict]:
    """Hallazgos de una propuesta de compra (Comité o línea de posiciones). `tomados` = tickers de la cartera y de las
    propuestas abiertas de estos días (sin la propia). `senales` = señales de la ronda como dicts."""
    hoy_s = hoy.isoformat()
    tk = str(p.get("ticker") or "").upper()
    quien = "posiciones" if p.get("linea") == "posicion" else "comite"
    hora = p.get("hora") or ""
    out = []

    def h(regla, texto, grave=True):
        out.append(_hallazgo("propuesta", tk, regla, texto, grave, quien, hoy_s, hora))

    # 1) la ficha en frío del propio papel (YPFD/SLV 11/12; TSM, VIST, IBIT, BBAR "cara" en noviembre)
    ficha = p.get("ficha_frio") or {}
    if ficha.get("veredicto") == "cara":
        h("ficha_cara", "La ficha en frío dice entrada cara: " + "; ".join((ficha.get("entrada_cara") or [])[:1]))
    # 2) el debate de hoy (YPFD 11/12: "Evitar, 0 a favor y 3 en contra")
    deb = (debates or {}).get(tk) or (debates or {}).get(_base(tk)) or {}
    sup = (deb.get("supervisor") or {}) if deb.get("fecha") == hoy_s else {}
    if sup.get("veredicto") == "evitar":
        h("debate_evitar", "El debate de hoy dice " + str(sup.get("titulo") or "evitar").lower())
    # 3) concentración por tema (NVDA, TSM, NBIS, MRVL = una sola apuesta)
    try:
        from .posiciones import tema, MAX_POR_TEMA
        tm = tema(tk)
        if tm:
            mismos = sorted({_base(x) for x in tomados or [] if x and _base(x) != _base(tk) and tema(x) == tm})
            if len(mismos) >= MAX_POR_TEMA:
                h("tema", f"Ya hay {len(mismos)} papeles de {tm.replace('_', '/')} ({', '.join(mismos[:5])}): otro más es la misma apuesta")
    except Exception as ex:
        print(f"[auditor] tema {tk}: {ex}")
    # 4) riesgo país arriba del tope: no bancos ni soberanos (BBAR 27/11 con 1.067)
    sec = p.get("sector")
    if not sec:
        try:
            from ..nucleo.config import sector
            sec = sector(tk)
        except Exception:
            sec = None
    if riesgo_pais and tope_rp and riesgo_pais > tope_rp and sec in ("bancos", "soberanos"):
        h("riesgo_pais", f"Riesgo país {riesgo_pais:.0f}, arriba del tope de {tope_rp:.0f}: no se compran {sec}")
    elif tope_rp and not riesgo_pais and sec in ("bancos", "soberanos"):  # 22/12: sin dato no se puede controlar el tope
        h("riesgo_pais", f"No hay dato de riesgo país para controlar el tope de {tope_rp:.0f}: no se compran {sec}")
    # 5) una noticia fuerte de la empresa en contra (de la empresa, no del país)
    try:
        from .revision_manana import de_la_empresa
    except Exception:
        de_la_empresa = lambda s: True  # noqa: E731
    for s in senales or []:
        if (s.get("ticker") in (tk, _base(tk)) and s.get("agente") in ("noticias", "hechos_emisor", "mundo", "calificadoras")
                and (s.get("direccion") or 0) < 0 and (s.get("fuerza") or 0) >= 0.4 and de_la_empresa(s)):
            h("noticia_contra", "Noticia de la empresa en contra: " + str(s.get("texto") or "")[:140])
            break
    for n in p.get("noticias") or []:  # las que trajo la propia propuesta
        if (n.get("dir") or 0) < 0 and not any(x["regla"] == "noticia_contra" for x in out) and not _PAIS.search(str(n.get("texto") or "")):
            h("noticia_contra", "La propia propuesta trae una noticia en contra: " + str(n.get("texto") or "")[:140], grave=False)
    # 6) el plan tiene que cerrar: stop < entrada < objetivo, plazo futuro, cantidad
    pl = p.get("plan") or {}
    e, st, ob = pl.get("entrada"), pl.get("stop"), pl.get("objetivo")
    try:
        if not (e and st and ob and float(st) < float(e) < float(ob)):
            h("plan", f"El plan no cierra: entrada {e}, stop {st}, objetivo {ob}")
        elif pl.get("vence") and str(pl["vence"])[:10] <= hoy_s:
            h("plan", f"El plan vence el {pl['vence']}, hoy o antes")
        elif p.get("linea") == "posicion" and p.get("meses") and pl.get("vence"):
            dias = (date.fromisoformat(str(pl["vence"])[:10]) - hoy).days
            if dias < 25 * int(p["meses"]):  # PR #69: 3 meses cargados como 20 ruedas
                h("plan", f"Dice {p['meses']} meses pero vence en {dias} días ({pl['vence']})")
    except (TypeError, ValueError) as ex:
        h("plan", f"El plan tiene datos que no se pueden leer ({ex})")
    # 7) el precio de hoy tiene que estar cerca de la entrada (precio en otra escala, ratio cambiado, dato viejo)
    px = p.get("precio_al_proponer")
    if px and e:
        try:
            r = float(px) / float(e)
            if r > 1.25 or r < 0.6:
                h("precio_lejos", f"El precio de hoy ({px}) está {(r - 1) * 100:+.0f}% contra la entrada ({e}): dato mal cargado o plan viejo")
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    if p.get("cantidad_sugerida") is not None and (p.get("cantidad_sugerida") or 0) <= 0:
        h("plan", "La cantidad sugerida es cero", grave=False)
    # 9) pánico de CEDEAR en una empresa que da pérdida (SPCE 14/12: sin ventaja en 10 años de historia)
    fu = p.get("fundamentos") or {}
    if p.get("tipo_posicion") == "panico" and fu.get("eps_12m") is not None and fu["eps_12m"] < 0:
        h("panico_perdida", "Pánico en una empresa que da pérdida: en 10 años no tuvo ventaja (+1,5% típico, tocó la alarma 27 de cada 100)")
    # 10) pánico o rebote sin prueba de que los casos parecidos subieron (14/12: Clau, "en qué casos ante pánico subió")
    if p.get("linea") == "posicion" and p.get("tipo_posicion") in ("panico", "rebote") and not (p.get("historia_panico") or {}).get("ok"):
        h("panico_sin_ventaja", "Compra por pánico o rebote sin prueba de que en la historia los casos parecidos le ganaron a comprar en cualquier momento")
    # 11) colas (valores extremos, 15/12): marcan, no frenan
    co = (ficha or {}).get("colas") or {}
    if co:
        if co.get("stop_en_ruido"):
            h("colas_ruido", f"El stop (-{co['baja_pct']:g}%) está dentro del ruido normal de 10 ruedas (-{co['ruido_10r']:g}%): "
                             "puede saltar sin que la idea falle".replace(".", ","), grave=False)
        if p.get("linea") != "posicion" and co.get("p_toca_stop", 0) >= 2 * max(co.get("p_llega_obj", 0), 1) and co.get("p_toca_stop", 0) >= 20:
            h("colas_stop", f"En un mes, tocar el stop ({co['p_toca_stop']:.0f}%) es más del doble de probable que llegar al objetivo "
                            f"({co['p_llega_obj']:.0f}%)", grave=False)
        try:
            cant, ent = p.get("cantidad_sugerida"), (p.get("plan") or {}).get("entrada")
            if capital_ars and cant and ent and co.get("tamano_max_pct"):
                pct = float(cant) * float(ent) / float(capital_ars) * 100
                if pct > co["tamano_max_pct"] * 1.1:
                    h("colas_tamano", f"La cantidad sugerida es {pct:.0f}% del capital y la cola aguanta {co['tamano_max_pct']:g}% "
                                      "(un escenario muy malo costaría más de 1R)".replace(".", ","), grave=False)
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    # 8) ya la tenés: se avisa (no frena: puede ser sumar)
    mias = {_base(c.get("ticker")) for c in cartera or []}
    if _base(tk) in mias:
        largo = any(_base(c.get("ticker")) == _base(tk) and c.get("largo_plazo") for c in cartera or [])
        h("ya_tenes", "Ya la tenés en la cartera" + (" como largo plazo" if largo else "") + ": esto sería sumar más", grave=False)
    return out


def auditar_propuestas(nuevas: list[dict], hoy: date, previas: list[dict] | None = None, cartera: list[dict] | None = None,
                       debates: dict | None = None, riesgo_pais: float | None = None, tope_rp: float | None = None,
                       senales: list[dict] | None = None, capital_ars: float | None = None) -> tuple[list[dict], list[dict]]:
    """(propuestas que pasan, hallazgos). Las que tienen un hallazgo grave no salen; las marcadas salen con la nota."""
    desde = (hoy - timedelta(days=20)).isoformat()
    tomados = [str(c.get("ticker") or "") for c in cartera or []]
    tomados += [str(x.get("ticker") or "") for x in previas or [] if str(x.get("fecha") or "") >= desde
                and x.get("decision") in ("aprobada", "pendiente")]
    pasan, hall = [], []
    for p in nuevas or []:
        hs = revisar_propuesta(p, hoy, debates, tomados + [x["ticker"] for x in pasan], riesgo_pais, tope_rp, senales, cartera, capital_ars)
        hall += hs
        if any(x["grave"] for x in hs):
            print(f"[auditor] frenó {p.get('ticker')}: " + "; ".join(x["texto"] for x in hs if x["grave"]))
            continue
        if hs:
            p["auditor"] = [x["texto"] for x in hs]
            p["resumen_jefe"] = (p.get("resumen_jefe") or "") + " 🕵️ Auditor: " + "; ".join(x["texto"] for x in hs) + "."
        else:
            p["auditor"] = []
        pasan.append(p)
    anotar(hall)
    return pasan, hall


# ------------------------------------------------------------------------------------------------ salir / vender
def revisar_salida(tk: str, c: dict, precio: float | None, v: dict, hoy: date | None = None) -> list[dict]:
    """Hallazgos de un veredicto de salir (supervisor diario o de alarma). `v` = {veredicto, motivos_salir,
    motivos_seguir, juicio}. Solo mira los que piden salir."""
    from .veredicto_alarma import esperando, precio_recupero
    hoy = hoy or _hoy()
    hoy_s = hoy.isoformat()
    tk = str(tk).upper()
    jz = (v.get("juicio") or {}).get("juicio")
    pide = v.get("veredicto") == "salir" or (jz == "salir_al_vencer" and not v.get("motivos_seguir"))
    if not pide:
        return []
    out = []

    def h(regla, texto, grave=True):
        out.append(_hallazgo("salida", tk, regla, texto, grave, "supervisor", hoy_s))

    sal, seg = list(v.get("motivos_salir") or []), list(v.get("motivos_seguir") or [])
    # 1) decisiones tuyas que mandan sobre cualquier conteo
    if c.get("largo_plazo"):
        h("largo_plazo", "Es una posición de largo plazo que decidiste no vender")
    if esperando(c, precio):
        h("recuperar", f"Decidiste mantenerla hasta recuperar tu compra ({precio_recupero(c)})")
    grave_emp = any("noticia de la empresa en contra" in m for m in sal)
    if c.get("mantener_decidido") and not grave_emp:
        h("decidido", f"El {str(c['mantener_decidido'])[:10]} decidiste mantenerla y no hay nada nuevo de la empresa")
    # 2) datos de la cartera que no cierran (SNDK ratio 10:1, TTD26 en escala 1 en vez de 100)
    compra = float(c.get("precio") or 0)
    if compra and precio:
        r = float(precio) / compra
        if r > 4 or r < 0.25:
            h("datos", f"Precio de hoy {precio} contra compra {compra}: {r:.2f} veces, parece otra escala o un split sin ajustar")
    # 3) un mismo motivo dos veces (METR/NVDA 09/12)
    if len(sal) != len(set(sal)):
        h("doble_conteo", "Hay motivos para salir repetidos: " + ", ".join(sorted({m for m in sal if sal.count(m) > 1})))
    # 4) noticia del país como de la empresa (YPFD/GGAL 11/12)
    if v.get("veredicto") == "salir" and sal and all("noticia" in m for m in sal):
        txt = " ".join(str(x) for x in v.get("_noticias") or [])
        if txt and _PAIS.search(txt):
            h("noticia_pais", "El único motivo es una noticia que habla del país o del mundo, no de la empresa")
    # 5) salir sin motivos: el supervisor tiene que tener al menos un motivo de los analistas
    if v.get("veredicto") == "salir" and not sal and not v.get("_alarma"):  # al sonar una alarma del plan, la alarma es el motivo
        h("sin_motivos", "El supervisor pide salir sin ningún motivo de los analistas")
    # 7) colas (15/12): si el motivo es que bajó, ¿la caída es más grande que el ruido normal del papel? Marca, no frena.
    if compra and precio and float(precio) < compra and not grave_emp:
        co = _colas_papel(tk, precio)
        caida = (1 - float(precio) / compra) * 100
        if co and caida < co["ruido_10r"]:
            h("colas_venta_ruido", f"Va -{caida:.1f}% y el ruido normal de este papel en 10 ruedas es -{co['ruido_10r']:g}%: "
                                   "la caída todavía puede ser solo ruido".replace(".", ","), grave=False)
    # 6) salir por plazo: que haya vencido de verdad y sin proyección de suba (PAMP 01/12; PR #69)
    if jz == "salir_al_vencer" and v.get("veredicto") != "salir":
        vence = str(c.get("vence") or v.get("_vence") or "")[:10]
        if vence and vence > (hoy + timedelta(days=4)).isoformat():
            h("plazo", f"Pide salir por plazo, pero el plazo vence el {vence}")
        pot = v.get("_potencial")
        if pot is not None and float(pot) >= 10:
            h("suba", f"Al vencer le ven +{float(pot):.0f}% de recorrido: conviene estirar unos meses")
    return out


def frenar_salida(v: dict, hs: list[dict]) -> dict:
    """Aplica los hallazgos a un veredicto: con uno grave, el salir pasa a ATENTO y el texto lo explica."""
    if not hs:
        return v
    graves = [x for x in hs if x["grave"]]
    nota = "🕵️ Auditor: " + "; ".join(x["texto"] for x in hs) + "."
    v = dict(v)
    v["auditor"] = {"frena": bool(graves), "hallazgos": [x["texto"] for x in hs]}
    if graves:
        if v.get("veredicto") == "salir":
            v["veredicto"], v["ok"] = "atento", False
            v["linea"] = str(v.get("linea") or "").replace("SALIR (✅ ok del supervisor)", "ATENTO (🕵️ el auditor frenó el salir)")
        if (v.get("juicio") or {}).get("juicio") == "salir_al_vencer":
            v["juicio"] = {**v["juicio"], "juicio": "estirar" if any(x["regla"] == "suba" for x in graves) else "seguir"}
    v["texto"] = (str(v.get("texto") or "") + " " + nota).strip()
    return v


def auditar_salida(tk: str, c: dict, precio: float | None, v: dict, hoy: date | None = None) -> dict:
    hs = revisar_salida(tk, c, precio, v, hoy)
    anotar(hs)
    return frenar_salida(v, hs)


# ------------------------------------------------------------------------------------------------ registro
def _hoy() -> date:
    try:
        from ..nucleo.reloj import ahora
        return ahora().date()
    except Exception:
        return date.today()


def anotar(hs: list[dict]) -> None:
    _PENDIENTES.extend(hs or [])


def volcar(almacen, hora: str = "") -> list[dict]:
    """Guarda lo encontrado en esta corrida (sin repetir el mismo hallazgo del mismo día). Devuelve lo nuevo."""
    global _PENDIENTES
    nuevos, _PENDIENTES = _PENDIENTES, []
    if not nuevos or almacen is None:
        return []
    previos = almacen.get(CLAVE) or []
    vistos = {(x.get("fecha"), x.get("ticker"), x.get("regla"), x.get("tipo")) for x in previos}
    out = []
    for x in nuevos:
        k = (x.get("fecha"), x.get("ticker"), x.get("regla"), x.get("tipo"))
        if k in vistos:
            continue
        vistos.add(k)
        out.append({**x, "hora": x.get("hora") or hora})
    if out:
        almacen.put(CLAVE, (out + previos)[:MAX_GUARDADOS])
    return out


def resumen_ui(almacen, hoy: date) -> dict:
    """Para La oficina: lo de hoy y la cuenta de la semana."""
    hs = (almacen.get(CLAVE) or []) if almacen is not None else []
    hoy_s, desde = hoy.isoformat(), (hoy - timedelta(days=7)).isoformat()
    sem = [x for x in hs if str(x.get("fecha") or "") >= desde]
    return {"hoy": [x for x in hs if x.get("fecha") == hoy_s][:40],
            "semana": {"total": len(sem), "frenos": sum(1 for x in sem if x.get("grave"))}}


def lineas_informe(hallazgos: list[dict], hoy: date) -> list[str]:
    """Para la reunión de aprendizaje de los viernes: qué reglas se le pasaron a quién en la semana."""
    desde = (hoy - timedelta(days=7)).isoformat()
    sem = [x for x in hallazgos or [] if str(x.get("fecha") or "") > desde]
    if not sem:
        return ["🕵️ Auditor: esta semana no tuvo que frenar ni marcar nada; las reglas se cumplieron."]
    quien = {"comite": "Comité", "posiciones": "línea de posiciones", "supervisor": "supervisor"}
    frenos = [x for x in sem if x.get("grave")]
    out = [f"🕵️ Auditor: {len(sem)} hallazgos en la semana, {len(frenos)} frenados antes de llegarte."]
    cuenta: dict[tuple, list[str]] = {}
    for x in sem:
        cuenta.setdefault((x.get("de"), x.get("regla")), []).append(x.get("ticker"))
    for (de, regla), tks in sorted(cuenta.items(), key=lambda kv: -len(kv[1]))[:8]:
        tks_ = sorted(set(tks))
        out.append(f"• Al {quien.get(de, de)} se le pasó «{NOMBRE_REGLA.get(regla, regla)}» {len(tks)} vez/veces ({', '.join(tks_[:6])}).")
    repes = [k for k, v in cuenta.items() if len(v) >= 3]
    if repes:
        out.append("La regla que más se pasa esta semana conviene meterla en el propio agente, no solo en el auditor: "
                   + ", ".join(f"{quien.get(d, d)} → {NOMBRE_REGLA.get(r, r)}" for d, r in repes[:3]) + ".")
    return out
