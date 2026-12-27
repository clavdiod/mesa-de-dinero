"""Solo lectura: rendimiento y titular de la mesa para los papeles del portfolio del broker (09/12).
Imprime solo % y la sugerencia (sin cantidades ni montos; los logs son públicos)."""
from mesa.nucleo.almacen import almacen_por_defecto
TKS = ["IBIT", "TRAN", "CEPU", "IREN", "VIST", "TSM", "NVDA", "BBAR", "YPFD"]
a = almacen_por_defecto()
sc = (a.get("ui/estado") or {}).get("seguimiento_cartera") or {}
for t in TKS:
    g = sc.get(t) or {}
    r = g.get("resultado_pct")
    print(f"::notice::{t} | rto {r if r is None else round(r, 2)}% | {g.get('titular')} | sug {g.get('sugerida')} | {str(g.get('por_que') or '')[:300]}")
