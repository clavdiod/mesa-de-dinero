"""02/12: el 01/12 (antes del PR #28) el cartel "Decidir" sugirió subir la alarma para asegurar ganancia y quedaron
alarmas "Stop (lo subiste el 01/12)" por encima de las del plan. Hoy la revisión de la mañana pidió VENDER PAMP, EDN e
IREN por esas alarmas. Esto saca las alarmas subidas y deja la del plan de cada posición. Correr solo con el ok de Clau."""
from mesa.nucleo.almacen import almacen_por_defecto

PLAN = {  # alarma de venta del plan de cada posición
    "PAMP": (4050, "Alarma de venta (-5.6% de tu compra): perdió el piso de noviembre, la idea no se dio."),
    "EDN": (817.5, "Alarma de venta del plan (-25%): la idea no se dio."),
    "IREN": (1699.5, "Alarma de venta (-25.0% de tu compra): la idea no se dio."),
    "GGAL": (3350, "Alarma de venta (-24,9% de tu compra): el rebote no se dio."),
    "TGSU2": (5283.75, "Alarma de venta (-24.5% de tu compra): la idea no se dio."),
}
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
quitadas = []
for c in cart:
    tk = str(c.get("ticker", "")).upper()
    if tk not in PLAN:
        continue
    nivel, nota = PLAN[tk]
    al = c.get("alertas") or []
    quitadas += [x.get("id") for x in al if x.get("tipo") == "baja" and "lo subiste" in str(x.get("nota", ""))]
    al = [x for x in al if not (x.get("tipo") == "baja" and "lo subiste" in str(x.get("nota", "")))]
    if not any(x.get("tipo") == "baja" and float(x.get("nivel") or 0) == nivel for x in al):
        al.append({"id": f"stop-{tk}-plan", "tipo": "baja", "nivel": nivel, "moneda": "ARS", "creada": "2026-12-02", "nota": nota})
    c["alertas"] = al
    print(f"::notice::{tk}: alarmas ahora {[x.get('nivel') for x in al if x.get('tipo') == 'baja']}")
a.put("usuario/cartera", cart)
d = a.get("alertas/disparadas") or {}
if isinstance(d, dict):
    for i in quitadas:
        d.pop(i, None)
    a.put("alertas/disparadas", d)
