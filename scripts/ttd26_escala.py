"""11/12 (revisión completa de la cartera): TTD26 tenía el precio de compra por cada 1 VN y el mercado cotiza cada
100 VN (como BAO27 el mismo día): la app le daba +11.000%. Se pasa a la escala de BYMA. Solo toca TTD26 y no imprime
montos (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
x = next((c for c in cart if str(c.get("ticker", "")).upper() == "TTD26"), None)
if not x or not x.get("precio"):
    print("::notice::TTD26 no está o no tiene precio: no se tocó nada")
elif float(x["precio"]) >= 5:
    print("::notice::TTD26 ya estaba en la escala de 100 VN: no se tocó nada")
else:
    x["precio"] = round(float(x["precio"]) * 100, 4)
    x["nota"] = "Precio cada 100 VN (corregido el 11/12/2026: estaba cargado por 1 VN)."
    a.put("usuario/cartera", cart)
    print("::notice::TTD26: precio de compra pasado a la escala de 100 VN")
