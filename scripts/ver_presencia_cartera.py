"""Solo lectura: dice si cada papel del portfolio del broker está en la cartera de la mesa (sí/no).
No imprime cantidades ni precios (los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
TKS = ["IBIT", "TRAN", "CEPU", "IREN", "VIST", "TSM", "NVDA", "BBAR", "YPFD"]
a = almacen_por_defecto()
en = {str(x.get("ticker", "")).upper() for x in (a.get("usuario/cartera") or [])}
print("::notice::" + " · ".join(f"{t}: {'sí' if t in en else 'NO'}" for t in TKS))
