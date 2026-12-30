"""Qué mostraría que la idea está equivocada (29/12/2026, idea del "abogado del diablo" de un tweet, aprobada por Clau).

El bajista ya dice qué puede salir mal. Esto agrega, en cada propuesta de compra, el HECHO del negocio que la desmentiría y el DATO
donde mirarlo. La baja de precio no cuenta: de eso se ocupa la alarma.

SOLO INFORMA: corre después del auditor, con la propuesta ya cerrada. No vota, no frena, no cambia cantidad, alarma ni objetivo, y no
es motivo de venta. Una consulta corta de IA (modelo rápido) por propuesta que te llega; sin IA, o si la respuesta no sirve, va una regla.
La fecha del balance la pone el calendario de la mesa, nunca la IA. Una respuesta con números que no están en los datos se descarta.
"""
from __future__ import annotations

import json
import re

from .balances import NO_EMPRESA as _FONDOS, simbolo
from .fundamentos import NO_EMPRESA as _NO_EMPRESA

NO_EMPRESA = set(_FONDOS) | set(_NO_EMPRESA)
MAX_IA = 5
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_PRECIO = re.compile(r"\b(precio|cotizaci[oó]n|cotiza\w*|alarma|stop|soporte|resistencia|media de \d+|perfora\w*|rsi|macd)\b", re.I)
_ORDEN = re.compile(r"\b(vend[eé]|vender|compr[aá]|comprar|sal[ií]|salir)\b", re.I)
_BALANCE = re.compile(r"\b(balances?|trimestr\w*|resultados)\b", re.I)

SISTEMA = ("Sos el abogado del diablo de una mesa de dinero argentina. Te paso una compra propuesta. Decí qué HECHO, que se pueda comprobar, "
           "mostraría que la idea estaba equivocada, y qué DATO concreto hay que mirar para saberlo. Tiene que salir de los motivos de ESTA idea. "
           "No vale que baje el precio ni nada del gráfico: de eso se ocupa la alarma. No des órdenes de comprar ni de vender. "
           "No inventes números, fechas ni noticias: usá solo lo que está en los datos. Castellano rioplatense simple, sin jerga. "
           "'hecho' completa la frase 'La idea estaría equivocada si...' (máximo 20 palabras); 'dato', máximo 12 palabras. "
           'Formato: {"hecho": "...", "dato": "..."}')


def _simbolos(tk: str) -> set[str]:
    return {x for x in (tk, tk[:-1] if len(tk) > 3 and tk[-1] in "DC" else None, simbolo(tk)) if x}


def fecha_balance(tk: str, eventos: list[dict] | None, hoy: str) -> str | None:
    s = _simbolos(tk)
    return min((str(e["fecha"]) for e in eventos or [] if e.get("tipo") == "balance" and e.get("ticker") in s and str(e.get("fecha") or "") >= hoy), default=None)


def por_reglas(tk: str, grupo: str | None) -> dict | None:
    """Respaldo sin IA. Si no hay algo concreto para decir (fondos, índices, metales), no dice nada."""
    g = str(grupo or "").lower()
    if g in ("acciones", "cedears"):
        if _simbolos(tk) & NO_EMPRESA:
            return None
        return {"hecho": "el próximo balance muestra menos ventas y menos ganancia que hace un año", "dato": "ventas y ganancia contra el mismo trimestre del año anterior"}
    if g == "ons":
        return {"hecho": "la empresa pide postergar o cambiar un pago", "dato": "avisos de pago y hechos relevantes de la empresa"}
    if g == "soberanos":
        return {"hecho": "el riesgo país sube y se queda arriba", "dato": "riesgo país, semana contra semana"}
    return None


def _limpio(x, tope: int) -> str:
    t = re.sub(r"\s+", " ", str(x or "")).strip().strip(".").strip()
    t = re.sub(r"^(la idea estar[ií]a equivocada )?si\s+", "", t, flags=re.I)
    return t if 8 <= len(t) <= tope else ""


def sirve(r, datos: str) -> dict | None:
    """La respuesta de la IA, o None si es vaga de forma, habla del precio, da una orden o trae un número que no está en los datos."""
    if not isinstance(r, dict):
        return None
    h, d = _limpio(r.get("hecho"), 200), _limpio(r.get("dato"), 120)
    junto = f"{h} {d}"
    if not h or not d or _PRECIO.search(junto) or _ORDEN.search(junto):
        return None
    if set(_NUM.findall(junto)) - set(_NUM.findall(datos)):
        return None
    return {"hecho": h, "dato": d}


def _datos(p: dict) -> str:
    x = {"ticker": p.get("ticker"), "sector": p.get("sector"), "por_que_se_propone": str(p.get("resumen_jefe") or "")[:700],
         "a_favor": [str(s.get("texto") or "")[:200] for s in p.get("senales") or [] if (s.get("direccion") or 0) > 0][:5],
         "en_contra": [str(s.get("texto") or "")[:200] for s in p.get("senales") or [] if (s.get("direccion") or 0) < 0][:4],
         "bajista": str((p.get("debate") or {}).get("bajista") or "")[:400], "libros": [str(b)[:200] for b in p.get("libros") or []][:3]}
    return json.dumps({k: v for k, v in x.items() if v}, ensure_ascii=False, default=str)[:4000]


def anotar(p: dict, grupo: str | None, eventos: list[dict] | None, hoy: str, ia=None) -> dict:
    """Agrega p['equivocada'] a una propuesta. No toca nada más."""
    tk, r, fuente = str(p.get("ticker") or "").upper(), None, "ia"
    if ia is not None and getattr(ia, "disponible", False):
        datos = _datos(p)
        r = sirve(ia.json(SISTEMA, datos, rapido=True, max_tokens=250), datos)
    if r is None:
        r, fuente = por_reglas(tk, grupo), "reglas"
    if r is None:
        return p
    txt = f"La idea estaría equivocada si {r['hecho']}. Qué mirar: {r['dato']}."
    f = fecha_balance(tk, eventos, hoy) if _BALANCE.search(txt) else None
    if f:
        txt += f" Próximo balance: {int(f[8:10])}/{int(f[5:7])}."
    return {**p, "equivocada": {**r, "fecha": f, "fuente": fuente, "texto": txt}}


def anotar_todas(nuevas: list[dict], grupo_de, eventos, hoy: str, ia=None) -> list[dict]:
    """Una falla en una propuesta la deja como estaba: nunca se pierde ni se frena por esto."""
    out = []
    for i, p in enumerate(nuevas):
        try:
            out.append(anotar(p, grupo_de(p.get("ticker")), eventos, hoy, ia if i < MAX_IA else None))
        except Exception as ex:
            print(f"[equivocada] {type(ex).__name__}")
            out.append(p)
    return out
