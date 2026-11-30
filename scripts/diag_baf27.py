"""Diagnóstico 30/11: cómo está cargado BAF27 en la cartera (sin imprimir cantidades: el log es público)."""
from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
xs = [x for x in cart if str(x.get("ticker", "")).upper() in ("BAF27", "TTD26", "T661O")]
for x in xs:
    c = float(x.get("cantidad") or 0)
    print(f"::notice::{x.get('ticker')} precio={x.get('precio')} fecha={x.get('fecha')} campos={sorted(x.keys())} "
          f"cantidad×precio/100 y cantidad×precio difieren en x100; orden de magnitud cantidad=1e{len(str(int(c))) - 1}")
print(f"::notice::posiciones BAF27 en la cartera: {sum(1 for x in cart if str(x.get('ticker','')).upper() == 'BAF27')}")
