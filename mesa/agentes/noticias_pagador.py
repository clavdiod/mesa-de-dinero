"""29/12 (Clau): noticias de quien te tiene que pagar. La lista "Para cobrar" puso primera a Pecom sin avisar del incendio de su planta.

Mira los últimos 100 días (así entra siempre el último balance trimestral) y solo lo que toca la capacidad de pago: no pagar,
reestructurar, pérdidas, baja de nota, accidentes graves y problemas con la Justicia. Informa: no saca a nadie de la lista.
Con 2 titulares serios o más, la manda al final de su grupo. Gratis (Google Noticias), dos búsquedas por emisor en el cierre: la general y una dirigida a problemas.
No encontrar nada no prueba que no haya nada: se dice "no encontré", nunca "está todo bien".
"""
from __future__ import annotations

import re
import time
import unicodedata

DIAS = 100
PROBLEMAS = "(pérdidas OR deuda OR default OR concurso OR calificación OR incendio OR Justicia OR endeudarse)"
TOPE_SEG = 90  # toda la lectura junta
MOTIVOS = [  # (motivo, patrón) en orden de gravedad; sobre el titular sin tildes y en minúsculas
    ("no pagó o puede no pagar", r"\bdefault\b|\bimpag|cesacion de pagos|no (?:pago|pagara|pudo pagar)\b|incumpl\w* (?:de |del |el |un |los )?(?:pago|vencimiento)|"
                                 r"cheques? rechazados?|concurso (?:preventivo|de acreedores)|\bquiebra\b|convocatoria de acreedores"),
    ("quiere cambiar su deuda", r"(?:reestructur|renegoci|reperfil)\w* (?:\w+ ){0,3}(?:deuda|vencimiento|pasivo|bono|letra)|canje (?:forzoso|obligatorio)"),
    ("le bajaron la nota", r"(?:baj|rebaj|recort|degrad)\w* (?:\w+ ){0,3}(?:calificacion|nota)\b|perspectiva negativa|downgrade"),
    ("le cuesta más caro endeudarse", r"(?:margen|tasa|interes)\w* (?:\w+ ){0,2}(?:\d+ ?% )?mas (?:alt|car)\w*.{0,40}(?:endeud|deuda)|mercado (?:le )?paso factura"),
    ("accidente grave", r"\bincendi|\bexplosi|\bexplot[oa]\b (?!el|la|un|yac)|\bderrame|contaminaci"),
    ("problema con la Justicia", r"allana|\bfraude|\bestafa|lavado de|\bembarg|amparo ambiental|(?:justicia|juez|jueza|fallo)\b.{0,40}\b(?:orden|oblig|intim|conden|proces|imput)|querell"),
    ("perdió plata o ventas", r"perdi\w* (?:\w+ ){0,3}(?:\$|u\$s|us\$|usd|millon)|perdidas? (?:\w+ ){0,3}(?:\$|u\$s|us\$|usd|millon|record|operativ|net)|"
                              r"(?:caida|desplome|derrumbe) (?:\w+ ){0,2}ventas|cierr\w* (?:\w+ ){0,2}planta|despidos? masiv"),
]
SOLO_EMPRESAS = ("accidente grave", "problema con la Justicia", "perdió plata o ventas")  # en una provincia no dicen si paga
_MOTIVOS = [(m, re.compile(p)) for m, p in MOTIVOS]
# lo mismo dicho al revés no es una mala noticia
_BUENO = re.compile(r"evit\w* (?:el |la |un |una )?(?:default|quiebra|concurso)|sal(?:e|io|ir) del? (?:default|concurso)|levant\w* (?:el |la )?(?:embargo|concurso)|"
                    r"simulacro|le vaciaron|\bclientes?\b|\busuari[oa]s?\b|redu(?:ce|jo) (?:\w+ ){0,2}perdidas|sin perdidas|apag\w* (?:el |un )?incendio|donaci|absuel|sobrese")


def _plano(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


def _config() -> dict:
    import yaml
    from ..nucleo.config import RAIZ
    return (yaml.safe_load((RAIZ / "config" / "emisores_noticias.yaml").read_text(encoding="utf-8")) or {}).get("emisores") or {}


def nombre(desc: str) -> str:
    """'HAVANNA S.A. Clase I' -> 'HAVANNA'."""
    n = re.split(r"\s+(?:Clase|Serie|Cl\.|Class)\b", desc or "", flags=re.I)[0]
    return re.sub(r"[\s,]+S\.?\s?A(?:\.?\s?[A-Z])*\.?$", "", n.strip(), flags=re.I).strip()


def a_quien_buscar(desc: str, conf: dict | None = None) -> dict | None:
    """{buscar, titulo} o None (Tesoro y provincias: su riesgo ya lo miran el riesgo país y el Ministro)."""
    d = _plano(desc)
    for k, v in (_config() if conf is None else conf).items():
        if _plano(k) in d:
            return v
    n = nombre(desc)
    if len(n) < 5 or re.search(r"tesoro nacional|titulo publ|provincia|^cordoba\b|letra", d):
        return None
    return {"buscar": f'"{n}"', "titulo": [n]}


def motivo(titulo: str) -> str | None:
    t = _plano(titulo)
    if _BUENO.search(t):
        return None
    return next((m for m, p in _MOTIVOS if p.search(t)), None)


def clasificar(titulares: list[dict], palabras: list[str], sin: list[str] | None = None, exige: list[str] | None = None) -> list[dict]:
    """Solo los titulares serios y que nombran al emisor, del más nuevo al más viejo, sin repetidos.
    exige (31/12, provincias): además tiene que hablar de su deuda; un incendio o un allanamiento en Santa Fe no es que Santa Fe no pague."""
    def _pal(ps):
        return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(_plano(p)) + (r"(?!\w)" if p[-1:].isalnum() else "") for p in ps) + ")")  # "RD$" va pegado al número
    pat, otro, deuda = _pal(palabras), _pal(sin) if sin else None, _pal(exige) if exige else None
    out, vistos = [], set()
    for n in sorted(titulares, key=lambda x: x.get("fecha") or "", reverse=True):
        t = re.sub(r"\s+-\s+[^-]{2,60}$", "", n.get("titulo") or "")  # Google agrega " - Medio"
        k = _plano(t)[:60]
        if k in vistos or not pat.search(_plano(t)) or (otro and otro.search(_plano(t))):
            continue
        vistos.add(k)
        if deuda and not deuda.search(_plano(t)):
            continue
        m = motivo(t)
        if m and not (deuda and m in SOLO_EMPRESAS):
            out.append({"titulo": t[:180], "link": n.get("link"), "fecha": (n.get("fecha") or "")[:10], "motivo": m})
    return out


def agregar(prop: dict, buscar=None, tope: float = TOPE_SEG) -> dict:
    """Le agrega 'noticias' a cada ON y bono de la lista y manda al final a los que tienen 2 titulares serios o más.
    noticias = {revisado, n, serias: [...], grave}. revisado False = no se pudo leer (se dice, no se calla)."""
    if buscar is None:
        from ..datos.gratis import buscar_noticias

        def buscar(q: str) -> list[dict]:
            return [n for c in (q, f"{q} {PROBLEMAS}") for n in buscar_noticias(f"{c} when:{DIAS}d", horas=DIAS * 24, max_items=100)]
    conf, cache, t0 = _config(), {}, time.monotonic()
    for g in ("ons", "pesos", "provincias", "provincias_mias"):
        for x in prop.get(g) or []:
            q = a_quien_buscar(x.get("descripcion") or "", conf)
            if not q:
                continue
            if q["buscar"] not in cache:
                res = {"revisado": False, "n": 0, "serias": [], "grave": False}
                if time.monotonic() - t0 < tope:
                    try:
                        tit = buscar(q["buscar"])
                        ser = clasificar(tit, q["titulo"], q.get("sin"), q.get("exige"))
                        # sin ningún titular no se distingue "no hay noticias" de "no contestó": queda n=0 y la web lo aclara
                        res = {"revisado": True, "n": len(tit), "serias": ser[:4], "grave": len(ser) >= 2}
                    except Exception as ex:
                        print(f"[noticias_pagador] {q['buscar']}: {ex}")
                cache[q["buscar"]] = res
            x["noticias"] = cache[q["buscar"]]
        if prop.get(g):
            prop[g].sort(key=lambda x: bool((x.get("noticias") or {}).get("grave")))  # estable: respeta el orden que traía
    return prop
