"""El Aprendiz (28/12, EN SOMBRA): un modelo que aprende de la historia y cada semana elige papeles. No propone, no vota, no avisa y ningún agente lo lee.

Pedido de Clau a partir de una guía para entrenar bots: "que lo entrenes para acciones y bonos, y que semanalmente tengamos un reporte".
Con la historia NO pasó el examen (ver MEMORIA_NO_FUNCIONARON.md): por eso solo anota y se mide hacia adelante.

Cómo se mide, fijado antes de la primera anotación:
- Cada semana anota sus elegidos y el grupo completo. Lo anotado no se cambia nunca.
- Compra al día siguiente (CEDEARs a la apertura de EE.UU.; acciones y bonos al cierre), tiene 60 ruedas, compara contra el promedio del grupo. Costo 1,2%.
- Semáforo: ventaja de cada semana, ya descontado el costo. Con menos de 8 semanas no se dice nada. "Buena" recién si la ventaja es 3 veces su error;
  "mala" si es -2 veces. Se mira muchas veces, por eso la vara para festejar es más alta que para desconfiar.
Este módulo no usa librerías nuevas: el entrenamiento vive en scripts/aprendiz_sombra.py.
"""
from __future__ import annotations

import math

PLAZO, COSTO, MIN_SEMANAS = 60, 1.2, 8
NOMBRE = {"cedears": "CEDEARs", "acciones": "Acciones argentinas", "bonos": "Bonos en dólares"}


def _prom(xs):
    xs = [x for x in xs if x is not None and math.isfinite(x)]
    return sum(xs) / len(xs) if xs else None


def medir(cohorte: dict, fechas: list[str], entrada: dict[str, list], cierre: dict[str, list]) -> dict | None:
    """Resultado de una anotación con los precios de hoy. Usa la FECHA anotada, no el precio (así un split no lo rompe)."""
    i = next((k for k, f in enumerate(fechas) if f > cohorte["fecha"]), None)
    if i is None:
        return None
    # el plazo cuenta desde la señal (como en la prueba): señal en i-1, sale al cierre de i-1+PLAZO
    fin = min(i - 1 + PLAZO, len(fechas) - 1)
    r = {}
    for tk in cohorte["grupo"]:
        e, c = (entrada.get(tk) or []), (cierre.get(tk) or [])
        if len(e) == len(c) == len(fechas) and e[i] and c[fin] and math.isfinite(e[i]) and math.isfinite(c[fin]):
            r[tk] = (c[fin] / e[i] - 1) * 100
    g, el = _prom(r.values()), _prom([r.get(t) for t in cohorte["elegidos"]])
    if g is None or el is None:
        return None
    return {"fecha": cohorte["fecha"], "ruedas": fin - (i - 1), "cerrada": fin == i - 1 + PLAZO, "elegidos": round(el, 2), "grupo": round(g, 2),
            "neto": round(el - g - COSTO, 2), "sin_precio": sorted(t for t in cohorte["elegidos"] if t not in r)}


def semanas(cohortes: list[dict], fechas: list[str], cierre: dict[str, list], paso: int = 5) -> list[float]:
    """Ventaja de cada tramo de 5 ruedas: promedio de las anotaciones vivas contra su grupo, menos la parte del costo que le toca."""
    if not cohortes:
        return []
    pos = [next((k for k, f in enumerate(fechas) if f > c["fecha"]), None) for c in cohortes]
    vivos = [p for p in pos if p is not None]
    out = []
    t = min(vivos) if vivos else len(fechas)
    while t + paso < len(fechas):
        xs = []
        for c, p in zip(cohortes, pos):
            if p is None or p > t or t + paso > p - 1 + PLAZO:
                continue
            r = {tk: (v[t + paso] / v[t] - 1) * 100 for tk in c["grupo"] if len(v := cierre.get(tk) or []) == len(fechas) and v[t] and v[t + paso]
                 and math.isfinite(v[t]) and math.isfinite(v[t + paso])}
            g, e = _prom(r.values()), _prom([r.get(tk) for tk in c["elegidos"]])
            if g is not None and e is not None:
                xs.append(e - g - COSTO * paso / PLAZO)
        if xs:
            out.append(round(sum(xs) / len(xs), 3))
        t += paso
    return out


def semaforo(sem: list[float]) -> dict:
    n = len(sem)
    if n < MIN_SEMANAS:
        return {"estado": "pronto", "semanas": n, "texto": f"muy pronto para opinar ({n} de {MIN_SEMANAS} semanas mínimas)"}
    m = sum(sem) / n
    s = math.sqrt(sum((x - m) ** 2 for x in sem) / (n - 1))
    z = m / (s / math.sqrt(n)) if s > 0 else 0.0
    est = "buena" if z >= 3 else "mala" if z <= -2 else "suerte"
    tx = {"buena": "ventaja fuerte: vale la pena examinarlo en serio", "mala": "viene perdiendo contra el grupo", "suerte": "todavía no se distingue de la suerte"}[est]
    return {"estado": est, "semanas": n, "por_semana": round(m, 2), "veces_el_error": round(z, 1), "texto": tx}


def _pct(x: float) -> str:
    return f"{x:+.1f}".replace(".", ",") + "%"


def lineas(inf: dict | None) -> list[str]:
    """Para el informe de los viernes. Si no hay datos, nada."""
    out = []
    for g, x in ((inf or {}).get("grupos") or {}).items():
        ms, ult = x.get("medidas") or [], x.get("ultima") or {}
        el = ", ".join((ult.get("elegidos") or [])[:5])
        t = f"{NOMBRE.get(g, g)}: esta vez eligió {el}." if el else f"{NOMBRE.get(g, g)}: sin elegidos nuevos."
        if ms:
            t += f" Sus {len(ms)} anotaciones van {_pct(_prom([m['neto'] for m in ms]))} contra el grupo, ya con costos."
        out.append(t + f" Lectura: {x['semaforo']['texto']}.")
    if out:
        out.append("Es una prueba: con la historia no pasó el examen, así que no son recomendaciones de compra y la mesa no los usa.")
    return out
