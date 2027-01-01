"""T. Dabul (30/12/2026): desempate entre CEDEARs que la mesa YA propone. MODO INFORMA: no vota, no frena, no cambia cantidades, alarmas ni ventas.

La Teoría Dabul de Clau ordena todos los CEDEARs por chance de suba fuerte (modelo congelado, ver scripts/dabul_sombra.py). Comprar solo por ese aviso no paga
la comisión. Pero si la compra ya está decidida, elegir con ese orden no cuesta nada extra.
01/01/2027: al orden de la v1 se le suma Dabul 2 (scripts/dabul_2.py). Con 1.137 empresas que la teoría no conocía (S&P 400, S&P 600 y Europa, 2003-2026, rama claude/teoria-dabul-2), a 60 ruedas
y contra el promedio de los candidatos: el primero de 3 rindió 0,5 puntos más (rango 0,2 a 1,0) y el primero de 5, 0,8 (0,3 a 1,5). La v1 sola, 0,4 (0,1 a 0,9) y 0,6 (0,1 a 1,4): la tarjeta decía 0,6 y 0,9,
de los grupos con los que ya se había probado. Desde 2019 rinde menos. Si falta Dabul 2, se usa la v1 con sus números.
Límites: los candidatos de la prueba fueron sorteados, no los de la mesa, y solo papeles que hoy existen. En acciones argentinas no alcanzó: por eso solo CEDEARs.

El orden se calcula cada madrugada en GitHub (rama sombra-dabul, público y sin datos de la cartera). Sin IA ni IOL.
"""
from __future__ import annotations

from datetime import date

URL = "https://raw.githubusercontent.com/clavdiod/mesa-de-dinero/sombra-dabul/puestos.json"
MAX_DIAS = 5
EXTRA = {True: {3: "0,5", 4: "0,5", 5: "0,8"}, False: {3: "0,4", 4: "0,4", 5: "0,6"}}  # con Dabul 2 | v1 sola


def leer(hoy: str, sesion=None) -> dict | None:
    """{'fecha', 'orden': [tickers, del que más chance tiene al que menos], 'orden_2': con Dabul 2, si está}. None si no está, está vieja o vino mal."""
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
    puesto, p2 = ({t: i + 1 for i, t in enumerate(o or [])} for o in (x["orden"], x.get("orden_2")))
    cand = {_base(p.get("ticker"), puesto) for p, k in zip(nuevas, cual) if k} | {_base(t, puesto) for t in pendientes or [] if es_cedear(t)}
    # Dabul 2 pide unos dos años de historia: si falta alguno de los candidatos, se comparan todos con la v1 sola (misma vara para todos)
    dos = len(p2) >= 100 and all(t in p2 for t in cand if t)
    puesto = p2 if dos else puesto
    fila = sorted((t for t in cand if t), key=puesto.get)
    out = []
    for p, k in zip(nuevas, cual):
        t = _base(p.get("ticker"), puesto) if k else None
        if not t:
            out.append(p)
            continue
        n, i = len(fila), fila.index(t) + 1
        gral = f"puesto {puesto[t]} de {len(puesto)} CEDEARs" + (", con tu teoría y Dabul 2 juntas" if dos else ", solo con tu teoría")
        if n > 1:
            e = EXTRA[dos].get(min(n, 5))
            txt = f"T. Dabul: {i}º de {n} CEDEARs propuestos hoy ({', '.join(fila)}); {gral}." + (f" Con la historia, elegir el 1º de {'5' if n >= 5 else '3'} rindió {e} puntos más que el promedio en 3 meses (desde 2019, menos)." if e else "")
        else:
            txt = f"T. Dabul: {gral}. Hoy es el único propuesto, así que no hay con qué desempatar."
        out.append({**p, "t_dabul": {"puesto": puesto[t], "de": len(puesto), "lugar": i, "entre": n, "fecha": x["fecha"], "con_dabul_2": dos, "texto": txt + " Sirve para elegir entre compras, no para decidir si comprar."}})
    return out
