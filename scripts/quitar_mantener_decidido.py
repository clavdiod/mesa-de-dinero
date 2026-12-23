"""22/12/2026 (Clau, con su ok): saca la marca mantener_decidido, para que el análisis diario pueda decir mantener o vender.
Las alarmas y vender_en no se tocan. Log público: solo cantidades."""
from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
n = sum(1 for c in cart if c.pop("mantener_decidido", None))
if n:
    a.put("usuario/cartera", cart)
print(f"::notice::{n} marcas quitadas, {len(cart)} papeles")
