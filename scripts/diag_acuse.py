"""Muestra cuándo acusó recibo el celular del último push (solo la hora)."""
from datetime import datetime, timezone, timedelta
from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
t = (a.get("push/acuse") or {}).get("t")
art = timezone(timedelta(hours=-3))
print(f"::notice::push/acuse = {datetime.fromtimestamp(t / 1000, art).strftime('%H:%M:%S') if t else 'nunca'}")
