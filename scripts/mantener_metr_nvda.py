"""09/12 (Clau, tras el VENDER de la revisión de la mañana: "mantengo"): METR y NVDA quedan marcadas como decididas a
mantener. La mesa no vuelve a pedir salir por el conteo de analistas; una noticia grave de la empresa se avisa igual.
Solo toca e imprime METR y NVDA (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
for tk in ("METR", "NVDA"):
    x = next((c for c in cart if str(c.get("ticker", "")).upper() == tk), None)
    if not x:
        print(f"::notice::{tk} no está en la cartera: no se tocó")
        continue
    x["mantener_decidido"] = "2026-12-09"
    x["plazo_motivo"] = (x.get("plazo_motivo") or "") + "; 09/12: Clau decidió mantenerla tras el VENDER de la revisión"
    print(f"::notice::{tk} marcada: mantener decidido el 09/12")
a.put("usuario/cartera", cart)
