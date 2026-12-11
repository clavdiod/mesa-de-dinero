"""01/12: Clau no vende YPFD (pagó caro pero la ve para mantener): queda de largo plazo y la revisión de la mañana no
pide venderla por la alarma de revisión (solo un hecho relevante la marca). VIST (Vista Energy) entra a Mi lista para
seguirla y ver si conviene entrar. Solo imprime YPFD y VIST (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
y = next((c for c in cart if str(c.get("ticker", "")).upper() == "YPFD"), None)
if y:
    y["largo_plazo"] = True
    y["plazo_motivo"] = "largo plazo: Clau decidió mantenerla (01/12, aunque esté debajo de la alarma de revisión)"
    a.put("usuario/cartera", cart)
    dec = a.get("usuario/decisiones_cartera") or {}
    dec = dec if isinstance(dec, dict) else {}
    dec["YPFD"] = {"fecha": "2026-12-01", "accion": "mantener", "sugerida": None, "detalle": "Clau decide mantener (largo plazo)"}
    a.put("usuario/decisiones_cartera", dec)
    print(f"::notice::YPFD largo_plazo=True, vence {y.get('vence')}")
else:
    print("::notice::YPFD no está en la cartera")
lista = a.get("usuario/lista") or []
if not any(str((x.get("ticker") if isinstance(x, dict) else x) or "").upper() == "VIST" for x in lista):
    lista.append({"ticker": "VIST", "agregado": "2026-12-01", "nota": "Vista Energy: Clau la sigue para ver si entra (pedido del 01/12)."})
    a.put("usuario/lista", lista)
    print("::notice::VIST agregada a Mi lista")
else:
    print("::notice::VIST ya estaba en Mi lista")
