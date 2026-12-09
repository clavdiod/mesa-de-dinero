"""09/12: ¿por qué el Anticipador ARG no habla desde el 04/12? Solo cantidades (el log es público)."""
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
for k in ("anticipo_arg/lista", "anticipo/lista", "anticipo_mundo/lista"):
    l = a.get(k) or {}
    print(f"::notice::{k}: fecha={l.get('fecha')} activo={l.get('activo')} umbral={l.get('umbral')} lista={len(l.get('lista') or [])} volatil={l.get('volatil')}")
m = a.get("anticipo_arg/modelo") or {}
print(f"::notice::modelo arg: activo={m.get('activo')} umbral={m.get('umbral')} version={m.get('version')} fecha={m.get('fecha')} motivo={str(m.get('motivo'))[:200]}")
