"""29. Seguimiento diario de lo que tenés: cuántos días lleva, cuánto le queda de plazo, qué cambió hoy en la mesa
y qué opciones hay (mantener, subir el stop, vender la mitad, vender todo), con una sugerida.

La decisión es siempre tuya: la mesa sugiere, vos elegís en la app y la mesa registra lo que hiciste.
Si la opción sugerida cambia, avisa al celular.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from .seguimiento import solo_informa_balance

RF = ("ons", "soberanos", "letras", "bonos", "cauciones", "provinciales", "renta fija")
NOM_URG = {"vender_todo": "vendé todo", "vender_mitad": "vendé la mitad"}
NOMBRE_ACCION = {"mantener": "Mantener", "subir_stop": "Subir la alarma de venta", "vender_mitad": "Vender la mitad", "vender_todo": "Vender todo"}


def _informa(an: dict | None) -> str:
    """Lo que el análisis de salida muestra pero no cuenta (01/01/2027: el MACD)."""
    xs = (an or {}).get("informa") or []
    return f" Solo como dato: {'; '.join(xs)}." if xs else ""


def _p(x) -> str:
    """Precio: sin decimales si es grande."""
    return _m(x, 0 if abs(x) >= 100 else 2)


def _m(x, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def ruedas_entre(a: date, b: date) -> int:
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def sumar_ruedas(a: date, n: int) -> date:
    d = a
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def _vence(pos: dict, tk: str, propuestas: list[dict], libreta: list[dict], compra: date | None) -> tuple[str | None, str]:
    """Hasta cuándo tenerla: lo que diga la posición, el plan del Jefe o la idea que la marcó; si no, 20 ruedas."""
    if pos.get("vence"):
        return pos["vence"], pos.get("plazo_motivo") or "plazo que cargaste"
    # 11/12 (revisión de la cartera): la compra cargada con su propuesta usa el plan de esa propuesta, sea cual sea su
    # estado o su decisión. Antes SNDK, EDN, BYMA, TGSU2 (y COME/METR al llegar al objetivo) caían en "20 ruedas" y
    # vencían en diciembre aunque el plan era de 3 meses (febrero).
    pid = pos.get("propuesta_id")
    p = next((x for x in reversed(propuestas) if pid and x.get("id") == pid and (x.get("plan") or {}).get("vence")), None)
    if p:
        return p["plan"]["vence"], "plazo del plan de la mesa"
    p = next((x for x in reversed(propuestas) if x["ticker"] == tk and x.get("decision") == "aprobada"
              and (x.get("seguimiento") or {}).get("estado") in ("abierta", "pendiente")), None)
    if p and (p.get("plan") or {}).get("vence"):
        return p["plan"]["vence"], "plazo del plan del Comité"
    if compra:
        ideas = [x for x in libreta if x["ticker"] == tk and x.get("origen") not in ("anticipo",) and x.get("vence")
                 and x["fecha"] <= compra.isoformat() and (compra - date.fromisoformat(x["fecha"])).days <= 7]
        if ideas:
            x = max(ideas, key=lambda y: y["fecha"])
            nom = {"anticipador": "Anticipador", "ganadores": "Cazador de ganadores", "profesionales": "Herramientas de Wall Street",
                   "mundo": "Corresponsal", "jefe": "Comité", "oportunidad": "Oportunidad de la mesa"}.get(x["origen"], x["origen"])
            return x["vence"], f"plazo de la idea que lo marcó ({nom})"
        return sumar_ruedas(compra, 20).isoformat(), "plazo general (20 ruedas)"
    return None, ""


def replantear_plazo(tk: str, vence: str | None, compra: date | None, hoy: date, x: dict, op: dict,
                     eventos: list[dict], noticias: list[dict]) -> tuple[str | None, list[str]]:
    """El plazo no es fijo: cada día se revisa con lo que dice la mesa, la estadística del papel y las noticias.
    Devuelve (nuevo vencimiento, motivos de los cambios)."""
    if not vence:
        return vence, []
    v, motivos = date.fromisoformat(vence), []
    fv = lambda d: f"{d.day:02d}/{d.month:02d}"
    tope = sumar_ruedas(compra, 60) if compra else sumar_ruedas(hoy, 60)
    # 1) balance antes del final: el plazo termina el día anterior (en el balance puede saltar para cualquier lado)
    base = tk[:-1] if tk[-1:] in ("D", "C") else tk
    # 27/11: en una posición a meses (40 ruedas o más) el balance es parte del plan: no corta el plazo (si no, cada
    # balance del trimestre terminaba en "se cumplió el plazo: vendé").
    meses_ = bool(compra and ruedas_entre(compra, v) >= 40)
    bal = None if meses_ else next((e for e in eventos or [] if e.get("tipo") == "balance" and e.get("ticker") in (tk, base)
                                    and hoy.isoformat() <= e.get("fecha", "") <= v.isoformat()), None)
    informa = bool(bal) and solo_informa_balance(x.get("resultado_pct"))  # 29/12: ganando 15% o más, el balance no corta el plazo
    if bal and not informa:
        b = date.fromisoformat(bal["fecha"]) - timedelta(days=1)
        while b.weekday() >= 5:
            b -= timedelta(days=1)
        if b < v:
            v = max(b, hoy)
            motivos.append(f"Presenta balance el {bal['fecha'][8:10]}/{bal['fecha'][5:7]}: el plazo termina el {fv(v)} (decidí antes si te quedás para el balance).")
    larga = bool(compra and ruedas_entre(compra, date.fromisoformat(vence)) >= 10)
    # 2) noticia fuerte en contra: se acorta a 1 rueda. 30/10: en una idea larga, solo una noticia DE LA EMPRESA
    # (no un tema general como "la Fed sube tasas", que le pega a todo el mercado y ya lo cubre el stop).
    especifica = lambda n: not larga or str(n.get("texto") or "").startswith(("Noticias de", "Hecho relevante", "Hechos del emisor")) or n.get("agente") in ("hechos_emisor",)
    mala = next((n for n in noticias or [] if n.get("dir", 0) < 0 and (n.get("fuerza") or 0) >= 0.4 and especifica(n)), None)
    if mala and sumar_ruedas(hoy, 1) < v:
        v = sumar_ruedas(hoy, 1)
        motivos.append(f"Noticia en contra: «{(mala.get('texto') or '')[:110]}». Plazo acortado al {fv(v)}.")
    # 3) la mesa se dio vuelta: 2 ruedas para salir con calma. 30/10: solo para ideas cortas (menos de 10 ruedas).
    # En una idea de 2-4 semanas con stop, que los analistas de corto plazo se pongan en contra un día no la rompe:
    # la protege el stop (YPFD y CEPU pasaban de "hasta el 26/11" a "salir mañana" por eso).
    contra, favor = len(op.get("en_contra") or []), len(op.get("a_favor") or [])
    if not larga and (x.get("mesa") == "en contra" or contra >= favor + 2) and sumar_ruedas(hoy, 2) < v:
        v = sumar_ruedas(hoy, 2)
        motivos.append(f"La mesa se puso en contra ({contra} en contra, {favor} a favor): plazo acortado al {fv(v)}.")
    # 4) casi en el objetivo: no hace falta esperar
    pot = x.get("potencial_pct")
    if not larga and pot is not None and pot <= 5 and sumar_ruedas(hoy, 2) < v:
        v = sumar_ruedas(hoy, 2)
        motivos.append(f"Le queda solo {str(round(pot, 1)).replace('.', ',')}% hasta el objetivo: plazo acortado al {fv(v)}.")
    # 5) todo a favor y con recorrido, cerca del final: se estira (nunca más de 60 ruedas desde la compra)
    buena = next((n for n in noticias or [] if n.get("dir", 0) > 0 and (n.get("fuerza") or 0) >= 0.4), None)
    if not motivos and ruedas_entre(hoy, v) <= 2 and ((x.get("mesa") == "a favor" and (pot or 0) >= 10) or buena):
        nv = min(sumar_ruedas(v, 5), tope)
        if nv > v:
            v = nv
            motivos.append(("La mesa sigue a favor y le queda " + str(round(pot or 0)) + "% de recorrido" if not buena
                            else f"Noticia a favor: «{(buena.get('texto') or '')[:100]}»") + f": plazo estirado al {fv(v)}.")
    if informa:
        motivos.append(f"Presenta balance el {bal['fecha'][8:10]}/{bal['fecha'][5:7]}: ganando 15% o más, no corta el plazo (solo informa).")
    return v.isoformat(), motivos


def armar(cartera: list[dict], proy: dict, opinion: dict, propuestas: list[dict], libreta: list[dict],
          ayer: dict, avisados: dict, hoy: date, hora: str, eventos: list[dict] | None = None,
          noticias: dict[str, list[dict]] | None = None, marcados: set | None = None, analizar_salida=None) -> tuple[dict, list[dict]]:
    """ayer: la foto que guardó el cierre de ayer ({tk: {...}}). avisados: {tk: "fecha|sugerida"} (se modifica).
    Devuelve (seguimiento por ticker, avisos para el celular)."""
    out, avisos = {}, []
    hoy_s = hoy.isoformat()
    for pos in cartera:
        tk = str(pos.get("ticker") or "").upper()
        x = proy.get(tk)
        an = None  # análisis de salida de los agentes (si se hizo): lo usa el supervisor cuando suena una alarma (03/12)
        if not tk or not x or x.get("grupo") in RF or not x.get("precio") or not pos.get("cantidad"):
            continue
        precio, compra_p, cant = float(x["precio"]), float(pos.get("precio") or 0) or None, int(float(pos["cantidad"]))
        f_compra = pos.get("fecha")
        p_jefe = next((p for p in reversed(propuestas) if p["ticker"] == tk and p.get("decision") == "aprobada"
                       and (p.get("seguimiento") or {}).get("fecha_entrada")), None)
        if not f_compra and p_jefe:
            f_compra = p_jefe["seguimiento"]["fecha_entrada"]
        compra_d = date.fromisoformat(f_compra) if f_compra else None
        vence_base, plazo_motivo = _vence(pos, tk, propuestas, libreta, compra_d)
        vence, cambios_plazo = replantear_plazo(tk, vence_base, compra_d, hoy, x, opinion.get(tk) or {}, eventos or [], (noticias or {}).get(tk) or [])
        dias = ruedas_entre(compra_d, hoy) if compra_d else None
        res = x.get("resultado_pct")
        piso, obj = x.get("piso"), x.get("objetivo")
        # 01/12 (PAMP: "SALIR MAÑANA · vence el plazo" en +5,9%; Clau: "no quiero salir si hay proyección de que suba, si la
        # tengo que mantener unos meses está bien"): al llegar al final del plazo los agentes analizan el papel. Si no ven más
        # motivos para que baje, el plazo se estira 20 ruedas (y se vuelve a revisar al llegar). Si ven más motivos para que
        # baje, se sale por plazo. Nunca si tocó la alarma de venta: ahí manda la alarma.
        plazo_agentes = None
        if vence and compra_d and analizar_salida and (dias or 0) >= 1 and ruedas_entre(hoy, date.fromisoformat(vence)) <= 1 \
                and not (piso and precio <= piso):
            try:
                plazo_agentes = analizar_salida(tk, precio, compra_p, precio, opinion.get(tk) or {})
            except Exception as ex_p:
                print(f"[plazo] {tk}: {ex_p}")
            if plazo_agentes and (plazo_agentes.get("puntaje") or 0) > -1:
                nv = sumar_ruedas(max(date.fromisoformat(vence), hoy), 20)
                fav_ = plazo_agentes.get("a_favor") or []
                vence = nv.isoformat()
                cambios_plazo = list(cambios_plazo) + [
                    f"Llegaba al final del plazo, pero los agentes no ven motivos para salir"
                    + (f" ({'; '.join(fav_[:3])})" if fav_ else "") + f": plazo estirado al {nv.day:02d}/{nv.month:02d}/{str(nv.year)[2:]}. "
                    "Mandan la alarma de venta y el objetivo; al llegar se vuelve a revisar."]
                plazo_motivo = (plazo_motivo or "") + " · estirado: los agentes siguen viendo suba"
        total = ruedas_entre(compra_d, date.fromisoformat(vence)) if compra_d and vence else None
        # cuánto puede subir en los próximos días: el techo normal a 5 ruedas (raíz del tiempo sobre el de 1 mes)
        r1 = x.get("rango_1m")
        techo5 = round(((r1[1] / precio) ** 0.5 - 1) * 100, 1) if r1 and r1[1] else None
        riesgo_u = (compra_p - piso) if compra_p and piso and compra_p > piso else None
        # --- opciones ---
        # 05/11: antes decía "+3,9% (objetivo 1.048)" y mezclaba dos cosas: ahora el techo va en precio y el objetivo aparte, con lo que falta
        ops = [{"accion": "mantener", "texto": "Mantener" + (f": en los próximos días lo normal es que pueda subir hasta +{_m(techo5, 1)}% (unos {_p(precio * (1 + techo5 / 100))})" if techo5 else "")
                + (f". El objetivo del plan ({_p(obj)}) está {_m((obj / precio - 1) * 100, 1)}% arriba" if obj and precio else "") + "."}]
        total_base = ruedas_entre(compra_d, date.fromisoformat(vence_base)) if compra_d and vence_base else None
        plan_largo = bool(total_base and total_base >= 40) or any(p_.get("id") == pos.get("propuesta_id") and p_.get("linea") == "posicion"
                                                       for p_ in propuestas if pos.get("propuesta_id"))
        nuevo_stop = None
        # 01/12 (BYMA, posición a 3 meses comprada a 196, stop del plan 147: el 30/11 tocó 209,75 intradía y la mesa sugirió
        # "subir la alarma a 202,88, la mitad de lo mejor que llegó a ganar"; al día siguiente, con el ir y venir normal,
        # bajó a 202,25 y avisó "salir"): en una posición a meses no se asegura ganancia por regla (Clau). Mandan el stop y
        # el objetivo del plan; la alarma se sube solo al llegar al objetivo ("dejar correr") o si lo decide Clau.
        # 27/12: CEDEAR que ya llegó al objetivo de su idea: manda la alarma de dejar correr (20% debajo del máximo, nunca debajo de la
        # compra). Las reglas de "la mitad de lo ganado" no la acercan ni piden salir antes (ver proyeccion.alarma_correr).
        corre20 = x.get("alarma_correr") if x.get("toco_objetivo") else None
        if plan_largo or corre20:
            pass
        elif compra_p and riesgo_u and precio >= compra_p + 2 * riesgo_u:
            nuevo_stop = round(compra_p + riesgo_u, 2)
        elif compra_p and riesgo_u and precio >= compra_p + riesgo_u:
            nuevo_stop = round(compra_p, 2)
        elif compra_p and res is not None and res >= 6:
            nuevo_stop = round(compra_p, 2)
        # 02/11 (Clau: "no quiero no perder, quiero ganar"): desde +5% la alarma asegura la MITAD de lo mejor que llegó
        # a ganar, no el precio de compra. Si sigue subiendo, la alarma sube con el máximo.
        mx_ = max(float(x.get("max_desde_compra") or precio), precio)
        if compra_p and res is not None and res >= 5 and not plan_largo and not corre20:
            nuevo_stop = max(nuevo_stop or 0, round(compra_p + (mx_ - compra_p) / 2, 2))
        if nuevo_stop and piso and nuevo_stop <= piso:
            nuevo_stop = None  # el stop que tenés ya protege eso
        if nuevo_stop:
            ops.append({"accion": "subir_stop", "nivel": nuevo_stop,
                        "texto": f"Subir la alarma de venta a {_p(nuevo_stop)}" + (" (tu precio de compra: ya no podés perder)." if nuevo_stop == round(compra_p, 2) else
                                                                     f" (asegurás +{_m((nuevo_stop / compra_p - 1) * 100, 1)}%: la mitad de lo mejor que llegó a ganar)." if compra_p and nuevo_stop > compra_p * 1.01
                                                                     else " (asegurás parte de la ganancia).")})
        if cant >= 2:
            ops.append({"accion": "vender_mitad", "cantidad": cant // 2, "texto": f"Vender la mitad ({cant // 2}) y dejar correr el resto."})
        ops.append({"accion": "vender_todo", "cantidad": cant, "texto": f"Vender todo ({cant})."})
        # --- la sugerida ---
        cons = x.get("consejo") or ""
        plazo_cumplido = bool(dias is not None and total and dias >= total)
        # alarma de "estás devolviendo la ganancia": llegó a ganar 5% o más y ya devolvió la mitad
        mx = x.get("max_desde_compra")
        gan_max = (mx / compra_p - 1) * 100 if mx and compra_p else None
        # solo con al menos una rueda completa desde la compra: el mismo día no hay ganancia "devuelta"
        # 03/11: con margen de 0,5 punto (IBB tocó el nivel por $5 en la apertura y rebotó) y nunca antes de las 11:00,
        # cuando todavía no hay operaciones reales (a las 10:30 IBB figuraba a 12.400 y TRAN a 2.140: precios viejos).
        abierto = (hora or "00:00") >= "11:00"
        # 11/11: solo mientras todavía hay ganancia que cuidar. Si ya vas en pérdida (TRAN -8,7% decía "salí antes de perder"),
        # "devolviste la ganancia" no tiene sentido: ahí manda la alarma de venta.
        # 27/11 (EDN, posición a 3 meses: "VENDÉ TODO" al día siguiente de comprarla porque subió 6% y volvió a +1,4%): en una
        # idea larga el ida y vuelta de un día es ruido; ahí mandan la alarma y el objetivo del plan, no esta regla.
        devolviendo = bool(abierto and not plan_largo and not corre20 and gan_max is not None and gan_max >= 5 and res is not None
                           and 0 < res <= gan_max / 2 - 0.5 and (dias or 0) >= 1)
        if devolviendo:
            # 26/11 (Clau: "prefiero que analicen los analistas y si creen que va a seguir subiendo la mantengo, no quiero
            # asegurar ganancia de una posición tan chica"): devolver ganancia ya no vende la mitad por regla. Deciden los agentes:
            # si ven más motivos para que baje, vender todo; si no, mantener (la alarma de venta sigue cuidando).
            an = None
            if analizar_salida:
                try:
                    an = analizar_salida(tk, precio, compra_p, precio, opinion.get(tk) or {})
                except Exception as ex_s:
                    print(f"[salida] {tk}: {ex_s}")
            if (res or 0) <= 1.5:
                # casi sin ganancia (LRCX 30/10 volvió a la compra): ya no es asegurar ganancia sino no pasar a pérdida
                sug, por_que = "vender_todo", (f"Llegó a ganar {_m(gan_max, 1)}% (máximo {_p(mx)}) y volvió casi a tu compra: hoy vas {_m(res, 1)}%. "
                                               "Salí ahora con lo que queda de ganancia.")
            elif an:
                fav_, con_ = an.get("a_favor") or [], an.get("en_contra") or []
                baja = (an.get("puntaje") or 0) <= -1
                sug = "vender_todo" if baja else "mantener"
                por_que = (f"Llegó a ganar {_m(gan_max, 1)}% (máximo {_p(mx)}) y devolvió más de la mitad: hoy vas {_m(res, 1)}%. "
                           + ("Los agentes ven más motivos para que siga bajando: vendé." if baja else
                              "Los agentes no ven motivos para salir: mantené; la alarma de venta sigue cuidando.")
                           + (" A favor de seguir: " + "; ".join(fav_) + "." if fav_ else "")
                           + (" En contra: " + "; ".join(con_) + "." if con_ else "") + _informa(an))
            else:  # sin el análisis de los agentes, el aviso de siempre
                sug, por_que = "vender_mitad", (f"Llegó a ganar {_m(gan_max, 1)}% (máximo {_p(mx)}) y ya devolvió más de la mitad: hoy vas {_m(res, 1)}%. "
                                                "Asegurá al menos la mitad.")
        elif cons.startswith("Dejar correr") and corre20:
            propia = piso if x.get("alarma_propia") else None
            if corre20 < precio and not (propia and corre20 <= propia):
                nuevo_stop = corre20
                ops.insert(1, {"accion": "subir_stop", "nivel": corre20, "texto": f"Poner la alarma de venta en {_p(corre20)} y dejar correr hacia {_p(obj)}. "
                               "Va 20% debajo del máximo y nunca debajo de tu compra; si sigue subiendo, sube con el máximo."})
            sug, por_que = ("subir_stop" if nuevo_stop else "mantener"), x.get("motivo")
        elif cons.startswith("Dejar correr") and compra_p:
            # stop que sube solo: nunca debajo de tu compra ni del objetivo cumplido, y a ~6% del máximo alcanzado
            oi = x.get("objetivo_idea") or 0
            lvl = round(max(compra_p, oi * 0.97, (mx or precio) * 0.94, compra_p + ((mx or precio) - compra_p) / 2), 2)
            if lvl < precio and not (piso and lvl <= piso):
                nuevo_stop = lvl
                ops = [o for o in ops if o["accion"] != "subir_stop"]
                ops.insert(1, {"accion": "subir_stop", "nivel": lvl, "texto": f"Subir la alarma de venta a {_p(lvl)} y dejar correr hacia {_p(obj)}. "
                               "Si sigue subiendo, el stop sube con el máximo (6% debajo): ganás más y nunca devolvés lo ganado."})
            sug, por_que = ("subir_stop" if nuevo_stop else "mantener"), x.get("motivo")
        elif cons.startswith("Vender"):
            sug, por_que = "vender_todo", x.get("motivo")
        elif (cons == "Tomar parte" and plan_largo and not (x.get("objetivo_idea") and precio >= float(x["objetivo_idea"]))):
            # 27/11 (METR, posición a 3 meses en +11,8%: "VENDÉ LA MITAD: la mesa hoy está en contra"): en una idea a meses, que la
            # mesa esté en contra un día no alcanza para vender una parte (Clau no quiere "asegurar" por regla). Mandan la alarma y
            # el objetivo del plan; si los agentes ven motivos fuertes para que baje, lo dice la alarma de venta.
            sug, por_que = "mantener", (f"La mesa hoy está en contra, pero es una posición a meses y vas {_m(res or 0, 1)}% arriba: "
                                        "se mantiene; mandan la alarma de venta y el objetivo del plan.")
        elif cons.startswith("Tomar") and plan_largo and (res or 0) >= 1.5 and (dias or 0) >= 1:
            # 17/12 (Clau: "eso de que la venta sale sola cuando llegue ahí, no: analizar si conviene mantener o no"): en una
            # posición a meses, llegar (o estar cerca) del objetivo no vende la mitad por regla. Analizan los agentes (MACD,
            # gráfico, volumen, la mesa, el recorrido): solo si ven más motivos para que baje se sugiere vender; si no, se mantiene.
            an = None
            if analizar_salida:
                try:
                    an = analizar_salida(tk, precio, compra_p, precio, opinion.get(tk) or {})
                except Exception as ex_s:
                    print(f"[salida] {tk}: {ex_s}")
            fav_, con_ = (an or {}).get("a_favor") or [], (an or {}).get("en_contra") or []
            det_ = (" A favor de seguir: " + "; ".join(fav_) + "." if fav_ else "") + (" En contra: " + "; ".join(con_) + "." if con_ else "") + _informa(an)
            if an and (an.get("puntaje") or 0) <= -1:
                sug, por_que = "vender_todo", (f"Llegó al objetivo (vas {_m(res or 0, 1)}% arriba) y los agentes ven más motivos para que baje "
                                               "que para que siga: vendé." + det_)
            else:
                sug, por_que = "mantener", (f"Llegó al objetivo (vas {_m(res or 0, 1)}% arriba), pero " +
                                            ("los agentes no ven motivos para salir: se mantiene; lo decide el análisis de cada día." if an else
                                             "sin el análisis de los agentes no se vende por regla: se mantiene y se revisa en la próxima ronda.") + det_)
        elif cons.startswith("Tomar") and (res or 0) >= 1.5 and (dias or 0) >= 1:
            # 13/11: "tomar ganancia" solo si HAY ganancia (más que las comisiones) y no el mismo día de la compra
            # (COST: a los 12 minutos de comprarla, en -0,3%, decía "vendé la mitad: la mayor parte de la suba ya se dio")
            sug, por_que = "vender_mitad", x.get("motivo")
        elif plazo_cumplido and plazo_agentes:
            # 01/12: se cumplió el plazo y los agentes ven más motivos para que baje: se sale (no "vender la mitad" por regla)
            con_ = plazo_agentes.get("en_contra") or []
            sug, por_que = "vender_todo", (f"Se cumplió el plazo ({total} ruedas) y los agentes ven más motivos para que baje"
                                           + (f" ({'; '.join(con_[:3])})" if con_ else "") + ": salí.")
        elif plazo_cumplido:
            sug = "vender_mitad" if (res or 0) > 1.2 else "vender_todo"
            por_que = f"Se cumplió el plazo ({total} ruedas): " + ("asegurá ganancia." if sug == "vender_mitad" else "la idea no se dio en su tiempo.")
        elif nuevo_stop:
            sug, por_que = "subir_stop", "Ya va bien a favor: proteger lo ganado."
        else:
            sug, por_que = "mantener", x.get("motivo")
        # 12/11: "quiero vender a precios que me den ganancia, no tengo urgencia". Mientras espera su precio de salida,
        # la mesa no le pide vender por otras reglas: solo cuando llega a la salida (vendé con ganancia) o a la alarma de revisión.
        ou = pos.get("objetivo_usuario")
        if ou:
            ou = float(ou)
            if precio >= ou:
                # 12/11: al llegar no se vende "para sacarla de encima": los agentes analizan si conviene vender o dejarla correr
                an = None
                if analizar_salida:
                    try:
                        an = analizar_salida(tk, precio, compra_p, ou, opinion.get(tk) or {})
                    except Exception as ex_s:
                        print(f"[salida] {tk}: {ex_s}")
                if an and pos.get("trailing_pct") and an["accion"] != "vender_todo":
                    # 19/11 (Clau: "¿por qué estás enfocado en no ganar?"): alarma escalonada que deja correr. Al llegar a la salida
                    # la alarma pasa al escalón pactado (arriba de la compra) y después sigue al máximo a trailing_pct% de distancia
                    # (no al 3%: con el movimiento diario normal saltaría enseguida y cortaría a las ganadoras).
                    tope = max(mx or precio, precio)
                    an["alarma"] = round(max(float(pos.get("alarma_escalon") or 0), tope * (1 - float(pos["trailing_pct"]) / 100)), 2)
                    an["objetivo"] = max(float(an.get("objetivo") or 0), round(tope * 1.08, 2))
                if an and an["accion"] == "vender_mitad":
                    # 30/11 (TRAN 13:00 y CEPU 15:50: "VENDÉ LA MITAD, los agentes están divididos"): que los agentes estén
                    # divididos no alcanza para vender una parte (Clau no quiere asegurar ganancia por regla, en ninguna posición).
                    # Se mantiene con la alarma subida, que ya cuida lo ganado; se vende si los agentes ven más motivos para que
                    # baje, o si toca la alarma.
                    an["accion"] = "dejar_correr"
                    sigue_max = f" (sigue al máximo {_m(float(pos['trailing_pct']), 0)}% abajo)" if pos.get("trailing_pct") else ""
                    an["texto"] = (f"Pasó tu precio con ganancia y los agentes están divididos: no hace falta vender, se mantiene. "
                                   f"Subí la alarma de venta a {_p(an['alarma'])}{sigue_max}: si baja hasta ahí, vendés con ganancia. "
                                   f"Próximo objetivo: {_p(an['objetivo'])}.")
                if an:
                    detalle = (" A favor de seguir: " + "; ".join(an["a_favor"]) + "." if an["a_favor"] else "") + \
                              (" En contra: " + "; ".join(an["en_contra"]) + "." if an["en_contra"] else "") + _informa(an)
                    por_que = an["texto"] + detalle
                    sug = {"dejar_correr": "subir_stop", "vender_mitad": "vender_mitad", "vender_todo": "vender_todo"}[an["accion"]]
                    if an["accion"] != "vender_todo":
                        ops = [o for o in ops if o["accion"] != "subir_stop"]
                        ops.insert(1, {"accion": "subir_stop", "nivel": an["alarma"], "texto": f"Subir la alarma de venta a {_p(an['alarma'])} (con ganancia asegurada) y dejar correr hacia {_p(an['objetivo'])}."})
                        nuevo_stop = an["alarma"]
                else:
                    sug, por_que = "vender_todo", f"Llegó a tu precio de salida con ganancia ({_p(ou)}): es lo que esperabas."
            elif piso and compra_p and piso >= compra_p and precio <= piso:
                sug, por_que = "vender_todo", f"Tocó la alarma que asegura tu ganancia ({_p(piso)}): vendé con ganancia."
            elif piso and precio <= piso:
                sug, por_que = "vender_todo", f"Tocó la alarma de revisión ({_p(piso)}): algo grave cambió, revisemos si seguir esperando."
            else:
                sug, por_que = "mantener", (f"Esperás vender con ganancia en {_p(ou)} (faltan {_m((ou / precio - 1) * 100, 1)}%). "
                                            "Mientras tanto la mesa no te pide vender, salvo que toque la alarma de revisión"
                                            + (f" en {_p(piso)}." if piso else "."))
                ops = [o for o in ops if o["accion"] != "subir_stop"]
        if sug in ("vender_mitad", "vender_todo") and (dias or 0) < 1 and not (piso and precio <= piso):
            sug, por_que = "mantener", "Recién comprada: el mismo día la mesa no pide vender, salvo que toque la alarma de venta."
        # --- antes de decir "vendé", se revisa TODO (no una sola regla) ---
        revision = []
        if sug in ("vender_mitad", "vender_todo"):
            op_tk = opinion.get(tk) or {}
            fav, con = op_tk.get("a_favor") or [], op_tk.get("en_contra") or []
            nots = (noticias or {}).get(tk) or []
            n_pos = [n for n in nots if n.get("dir", 0) > 0]
            n_neg = [n for n in nots if n.get("dir", 0) < 0]
            base_tk = tk[:-1] if tk[-1:] in ("D", "C") else tk
            bal = next((e for e in eventos or [] if e.get("tipo") == "balance" and e.get("ticker") in (tk, base_tk)
                        and hoy_s <= e.get("fecha", "") <= sumar_ruedas(hoy, 5).isoformat()), None)
            sigue = tk in (marcados or set())
            r1_ = x.get("rango_1m")
            arriba = round((r1_[1] / precio - 1) * 100, 1) if r1_ else None
            var_d = x.get("variacion")
            puntos = [  # (a favor de VENDER, texto)
                (len(con) > len(fav), f"Analistas: {len(fav)} a favor, {len(con)} en contra" + (f" ({', '.join(con[:3])})" if con else "")),
                (bool(n_neg) and not n_pos, "Noticias: " + ("en contra: «" + (n_neg[0].get("texto") or "")[:80] + "»" if n_neg else
                                                              "a favor: «" + (n_pos[0].get("texto") or "")[:80] + "»" if n_pos else "nada relevante hoy")),
                (bool(bal) and not solo_informa_balance(res), f"Balance el {bal['fecha'][8:10]}/{bal['fecha'][5:7]}: puede saltar para cualquier lado" + (" (ganando 15% o más, solo informa)" if solo_informa_balance(res) else "") if bal else "Sin balance en los próximos días"),
                (not sigue, "Los anticipadores " + ("lo siguen marcando hoy (todavía ven suba)" if sigue else "ya no lo marcan")),
                (arriba is not None and arriba < 8, f"Recorrido normal que le queda en un mes: +{_m(arriba, 1)}%" if arriba is not None else "Sin datos de recorrido"),
                (devolviendo, f"Ya devolvió más de la mitad de lo que llegó a ganar ({_m(gan_max, 1)}%)" if devolviendo else
                 (f"Está cerca de su máximo desde la compra ({_p(mx)})" if mx else "Precio sin máximo de referencia")),
            ]
            a_vender = sum(1 for v, _ in puntos if v)
            revision = [("✔ " if v else "✖ ") + t for v, t in puntos]
            if a_vender * 2 <= len(puntos) and not devolviendo and sug == "vender_mitad" and not (ou and precio >= ou):
                # la mayoría de lo que mira la mesa sigue a favor: no hace falta vender; se protege lo ganado
                lvl = round(max(compra_p or 0, (x.get("objetivo_idea") or 0) * 0.97, (mx or precio) * 0.94), 2) if compra_p else None
                if corre20:  # 27/12: la misma alarma de dejar correr; si la tuya ya está más arriba, queda la tuya
                    lvl = max(corre20, piso or 0)
                if lvl and lvl < precio:
                    nuevo_stop = lvl
                    if not any(o["accion"] == "subir_stop" for o in ops):
                        ops.insert(1, {"accion": "subir_stop", "nivel": lvl, "texto": f"Subir la alarma de venta a {_p(lvl)} (asegurás lo ganado y le das aire)."})
                    else:
                        for o in ops:
                            if o["accion"] == "subir_stop":
                                o.update(nivel=lvl, texto=f"Subir la alarma de venta a {_p(lvl)} (asegurás lo ganado y le das aire).")
                    sug = "subir_stop"
                    por_que = (f"Llegó al objetivo, pero revisé todo y solo {a_vender} de {len(puntos)} cosas dicen vender: mantené y subí la alarma de venta "
                               f"a {_p(lvl)} para no devolver la ganancia.")
            else:
                por_que = (por_que or "") + f" Revisé todo: {a_vender} de {len(puntos)} cosas dicen vender."
        for o in ops:
            o["sugerida"] = o["accion"] == sug
        # --- qué cambió hoy (contra la última ronda de ayer) ---
        ahora = {"fecha": hoy_s, "vence": vence, "a_favor": sorted((opinion.get(tk) or {}).get("a_favor") or []),
                 "en_contra": sorted((opinion.get(tk) or {}).get("en_contra") or []), "precio": precio, "sugerida": sug}
        ay = ayer.get(tk) or {}
        cambios = []
        if ay:
            if ay.get("precio"):
                cambios.append(f"Precio {'+' if precio >= ay['precio'] else ''}{_m((precio / ay['precio'] - 1) * 100, 1)}% desde ayer.")
            nuevos_f = [a for a in ahora["a_favor"] if a not in (ay.get("a_favor") or [])]
            nuevos_c = [a for a in ahora["en_contra"] if a not in (ay.get("en_contra") or [])]
            se_fueron = [a for a in (ay.get("a_favor") or []) if a not in ahora["a_favor"]]
            if nuevos_f:
                cambios.append("Ahora a favor: " + ", ".join(nuevos_f) + ".")
            if nuevos_c:
                cambios.append("Ahora en contra: " + ", ".join(nuevos_c) + ".")
            if se_fueron:
                cambios.append("Dejaron de estar a favor: " + ", ".join(se_fueron) + ".")
            if ay.get("vence") and vence and ay["vence"] != vence:
                cambios.append(f"El plazo cambió: antes hasta el {ay['vence'][8:10]}/{ay['vence'][5:7]}, hoy hasta el {vence[8:10]}/{vence[5:7]}.")
            if ay.get("sugerida") and ay["sugerida"] != sug:
                cambios.append(f"La sugerencia cambió: antes «{NOMBRE_ACCION[ay['sugerida']]}», hoy «{NOMBRE_ACCION[sug]}».")
        if not cambios:
            cambios = ["Sin cambios importantes en la mesa."] if ay else ["Primer día de seguimiento."]
        if sug != "mantener" and (hora or "00:00") >= "11:00" and avisados.get(tk) != f"{hoy_s}|{sug}":
            urgente = sug in ("vender_todo", "vender_mitad")
            avisos.append({"fecha": hoy_s, "hora": hora, "ticker": f"{tk} ({'VENDER' if urgente else 'decidir'})",
                           "texto": (f"🚨 {tk}: {NOM_URG.get(sug, NOMBRE_ACCION[sug]).upper()} AHORA. " if urgente else f"{tk}: la mesa sugiere «{NOMBRE_ACCION[sug]}». ")
                                    + f"{por_que or ''} Precio {_p(precio)}" + (f", compraste a {_p(compra_p)}" if compra_p else "") + "."
                                    + (" Lo que miré: " + " · ".join(revision) if revision else "")})
            avisados[tk] = f"{hoy_s}|{sug}"
        # el cartel: lo que hay que hacer, en una línea
        fv = (lambda f: f"{f[8:10]}/{f[5:7]}" + (f"/{f[2:4]}" if f[:4] != hoy_s[:4] else "")) if vence else None
        resto = (total - dias) if (total is not None and dias is not None) else None
        stop_txt = next((o for o in ops if o["accion"] == "subir_stop"), None)
        if ou and precio >= ou:
            titular, color = {"subir_stop": f"LLEGÓ A TU GANANCIA · dejala correr, alarma en {_p(nuevo_stop or ou)}",
                              "vender_mitad": "LLEGÓ A TU GANANCIA · vendé la mitad y dejá correr el resto",
                              "vender_todo": f"LLEGÓ A TU GANANCIA · vendé ({_p(ou)})"}.get(sug, "LLEGÓ A TU GANANCIA"), "verde"
        elif ou and sug == "mantener":
            titular, color = f"ESPERAR · vender en {_p(ou)} con ganancia (faltan {_m((ou / precio - 1) * 100, 1)}%)", "verde"
        elif sug == "vender_todo":
            titular, color = ("VENDER HOY · estás devolviendo la ganancia" if devolviendo else
                              f"VENDER · tocó el stop del plan ({_p(piso)})" if piso and precio <= piso else "SALIR HOY"), "rojo"
        elif sug == "vender_mitad":
            titular, color = ("VENDER LA MITAD HOY · " + ("estás devolviendo la ganancia" if devolviendo else "llegó al objetivo" if cons.startswith("Tomar") else "")).rstrip(" ·"), "amar"
        elif resto == 1:
            titular, color = "SALIR MAÑANA · vence el plazo", "amar"
        elif piso and precio <= piso * 1.03:
            titular, color = f"ATENTO · a menos de 3% del stop ({_p(piso)})", "amar"
        elif sug == "subir_stop" and stop_txt:
            titular, color = f"MANTENER{' hasta el ' + fv(vence) if vence else ''} · alarma de venta en {_p(stop_txt['nivel'])}", "verde"
        else:
            titular, color = f"MANTENER{' hasta el ' + fv(vence) if vence else ''}", "verde"
        out[tk] = {"ticker": tk, "titular": titular, "color": color, "fecha_compra": f_compra, "vence": vence, "plazo_motivo": plazo_motivo, "dias": dias, "total": total,
                   "plazo_cumplido": plazo_cumplido, "cantidad": cant, "precio": precio, "compra": compra_p, "resultado_pct": res,
                   "sugerida": sug, "por_que": por_que, "opciones": ops, "cambios": cambios, "techo5": techo5, "piso": piso, "objetivo": obj,
                   "compra_punta": x.get("aviso_spread"), "estructura": (x.get("estructura") or {}).get("frase"), "ahora": ahora, "revision": revision, "vence_base": vence_base, "cambios_plazo": cambios_plazo,
                   "salida": ({"a_favor": list(an.get("a_favor") or [])[:6], "en_contra": list(an.get("en_contra") or [])[:6]} if an else None)}
    return out, avisos


def auditar(avisos: list[dict], titulo, hoy: date, hora: str, decisiones: dict | None = None,
            feedback: list[dict] | None = None) -> tuple[list[dict], list[str]]:
    """03/11: control de calidad ANTES de mandarte un aviso de tu cartera. Lo que no pasa se descarta y queda anotado.
    - Solo con el mercado abierto (11:00 a 17:00): antes o después los precios no son operaciones reales.
    - El precio tiene que ser de hoy y de los últimos 20 minutos.
    - Un salto de más de 12% contra el cierre anterior con muy poco volumen es un precio sospechoso.
    - Si hoy decidiste mantener ese papel, no se insiste con vender (salvo la alarma, que viene marcada).
    """
    ok, fuera = [], []
    hoy_s = hoy.isoformat()
    for a in avisos:
        tk = str(a.get("ticker", "")).split(" ")[0]
        t = titulo(tk) or {}
        motivo = None
        if not ("11:00" <= (hora or "") <= "17:05"):
            motivo = "fuera del horario del mercado"
        else:
            f = str(t.get("fecha") or "")
            if f and f[:10] != hoy_s:
                motivo = f"precio viejo ({f[:16]})"
            elif len(f) >= 16 and "T" in f:
                try:
                    hh, mm = int(f[11:13]), int(f[14:16]); h2, m2 = int(hora[:2]), int(hora[3:5])
                    if (h2 * 60 + m2) - (hh * 60 + mm) > 20:
                        motivo = f"precio de hace más de 20 minutos ({f[11:16]})"
                except ValueError:
                    pass
            ant, ult = t.get("cierre_anterior"), t.get("ultimo")
            if not motivo and ant and ult and abs(ult / ant - 1) > 0.12 and (t.get("volumen") or 0) < 100:
                motivo = f"salto de {(ult / ant - 1) * 100:+.0f}% con casi nada de volumen: precio sospechoso"
        d = (decisiones or {}).get(tk) or {}
        if not motivo and d.get("fecha") == hoy_s and d.get("accion") == "mantener" and "ALARMA" not in str(a.get("texto", "")).upper():
            motivo = "hoy decidiste mantener"
        # lo que marcaste con 👎 hoy: no se repite el mismo tipo de aviso ese día (salvo que toque la alarma de venta)
        if not motivo and any(f.get("fecha") == hoy_s and f.get("ticker") == tk for f in feedback or []) \
                and "ALARMA" not in str(a.get("texto", "")).upper() and "STOP" not in str(a.get("texto", "")).upper():
            motivo = "hoy marcaste un aviso de este papel como equivocado"
        if motivo:
            fuera.append(f"{tk}: {motivo}")
        else:
            ok.append(a)
    return ok, fuera
