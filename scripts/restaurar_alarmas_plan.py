"""02/12: el 01/12 (antes del PR #28) el cartel "Decidir" sugirió subir la alarma para asegurar ganancia y quedaron
alarmas "Stop (lo subiste el 01/12)" por encima de las del plan. Hoy la revisión de la mañana pidió VENDER PAMP, EDN e
IREN por esas alarmas. Esto saca las alarmas subidas y deja la del plan de cada posición. Correr solo con el ok de Clau.
02/12 tarde: METR (subida el 30/11 a 1.834, sonó "salir" a las 13:10) y NVDA (subida el 01/12 a 11.205). Las de CEPU, DGCU2,
TRAN y COME del 02/12 se subieron al llegar al objetivo para dejar correr (regla del plan): se marcan dejar_correr y quedan."""
from mesa.nucleo.almacen import almacen_por_defecto

PLAN = {  # alarma de venta del plan de cada posición (PAMP, EDN, IREN, GGAL y TGSU2 ya se corrieron el 02/12 a la mañana)
    "METR": (1252.5, "Alarma de venta del plan (-24.9% de tu compra): la idea no se dio."),
    "NVDA": (8092.5, "Alarma de venta (-24.9% de tu compra): la idea no se dio."),
}
DEJAR_CORRER = {"CEPU", "DGCU2", "TRAN", "COME"}
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
quitadas = []
for c in cart:
    tk = str(c.get("ticker", "")).upper()
    if tk in DEJAR_CORRER:
        for x in c.get("alertas") or []:
            if x.get("tipo") == "baja" and "lo subiste el 02/12" in str(x.get("nota", "")):
                x["dejar_correr"] = True
                print(f"::notice::{tk}: {x.get('nivel')} queda (dejar correr)")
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
