"""Semáforo argentino (30/12/2026, sale de la Teoría Dabul de Clau). MODO INFORMA: no vota, no frena, no cambia cantidades, alarmas ni ventas.

Las acciones argentinas caen juntas, así que importa más el momento del país que el papel. Dos luces, con datos hasta la rueda anterior:
  1) el promedio de los ADR argentinos en Nueva York está debajo de su media de 200 ruedas;
  2) el riesgo país está arriba de su promedio de 250 ruedas.
Con la historia (2000-2026, rama claude/teoria-dabul, scripts/semaforo_arg_historia.py), baja fuerte del promedio en las 60 ruedas siguientes:
ninguna luz 8 de cada 100; una 17; las dos 34. Límites: en 1994-2000 la primera luz casi no avisó (19 contra 17) y ninguna anuncia subas ni
probó que comprar o vender con ella rinda más. Por eso va solo en las compras propuestas de acciones argentinas y no al debate ni a las ventas.

Sin IA ni IOL: Yahoo una vez por día (13 consultas gratis) y el riesgo país que la mesa ya guarda.
"""
from __future__ import annotations

import math
from datetime import date

ADR = ("YPF", "TEO", "TGS", "BBAR", "IRS", "CRESY", "GGAL", "BMA", "PAM", "EDN", "CEPU", "SUPV", "LOMA")
MEDIA, PROMEDIO, MAX_DIAS, CLAVE = 200, 250, 6, "macro/semaforo_arg"
BAJAS = {0: 8, 1: 17, 2: 34}
COLOR = {0: "verde", 1: "amarillo", 2: "rojo"}


def promedio_adr(series: dict[str, dict[str, float]], hoy: str) -> dict[str, float]:
    """Promedio en partes iguales, encadenando la variación diaria. Solo ruedas anteriores a hoy (la de hoy todavía no cerró)."""
    var: dict[str, list[float]] = {}
    for s in series.values():
        fs = sorted(f for f, c in s.items() if c and c > 0 and f < hoy)
        for a, b in zip(fs, fs[1:]):
            var.setdefault(b, []).append(max(-.6, min(.6, math.log(s[b] / s[a]))))
    out, x = {}, 0.0
    for f in sorted(var):
        if len(var[f]) >= 5:  # con menos papeles ese día el promedio no representa al país
            x += sum(var[f]) / len(var[f])
            out[f] = math.exp(x)
    return out


def luz(serie: dict[str, float], ruedas: int, hoy: str) -> dict | None:
    """Último valor contra su promedio. None si faltan datos o están viejos."""
    fs = sorted(f for f, v in (serie or {}).items() if v and f < hoy)
    if len(fs) < ruedas or (date.fromisoformat(hoy) - date.fromisoformat(fs[-1])).days > MAX_DIAS:
        return None
    m = sum(serie[f] for f in fs[-ruedas:]) / ruedas
    return {"fecha": fs[-1], "valor": serie[fs[-1]], "promedio": m, "dif_pct": (serie[fs[-1]] / m - 1) * 100}


def calcular(series: dict[str, dict[str, float]], riesgo: dict[str, float] | None, hoy: str) -> dict | None:
    i, r = luz(promedio_adr(series, hoy), MEDIA, hoy), luz(riesgo or {}, PROMEDIO, hoy)
    if not i and not r:
        return None
    partes, n = [], 0
    if i:
        abajo = i["dif_pct"] < 0
        n += abajo
        partes.append(f"los ADR argentinos están {abs(i['dif_pct']):.0f}% {'debajo' if abajo else 'arriba'} de su media de 200 ruedas")
    if r:
        arriba = r["dif_pct"] > 0
        n += arriba
        partes.append(f"el riesgo país ({r['valor']:.0f}) está {'arriba' if arriba else 'debajo'} de su promedio del último año ({r['promedio']:.0f})")
    x = {"fecha": hoy, "indice": i, "riesgo": r, "luces": n, "color": COLOR[n] if i and r else None}
    y = " y ".join(partes)
    if x["color"]:
        compara = {0: "es la zona más tranquila", 1: "sin ninguna señal, 8; con las dos, 34", 2: "sin ninguna señal, 8"}[n]
        x["texto"] = (f"Semáforo argentino en {x['color']}: {y}. Así, {BAJAS[n]} de cada 100 veces hubo una baja fuerte del conjunto en los 3 meses siguientes ({compara}). "
                      "No dice qué papel elegir ni es motivo para vender.")
    else:
        x["texto"] = f"Semáforo argentino incompleto: {y}. Falta {'el riesgo país' if i else 'el promedio de los ADR'}, así que no tiene color."
    return x


def del_dia(almacen, hoy: str, yahoo=None) -> dict | None:
    """Se calcula una vez por día. Si salió incompleto, se vuelve a intentar en la ronda siguiente que lo necesite."""
    g = almacen.get(CLAVE) or {}
    if g.get("fecha") == hoy and g.get("color"):
        return g
    if yahoo is None:
        from ..datos.gratis import yahoo
    series = {}
    for t in ADR:
        try:
            series[t] = {f: float(c) for f, c in yahoo(t, "2y") if c}
        except Exception as ex:
            print(f"[semáforo argentino] {t}: {type(ex).__name__}")
    rp = ((almacen.get("macro/series") or {}).get("series") or {}).get("riesgo_pais")
    x = calcular(series, rp, hoy)
    if x and x["color"]:
        almacen.put(CLAVE, x)
    return x


def anotar(p: dict, x: dict | None) -> dict:
    """Agrega p['semaforo_arg']. No toca nada más."""
    return {**p, "semaforo_arg": {"color": x["color"], "luces": x["luces"], "texto": x["texto"]}} if x else p


def anotar_todas(nuevas: list[dict], es_argentina, dame) -> list[dict]:
    """Solo si hay una compra argentina propuesta se piden los datos."""
    cual = [bool(es_argentina(str(p.get("ticker") or "").upper())) for p in nuevas]
    x = dame() if any(cual) else None
    return [anotar(p, x) if k else p for p, k in zip(nuevas, cual)]
