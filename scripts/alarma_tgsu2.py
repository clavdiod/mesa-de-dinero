"""23/12 (ok de Clau): sube la alarma de venta de TGSU2 de $7.650 a $8.100. La del plan no se toca. Solo toca e imprime TGSU2."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
TK, VIEJA, NUEVA = "TGSU2", 7650.0, 8100.0
a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
pos = next(x for x in cart if str(x.get("ticker", "")).upper() == TK)
est = a.get("ui/estado") or {}
px = float(((est.get("precios") or {}).get(TK) or {}).get("ultimo") or 0)
al = next((x for x in pos.get("alertas") or [] if x.get("tipo") == "baja" and float(x.get("nivel") or 0) == VIEJA), None)
if not al or px <= NUEVA:
    raise SystemExit(f"::error::no se tocó nada: alarma de {VIEJA} encontrada={bool(al)}, precio {px}")
al.update({"id": "stop-TGSU2-2312", "nivel": NUEVA, "creada": "2026-12-23", "dejar_correr": True,
           "nota": "Stop (lo subiste el 23/12): la mesa analiza si conviene vender o mantener."})
a.put("usuario/cartera", cart)
q = next(x for x in (a.get("usuario/cartera") or []) if str(x.get("ticker", "")).upper() == TK)
print(f"::notice::TGSU2 a {px} ({est.get('hora')}), alarmas ahora: {json.dumps(q.get('alertas'), ensure_ascii=False)}")
