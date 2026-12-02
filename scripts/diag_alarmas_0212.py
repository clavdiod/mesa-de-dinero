"""Diagnóstico 02/12: plan original de cada posición (solo lectura)."""
import json

from mesa.nucleo.almacen import almacen_por_defecto

a = almacen_por_defecto()
props = a.get("registro/propuestas") or []
for pid in ("ee059e426b", "138abba6e4", "fa7fda7dc1", "bceb78f8c2"):
    p = next((x for x in props if x.get("id") == pid), None)
    if p:
        print(f"::notice title={pid}::" + json.dumps({k: p.get(k) for k in ("ticker", "fecha", "hora", "plan", "decision", "ruedas")}, ensure_ascii=False)[:1200])
    else:
        print(f"::notice title={pid}::no está")
print("::notice title=decisiones::" + json.dumps(a.get("usuario/decisiones") or {}, ensure_ascii=False)[:2500])
