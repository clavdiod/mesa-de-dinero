"""Diagnóstico 02/12: todas las alarmas de baja de la cartera, con el plan de cada posición (solo lectura)."""
import json

from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
cart = a.get("usuario/cartera") or []
props = {p.get("id"): p for p in a.get("registro/propuestas") or []}
seg = (a.get("ui/estado") or {}).get("seguimiento_cartera") or {}
for c in cart:
    tk = str(c.get("ticker", "")).upper()
    bajas = [{k: x.get(k) for k in ("id", "nivel", "creada", "nota")} for x in c.get("alertas") or [] if x.get("tipo") == "baja"]
    plan = (props.get(c.get("propuesta_id")) or {}).get("plan") or {}
    s = seg.get(tk) or {}
    info = {"precio": c.get("precio"), "fecha": c.get("fecha"), "largo": c.get("largo_plazo"), "plan_stop": plan.get("stop"),
            "plan_txt": c.get("plan_texto"), "obj": c.get("objetivo_idea") or c.get("objetivo_usuario"), "piso_seg": s.get("piso"),
            "ahora": s.get("precio"), "vence": s.get("vence"), "bajas": bajas}
    info["tk"] = tk
    print("::notice::" + json.dumps(info, ensure_ascii=False)[:1800])
d = a.get("alertas/disparadas") or {}
print("::notice::disparadas " + json.dumps({k: v for k, v in d.items() if str(k).startswith("stop-mx")}, ensure_ascii=False)[:1500])
dec = a.get("usuario/decisiones_cartera") or {}
print("::notice::decisiones " + json.dumps(dec, ensure_ascii=False)[:2500])
