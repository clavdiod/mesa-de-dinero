"""11/12: de dónde sale el plazo de cada posición con propuesta_id (solo ticker, fecha de vencimiento y estado: sin montos)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
props = a.get("registro/propuestas") or []
seg = (a.get("ui/estado") or {}).get("seguimiento_cartera") or {}
por_id = {p.get("id"): p for p in props}
for c in cart:
    pid = c.get("propuesta_id")
    if not pid:
        continue
    p = por_id.get(pid) or {}
    tk = c.get("ticker")
    print(f"::notice::{tk} plan_vence={(p.get('plan') or {}).get('vence')} plazo={(p.get('plan') or {}).get('plazo')} "
          f"estado={(p.get('seguimiento') or {}).get('estado')} en_registro={bool(p)} app_vence={(seg.get(tk) or {}).get('vence')} motivo={(seg.get(tk) or {}).get('plazo_motivo', '')[:40]}")
