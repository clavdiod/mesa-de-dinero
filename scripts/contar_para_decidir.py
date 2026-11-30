"""Cuenta 'Para decidir' como lo hacía la app antes y como lo hace ahora (solo números, sin tickers)."""
from datetime import datetime
from zoneinfo import ZoneInfo
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
hoy = datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date().isoformat()
est = (a.get("ui/estado") or {}).get("estado", {}) or a.get("ui/estado") or {}
dec = a.get("usuario/decisiones") or {}
props = a.get("registro/propuestas") or []
for p in props:
    if p["id"] in dec:
        p["decision"] = dec[p["id"]]["decision"]
antes = sum(1 for p in props if p.get("decision") == "pendiente" and (p.get("fecha") == est.get("fecha") or (p.get("seguimiento") or {}).get("estado") in ("pendiente", "abierta")))
ahora = sum(1 for p in props if p.get("decision") == "pendiente" and p.get("fecha") == hoy)
vencidas = sum(1 for p in props if p.get("decision") == "vencida")
print(f"::notice::PARA_DECIDIR hoy={hoy} criterio_viejo={antes} ahora={ahora} vencidas_en_registro={vencidas}")
