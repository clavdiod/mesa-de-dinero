"""03/12: DGCU2 sonó "bajó de $1.358,30 ... Stop (lo subiste el 03/12): salir." Muestra solo lo de DGCU2: alarmas, plan,
decisión de hoy y cuándo sonó (no imprime el resto de la cartera)."""
import json
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
p = next((x for x in a.get("usuario/cartera") or [] if str(x.get("ticker", "")).upper() == "DGCU2"), None)
if p:
    print("::notice::plan " + json.dumps({k: p.get(k) for k in ("precio", "fecha", "objetivo_usuario", "alarma_escalon", "trailing_pct",
                                                               "plan_texto", "vence", "largo_plazo", "plan_largo")}, ensure_ascii=False))
    print("::notice::alertas " + json.dumps(p.get("alertas"), ensure_ascii=False))
print("::notice::decision " + json.dumps((a.get("usuario/decisiones_cartera") or {}).get("DGCU2"), ensure_ascii=False))
d = a.get("alertas/disparadas") or {}
ids = {x.get("id") for x in (p or {}).get("alertas") or []}
print("::notice::disparadas " + json.dumps({k: v for k, v in d.items() if k in ids or "DGCU2" in k}, ensure_ascii=False))
