"""Debate alcista contra bajista de cada papel (01/12, pedido de Clau: "un analista de variación bajista alcista").

Para cada acción o CEDEAR que tenés (y los de Mi lista) dos analistas discuten con los datos que ya juntó la mesa:
- 🐂 el ALCISTA arma el mejor argumento para que suba,
- 🐻 el BAJISTA, el mejor argumento para que baje (qué puede salir mal),
y al final se dice qué pesa más hoy. Usan solo lo que hay en la mesa: señales de los agentes, noticias de la empresa,
último balance (analista de balances), fundamentos, proyección a un mes y el plan (alarma, objetivo, plazo).

Con clave de IA lo escribe Claude (modelo rápido, una consulta por papel); sin IA, se arma con reglas.

Es SOLO lectura: no cambia MANTENER/VENDER. Criterio de Clau para posiciones a meses: se vende solo por la alarma,
por el objetivo, por fin de plazo o por un hecho relevante; nunca para "asegurar ganancia". Cuando vence el plazo,
si pesa lo alcista conviene estirarlo.
"""
from __future__ import annotations

from .revision import NOMBRES

MAX_IA = 15
REGLAS_CLAU = ("Reglas del inversor: las posiciones a meses se venden SOLO si toca la alarma, llega al objetivo (y ahí se "
               "deja correr), vence el plazo o hay un hecho relevante de la empresa. Nunca se vende para asegurar ganancia. "
               "Si al vencer el plazo hay proyección de suba, se estira. Las posiciones marcadas largo_plazo no se venden.")


def _base(tk: str) -> str:
    return tk[:-1] if tk[-1:] in ("D", "C") and len(tk) > 3 else tk


def _senales(estado: dict, tk: str) -> list[dict]:
    b = _base(tk)
    out = [s for s in estado.get("senales") or [] if s.get("ticker") in (tk, b) and abs(s.get("direccion") or 0)
           and (s.get("fuerza") or 0) >= 0.2 and s.get("texto")]
    vistos, unicas = set(), []
    for s in sorted(out, key=lambda s: -(s.get("fuerza") or 0)):
        k = str(s["texto"])[:60]
        if k not in vistos:
            vistos.add(k)
            unicas.append(s)
    return unicas


def expediente(tk: str, c: dict | None, estado: dict, balance: dict | None, fundamentos: str = "") -> dict:
    """Todo lo que la mesa sabe del papel, en criollo, para que discutan."""
    pr = (estado.get("precios") or {}).get(tk) or {}
    proy = (estado.get("proyeccion_cartera") or {}).get(tk) or {}
    ss = _senales(estado, tk)
    exp = {"ticker": tk, "precio": pr.get("ultimo") or proy.get("precio"), "variacion_ayer": pr.get("variacion"),
           "a_favor": [f"{NOMBRES.get(s['agente'], s['agente'])}: {str(s['texto'])[:220]}" for s in ss if s["direccion"] > 0][:6],
           "en_contra": [f"{NOMBRES.get(s['agente'], s['agente'])}: {str(s['texto'])[:220]}" for s in ss if s["direccion"] < 0][:6],
           "fuerza_favor": round(sum(s.get("fuerza") or 0 for s in ss if s["direccion"] > 0), 2),
           "fuerza_contra": round(sum(s.get("fuerza") or 0 for s in ss if s["direccion"] < 0), 2)}
    if balance and balance.get("veredicto") not in (None, "sin_datos"):
        exp["ultimo_balance"] = balance.get("frase")
        exp["balance_veredicto"] = balance.get("veredicto")
    if fundamentos:
        exp["fundamentos"] = fundamentos
    if proy.get("proyeccion"):
        exp["proyeccion"] = str(proy["proyeccion"])[:300]
    if proy.get("rango_1m"):
        exp["rango_a_un_mes"] = proy["rango_1m"]
    try:  # 21/12: cómo está contra sus pares (ratios con bandas): un caro/barato relativo sirve para rotar sin cambiar de tema
        from .ratios import dato
        rat = dato(estado.get("ratios"), tk)
        if rat:
            exp["ratios_con_pares"] = rat
    except Exception:
        pass
    try:  # 23/12: el Entrenador aporta cómo se viene operando el papel (no opina del papel)
        from .entrenador import dato as _dato_ent
        con = _dato_ent(estado.get("entrenador"), tk)
        if con:
            exp["conducta_del_inversor"] = con
    except Exception:
        pass
    if c:
        alarmas = [float(a["nivel"]) for a in c.get("alertas") or [] if a.get("tipo") == "baja" and a.get("nivel")]
        exp["plan"] = {"compra": c.get("precio"), "alarma": max(alarmas) if alarmas else None,
                       "objetivo": c.get("objetivo_idea"), "vence": c.get("vence"), "largo_plazo": bool(c.get("largo_plazo"))}
        try:  # 23/12: el plan medido desde el precio de hoy (lo mismo que ve Clau en el gráfico)
            from . import recorrido
            rec = recorrido.frase(recorrido.medir(c, exp["precio"], proy))
            if rec:
                exp["plan_desde_hoy"] = rec
        except Exception as ex:
            print(f"[debate] recorrido: {type(ex).__name__}")
    return exp


def por_reglas(exp: dict) -> dict:
    """Respaldo sin IA: los dos mejores argumentos de cada lado y qué pesa más."""
    fav, con = list(exp.get("a_favor") or []), list(exp.get("en_contra") or [])
    pf, pc = exp.get("fuerza_favor") or 0, exp.get("fuerza_contra") or 0
    bv = exp.get("balance_veredicto")
    if bv == "bueno":
        fav.insert(0, "Balance: " + str(exp.get("ultimo_balance") or "bueno"))
        pf += 0.5
    elif bv == "malo":
        con.insert(0, "Balance: " + str(exp.get("ultimo_balance") or "flojo"))
        pc += 0.5
    alc = " ".join(x.rstrip(".") + "." for x in fav[:2]) or "Ningún analista ve motivos fuertes para que suba."
    baj = " ".join(x.rstrip(".") + "." for x in con[:2]) or "Ningún analista ve motivos fuertes para que baje."
    if pf >= pc + 0.4:
        pesa = "alcista"
    elif pc >= pf + 0.4:
        pesa = "bajista"
    else:
        pesa = "parejo"
    return {"alcista": alc, "bajista": baj, "pesa": pesa,
            "por_que": f"{len(exp.get('a_favor') or [])} analistas a favor y {len(exp.get('en_contra') or [])} en contra"
                       + (f"; balance {'bueno' if bv == 'bueno' else 'flojo' if bv == 'malo' else 'mixto'}" if bv else ""),
            "fuente": "reglas"}


def con_ia(ia, exp: dict) -> dict | None:
    if not (ia and getattr(ia, "disponible", False)):
        return None
    import json
    sistema = ("Sos parte de una mesa de dinero argentina. Hacé un debate corto sobre UN papel entre dos analistas, usando "
               "SOLO los datos del expediente (no inventes números ni noticias). El ALCISTA da el mejor argumento para que "
               "suba en las próximas semanas; el BAJISTA, el mejor argumento para que baje (qué puede salir mal). Cada uno, "
               "máximo 2 oraciones, en castellano rioplatense simple, sin jerga. Después decí qué pesa más hoy: "
               "'alcista', 'bajista' o 'parejo', y por qué en una oración. Si los fundamentos traen lo que diría Buffett "
               "(ventaja duradera, rendimiento para el dueño, valor), usalo como argumento de fondo, no de semanas. "
               "Si hay conducta_del_inversor, es sobre cómo opera él: no la uses como argumento de que el papel sube o baja. "
               "Si hay plan_desde_hoy, compará lo que queda hasta el objetivo con lo que hay hasta la alarma. Que esté cerca de la "
               "alarma, o que ya vaya ganando o perdiendo, no es por sí solo un motivo para que el papel suba o baje. "
               "Es una lectura, no una orden de venta. " + REGLAS_CLAU +
               ' Formato: {"alcista": "...", "bajista": "...", "pesa": "alcista|bajista|parejo", "por_que": "..."}')
    r = ia.json(sistema, json.dumps(exp, ensure_ascii=False, default=str)[:5000], rapido=True, max_tokens=500)
    if not isinstance(r, dict) or not r.get("alcista") or not r.get("bajista"):
        return None
    pesa = str(r.get("pesa") or "parejo").lower()
    return {"alcista": str(r["alcista"]).strip()[:400], "bajista": str(r["bajista"]).strip()[:400],
            "pesa": pesa if pesa in ("alcista", "bajista", "parejo") else "parejo",
            "por_que": str(r.get("por_que") or "").strip()[:300], "fuente": "ia"}


def armar(papeles: list[tuple[str, dict | None]], estado: dict, balances: dict | None = None,
          fundamentos: dict | None = None, ia=None) -> dict:
    """{ticker: {alcista, bajista, pesa, por_que, fuente}} para las acciones y CEDEARs de la lista `papeles`."""
    out, usadas = {}, 0
    for tk, c in papeles:
        tk = str(tk or "").upper()
        if not tk or tk in out:
            continue
        exp = expediente(tk, c, estado, (balances or {}).get(tk), (fundamentos or {}).get(tk, ""))
        d = None
        if usadas < MAX_IA:
            d = con_ia(ia, exp)
            usadas += 1 if ia and getattr(ia, "disponible", False) else 0
        out[tk] = d or por_reglas(exp)
    return out


def linea(d: dict | None) -> str:
    if not d:
        return ""
    pesa = {"alcista": "pesa más lo alcista", "bajista": "pesa más lo bajista", "parejo": "está parejo"}[d.get("pesa", "parejo")]
    return (f"🐂 {d['alcista'].rstrip('.')}. 🐻 {d['bajista'].rstrip('.')}. ⚖️ Hoy {pesa}"
            + (f": {d['por_que'].rstrip('.')}" if d.get("por_que") else "") + ".")
