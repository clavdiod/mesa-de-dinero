"""09/12: ¿qué devuelve Yahoo para el Merval? Solo cantidades."""
from mesa.datos import gratis as g
from mesa.nucleo.almacen import almacen_por_defecto
for r in ("1mo", "6mo", "1y", "10y"):
    x = g.yahoo("^MERV", r)
    print(f"::notice::^MERV {r}: {len(x)} puntos, últimos {x[-3:]}")
v = g.yahoo_vivo("^MERV")
print(f"::notice::^MERV vivo: {v}")
a = almacen_por_defecto()
print(f"::notice::bymaeduca/merval: {a.get('bymaeduca/merval')}")
ind = a.get("cache/indice") or {}
print(f"::notice::en cache: {[k for k in ind if 'MERV' in str(k).upper() or k in ('M', 'IMV')]}")
