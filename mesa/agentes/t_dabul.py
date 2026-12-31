"""T. Dabul (30/12/2026): desempate entre CEDEARs que la mesa YA propone. MODO INFORMA: no vota, no frena, no cambia cantidades, alarmas ni ventas.

La Teoría Dabul de Clau ordena todos los CEDEARs por chance de suba fuerte (modelo congelado, ver scripts/dabul_sombra.py). Comprar solo por ese aviso no paga
la comisión. Pero si la compra ya está decidida, elegir con ese orden no cuesta nada extra: con la historia (1969-2026, 4 grupos, rama claude/teoria-dabul,
scripts/desempate_dabul.py) el primero de 3 rindió 0,6 puntos más que el promedio de los candidatos a 60 ruedas (0,3 a 0,9) y el primero de 5, 0,9 (0,5 a 1,4).
Límites: los candidatos de la prueba fueron sorteados, no los de la mesa, y solo papeles que hoy existen. En acciones argentinas no alcanzó: por eso solo CEDEARs.

El orden se calcula cada madrugada en GitHub (rama sombra-dabul, público y sin datos de la cartera). Sin IA ni IOL.
"""
from __future__ import annotations

from datetime import date

URL = "https://raw.githubusercontent.com/clavdiod/mesa-de-dinero/sombra-dabul/puestos.json"
MAX_DIAS = 5
EXTRA = {3: "0,6", 4: "0,6", 5: "0,9"}


def leer(hoy: str, sesion=None) -> dict | None:
    """{'fecha', 'orden': [tickers, del que más chance tiene al que menos]}. None si no está, está vieja o vino mal."""
    if sesion is None:
        from ..datos.gratis import _S as sesion
    try:
        r = sesion.get(URL, timeout=20)
        r.raise_for_status()
        x = r.json()
        dias = (date.fromisoformat(hoy) - date.fromisoformat(x["fecha"])).days
        return x if 0 <= dias <= MAX_DIAS and len(x["orden"]) >= 100 else None
    except Exception as ex:
        print(f"[T. Dabul] {type(ex).__name__}")
        return None


def _base(tk: str, puesto: dict[str, int]) -> str | None:
    """El CEDEAR, también si se propone su línea en dólares (KOD, KOC)."""
    t = str(tk or "").upper()
    return t if t in puesto else t[:-1] if t[-1:] in ("D", "C") and t[:-1] in puesto else None


def anotar_todas(nuevas: list[dict], es_cedear, dame, pendientes: list[str] | None = None) -> list[dict]:
    """Agrega p['t_dabul'] a las compras de CEDEARs. Se comparan entre sí las nuevas y las que siguen pendientes de hoy."""
    cual = [bool(es_cedear(p.get("ticker"))) for p in nuevas]
    x = dame() if any(cual) else None
    if not x:
        return nuevas
    puesto = {t: i + 1 for i, t in enumerate(x["orden"])}
    cand = {_base(p.get("ticker"), puesto) for p, k in zip(nuevas, cual) if k} | {_base(t, puesto) for t in pendientes or [] if es_cedear(t)}
    fila = sorted((t for t in cand if t), key=puesto.get)
    out = []
    for p, k in zip(nuevas, cual):
        t = _base(p.get("ticker"), puesto) if k else None
        if not t:
            out.append(p)
            continue
        n, i = len(fila), fila.index(t) + 1
        gral = f"puesto {puesto[t]} de {len(puesto)} CEDEARs por chance de suba fuerte"
        if n > 1:
            e = EXTRA.get(min(n, 5))
            txt = f"T. Dabul: {i}º de {n} CEDEARs propuestos hoy ({', '.join(fila)}); {gral}." + (f" Con la historia, elegir el 1º de {'5' if n >= 5 else '3'} rindió {e} puntos más en 3 meses." if e else "")
        else:
            txt = f"T. Dabul: {gral}. Hoy es el único propuesto, así que no hay con qué desempatar."
        out.append({**p, "t_dabul": {"puesto": puesto[t], "de": len(puesto), "lugar": i, "entre": n, "fecha": x["fecha"], "texto": txt + " Sirve para elegir entre compras, no para decidir si comprar."}})
    return out
