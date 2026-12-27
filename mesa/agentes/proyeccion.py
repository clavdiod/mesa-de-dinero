"""28. Proyección de tu cartera: para cada cosa que tenés, qué se espera, qué conviene (mantener, sumar, vender)
y a qué precio apuntar.

- Acciones y CEDEARs:
  * Objetivo y stop: si la compraste por una propuesta del Jefe, los de ese plan. Si es un CEDEAR, el precio objetivo
    promedio de los analistas de Wall Street (Nasdaq), pasado a pesos con el precio del CEDEAR. Si no hay ninguno,
    el técnico: el máximo de los últimos 3 meses como objetivo y el mínimo del último mes como piso.
  * Proyección a 1 mes: rango donde suele terminar el precio 2 de cada 3 veces, según cuánto se movió en los últimos
    3 meses (no es una promesa: es la "zona normal").
  * Consejo: tocó el piso → vender; cerca del objetivo → tomar ganancia; la mesa en contra → vigilar o tomar parte;
    la mesa a favor y lejos del objetivo → mantener (o sumar si además está cerca de tu precio).
- Bonos, ONs y letras: se compran para cobrar. El consejo es mantener salvo que el Ministro o las calificadoras
  marquen un problema; la proyección es lo que vas a cobrar.
"""
from __future__ import annotations

import math
import statistics as st

RF = ("ons", "soberanos", "letras", "bonos", "cauciones", "provinciales")


def _rango(velas: list[dict], precio: float, ruedas: int = 20) -> tuple[float, float] | None:
    c = [v["cierre"] for v in velas[-64:] if v.get("cierre")]
    if len(c) < 30:
        return None
    r = [math.log(b / a) for a, b in zip(c, c[1:]) if a > 0 and b > 0 and abs(math.log(b / a)) < 0.25]
    if len(r) < 20:
        return None
    s = st.pstdev(r) * math.sqrt(ruedas)
    return precio * math.exp(-s), precio * math.exp(s)


def _tecnico(velas: list[dict], precio: float) -> tuple[float | None, float | None]:
    v3 = [v.get("maximo") or v["cierre"] for v in velas[-63:] if v.get("cierre")]
    v1 = [v.get("minimo") or v["cierre"] for v in velas[-21:] if v.get("cierre")]
    obj = max(v3) if v3 and max(v3) > precio * 1.03 else None
    piso = min(v1) if v1 and min(v1) < precio * 0.98 else None
    return obj, piso


def _m(x, d: int = 2) -> str:
    """Número a la argentina: 1.234,56."""
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _cob(c: dict) -> str:
    mon = "US$ " if c.get("moneda") in ("USD", "US$") else "$"
    return f"{c['fecha'][8:10]}/{c['fecha'][5:7]} {mon}{_m(c['total']) if c.get('total') is not None else '—'}"


def _f(x):
    return None if x is None else round(x, 2)


def _tecnico_cercano(velas: list[dict], precio: float) -> float | None:
    v1 = [v.get("maximo") or v["cierre"] for v in velas[-21:] if v.get("cierre")]
    return max(v1) if v1 and max(v1) > precio * 1.03 else None


def alarma_correr(compra: float, maximo: float) -> float:
    """27/12: CEDEAR que ya llegó al objetivo de su idea. Alarma 20% debajo del máximo, nunca debajo de la compra."""
    return round(max(compra, maximo * 0.80), 2)


def para_cartera(cartera: list[dict], titulo, velas_de, opinion: dict, propuestas: list[dict], consensos: dict,
                 precio_usa: dict, ministro: list[dict] | None, cobros: list[dict], penitencia: dict | None = None,
                 alertas: dict | None = None, hora: str | None = None, libreta: list[dict] | None = None) -> dict:
    """Devuelve {ticker: {...}} para cada posición de la cartera."""
    out = {}
    min_por = {m.get("ticker"): m for m in ministro or []}
    abiertas = {p["ticker"]: p for p in propuestas if p.get("decision") == "aprobada"
                and (p.get("seguimiento") or {}).get("estado") in ("abierta", "pendiente")}
    for pos in cartera:
        tk = str(pos.get("ticker") or "").upper()
        t = titulo(tk) if tk else None
        if not tk:
            continue
        if not t or not t.get("ultimo"):
            prox = [c for c in cobros if c.get("ticker") == tk][:2]
            # sin precio en esta ronda (renta fija que opera poco): igual se muestra lo que vas a cobrar
            out[tk] = {"ticker": tk, "grupo": "renta fija", "consejo": "Mantener", "motivo": "Renta fija: se tiene para cobrar.",
                       "proyeccion": ("Próximos cobros: " + "; ".join(_cob(c) for c in prox)) if prox else "Sin cobros en los próximos 60 días."}
            continue
        precio, grupo = float(t["ultimo"]), t.get("grupo")
        compra = float(pos.get("precio") or 0) or None
        res = round((precio / compra - 1) * 100, 1) if compra else None
        op = opinion.get(tk) or {}
        x = {"ticker": tk, "grupo": grupo, "precio": precio, "variacion": t.get("variacion"), "compra": compra, "resultado_pct": res,
             "mesa": op.get("veredicto"), "favor": op.get("favor"), "contra": op.get("contra")}
        if grupo in RF:
            m = min_por.get(tk) or {}
            prox = [c for c in cobros if c.get("ticker") == tk][:2]
            x["consejo"] = "Vigilar" if (m.get("dir") or 0) < 0 else "Mantener"
            x["motivo"] = ("Renta fija: se tiene para cobrar. " + (m.get("texto") or "")).strip()
            x["proyeccion"] = ("Próximos cobros: " + "; ".join(_cob(c) for c in prox)) if prox else "Sin cobros en los próximos 60 días."
            out[tk] = x
            continue
        velas = velas_de(tk) or []
        rg = _rango(velas, precio)
        try:
            from .estructura import frase as _fr, leer as _leer
            est_ = _leer(velas, precio, grupo)
            if est_:
                x["estructura"] = {**est_, "frase": _fr(est_)}
        except Exception as ex:
            print(f"[proyección] estructura {tk}: {ex}")
        # el máximo desde que lo compraste (para no devolver la ganancia)
        if pos.get("fecha"):
            # el día de la compra no cuenta su máximo (pudo ser ANTES de que compraras): se toma desde el día siguiente
            from datetime import date as _hoy
            mx = [v.get("maximo") or v["cierre"] for v in velas if v.get("fecha", "") > pos["fecha"] and v.get("cierre")]
            mx.append(float(t.get("maximo") or precio) if _hoy.today().isoformat() > pos["fecha"] else precio)
            mx.append(compra or precio)
            x["max_desde_compra"] = max(mx)
        p = abiertas.get(tk)
        if not p and pos.get("propuesta_id"):
            # 25/11 (TGSU2): una posición de 1 a 12 meses comprada por una propuesta de la mesa tiene su plan (alarma y objetivo).
            # Antes se ignoraba, se usaba el piso técnico de un mes (2% abajo) y al +3% pedía subir la alarma a la compra:
            # al otro día, con $15 de ruido, decía "VENDÉ TODO".
            p = next((q for q in propuestas if q.get("id") == pos["propuesta_id"] and (q.get("plan") or {}).get("stop")), None)
        objetivo = piso = None
        fuente = None
        # la idea que te hizo comprar (Anticipador, Cazador, Corresponsal...): su objetivo es el que se probó, y manda
        idea = None
        if not p and pos.get("fecha") and libreta:
            from datetime import date as _d
            fc = _d.fromisoformat(pos["fecha"])
            cand = [x for x in libreta if x.get("ticker") == tk and x.get("origen") not in ("anticipo",) and x.get("ref") and x.get("objetivo_pct")
                    and x["fecha"] <= pos["fecha"] and (fc - _d.fromisoformat(x["fecha"])).days <= 7]
            idea = max(cand, key=lambda y: y["fecha"]) if cand else None
        NOM_IDEA = {"anticipador": "Anticipador", "anticipador_arg": "Anticipador ARG", "anticipador_mundo": "Anticipador Mundo",
                    "ganadores": "Cazador de ganadores", "profesionales": "Herramientas de Wall Street", "mundo": "Corresponsal", "oportunidad": "Oportunidad"}
        if p:
            objetivo, piso = p["plan"].get("objetivo"), p["plan"].get("stop")
            fuente = "plan del Comité" if p.get("decision") == "aprobada" else f"plan de la mesa (posición a {p.get('meses') or 'varios'} meses)"
        elif idea:
            objetivo = float(idea["ref"]) * (1 + float(idea["objetivo_pct"]) / 100)
            fuente = f"objetivo de la idea del {NOM_IDEA.get(idea['origen'], idea['origen'])} (+{idea['objetivo_pct']:.0f}% desde {_m(float(idea['ref']))}): es lo que se probó"
            _, piso = _tecnico(velas, precio)
            if piso is None and rg:
                piso = rg[0]
        else:
            co = consensos.get(tk) or {}
            us = precio_usa.get(tk)
            o2, piso = _tecnico(velas, precio)
            if grupo == "cedears" and co.get("objetivo") and us:
                obj_an = float(co["objetivo"]) / us * precio
                n_an = (co.get("buy") or 0) + (co.get("hold") or 0) + (co.get("sell") or 0)
                if obj_an <= precio * 1.6:
                    objetivo, fuente = obj_an, f"promedio de {n_an} analistas de Wall Street"
                else:  # un objetivo de +60% o más es de antes de una caída grande: se usa el técnico cercano
                    oc = _tecnico_cercano(velas, precio) or o2
                    if oc:
                        objetivo = oc
                        fuente = f"técnico (máximo del último mes); los analistas apuntan a {_m(obj_an, 0)} (+{(obj_an / precio - 1) * 100:.0f}%), muy lejos"
            if objetivo is None and o2:
                objetivo, fuente = o2, "técnico (máximo de 3 meses)"
            # un objetivo técnico muy lejano (+30% o más) no es realista a un mes: se usa el techo normal de un mes
            if rg and (objetivo is None or (fuente or "").startswith("técnico") and objetivo > precio * 1.3):
                if objetivo:
                    fuente = f"techo normal a 1 mes (el máximo reciente, {_m(objetivo, 0)}, queda {(objetivo / precio - 1) * 100:.0f}% arriba)"
                else:
                    fuente = "techo normal a 1 mes (no hay un máximo reciente arriba)"
                objetivo = rg[1]
            if piso is None and rg:
                piso = rg[0]
        # tu propio stop (una alerta de baja que dice "stop", en tus alertas o en la posición) manda sobre el técnico
        mio = [al for al in list((alertas or {}).get(tk, [])) + list(pos.get("alertas") or [])
               if al.get("tipo") == "baja" and any(w in str(al.get("nota", "")).lower() for w in ("stop", "alarma de venta"))
               and "cerca" not in str(al.get("nota", "")).lower()
               and al.get("moneda", "ARS") == "ARS" and al.get("nivel")]
        if mio and not p:
            piso = max(float(al["nivel"]) for al in mio)
        # la idea ya llegó a su objetivo: no se vende por eso. Se busca el SIGUIENTE objetivo (lo que todavía puede subir)
        # y se deja correr con un stop que sube solo. Así no se vende a 3.600 algo que puede ir a 5.000.
        corre = False
        # 27/12 (probado con la historia, rama claude/prueba-dejar-correr): en CEDEARs la alarma pegada (3% debajo del objetivo, 6% del
        # máximo) vendía casi siempre a las 2 o 3 semanas. Desde que cierra en el objetivo la alarma va 20% debajo del máximo y nunca
        # debajo de la compra, aunque después el precio vuelva a quedar debajo del objetivo. Una alarma que ya pusiste no se baja.
        toco = bool(idea and objetivo and compra and objetivo > compra and grupo == "cedears" and pos.get("fecha") and
                    (precio >= objetivo * 0.99 or any((v.get("cierre") or 0) >= objetivo * 0.99 for v in velas if v.get("fecha", "") > pos["fecha"])))
        if toco:
            from datetime import date as _dt
            from .seguimiento_cartera import ruedas_entre
            lvl_ = alarma_correr(compra, x.get("max_desde_compra") or precio)
            ult3 = [v["cierre"] for v in velas if v.get("cierre") and v.get("fecha", "") > pos["fecha"]][-3:]
            # posición a meses (40 ruedas o más): sigue con su plan, como siempre. Y si perforó la alarma hace 3 ruedas o más, ya pasó el
            # momento que se probó: siguen las reglas de antes (si no, el primer día pediría vender papeles que cayeron hace semanas).
            larga = bool(pos.get("vence") and ruedas_entre(_dt.fromisoformat(pos["fecha"]), _dt.fromisoformat(pos["vence"])) >= 40)
            vieja = precio <= lvl_ and len(ult3) == 3 and max(ult3) <= lvl_
            toco = not larga and not vieja
        if toco:
            x["toco_objetivo"], x["alarma_propia"], x["alarma_correr"] = True, bool(mio), lvl_
            if not mio:
                piso = x["alarma_correr"]  # el piso técnico de un mes queda pegado al precio: acá manda la alarma de dejar correr
        if idea and objetivo and (precio >= objetivo * 0.99 or toco):
            x["objetivo_idea"] = _f(objetivo)
            co = consensos.get(tk) or {}
            us = precio_usa.get(tk)
            sig, f_sig = None, None
            if grupo == "cedears" and co.get("objetivo") and us:
                oa = float(co["objetivo"]) / us * precio
                if precio * 1.03 < oa <= precio * 1.6:
                    n_an = (co.get("buy") or 0) + (co.get("hold") or 0) + (co.get("sell") or 0)
                    sig, f_sig = oa, f"promedio de {n_an} analistas de Wall Street"
            if sig is None and rg and rg[1] > precio * 1.03:
                sig, f_sig = rg[1], "techo normal a 1 mes según cómo se viene moviendo"
            if not sig and toco and precio < objetivo * 0.99:
                sig, f_sig = objetivo, "volver al objetivo de la idea"
            if sig:
                fuente = (f"ya cumplió el objetivo de la idea ({_m(objetivo, 0)}); siguiente: {f_sig}")
                objetivo, corre = sig, True
        pot = round((objetivo / precio - 1) * 100, 1) if objetivo else None
        a_piso = round((piso / precio - 1) * 100, 1) if piso else None
        mesa = op.get("veredicto")
        if piso and precio <= piso and (hora or "11:00") >= "11:00":  # 03/11: antes de las 11 no hay precio real
            consejo, motivo = "Vender", ("Tocó la alarma de dejar correr (20% debajo del máximo, nunca debajo de tu compra): salí." if toco and not mio else
                                         "Perforó el piso" + (" (stop del plan)" if p else "") + ": la idea no se está dando.")
        elif a_piso is not None and a_piso > -3:
            consejo, motivo = "Vigilar", f"Está a {_m(abs(a_piso), 1)}% del piso: si lo perfora, salir."
        elif corre and mesa != "en contra":
            consejo, motivo = "Dejar correr", (f"Llegó al objetivo de la idea ({_m(x['objetivo_idea'], 0)}) y todavía puede subir: próximo objetivo "
                                               f"{_m(objetivo, 0)} (+{pot:.0f}%). No vender: " + ("la alarma va 20% debajo del máximo y nunca debajo de tu compra." if toco else
                                                                                       "subir el stop para no devolver lo ganado."))
        elif corre:
            consejo, motivo = "Tomar parte", "Llegó al objetivo de la idea y la mesa hoy está en contra: asegurar una parte."
        elif idea and objetivo and (precio >= objetivo or (idea.get("estado") == "se_dio" and pot is not None and pot <= 6)):
            consejo, motivo = "Tomar ganancia", ("Llegó (o está llegando) al objetivo del plan: los agentes analizan si conviene seguir o salir." if p else "Llegó (o está llegando) al objetivo de la idea que te hizo comprar: vendé al menos la mitad. Si esperás más, lo podés devolver.")
        elif pot is not None and pot <= 3:
            consejo, motivo = "Tomar ganancia", "Está a menos de 3% del objetivo: la mayor parte de la suba ya se dio."
        elif mesa == "en contra" and (res or 0) > 0:
            consejo, motivo = "Tomar parte", "La mesa hoy está en contra y vas ganando: asegurar una parte."
        elif mesa == "en contra":
            consejo, motivo = "Vigilar", "La mesa hoy está en contra: respetar el piso sin dudar."
        elif mesa == "a favor" and pot is not None and pot >= 15 and (res is None or res <= 5):
            consejo, motivo = "Mantener / se puede sumar", f"La mesa está a favor y le queda {pot:.0f}% hasta el objetivo."
        else:
            consejo, motivo = "Mantener", ("La mesa está a favor." if mesa == "a favor" else "Sin señales fuertes en ningún sentido.") + \
                (f" Le queda {pot:.0f}% hasta el objetivo." if pot and pot > 0 else "")
        if penitencia and tk in penitencia:  # 27/12: solo avisa. Antes iba primero y tapaba el «Vender» al tocar la alarma
            motivo += " Ojo: la mesa perdió sus 2 últimas ideas con este papel."
        from ..nucleo.calc import spread_pct
        sp = spread_pct(t, hora)
        if sp and sp >= 2:
            x["aviso_spread"] = (f"Diferencia entre compra y venta: {_m(sp, 1)}%. Si vendés, hacelo con orden límite cerca de la punta "
                                 f"compradora ({_m(t['compra'])}), nunca a mercado: perderías esa diferencia de golpe.")
        x.update(consejo=consejo, motivo=motivo, objetivo=_f(objetivo), fuente_objetivo=fuente, potencial_pct=pot,
                 piso=_f(piso), a_piso_pct=a_piso, rango_1m=[_f(rg[0]), _f(rg[1])] if rg else None,
                 principal=op.get("principal"))
        out[tk] = x
    return out
