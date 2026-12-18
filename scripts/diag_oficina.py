"""18/12 (Clau: "¿está ok que haya 16 callados?"): quién habló en la última ronda, por agente (solo lectura; nada de la cartera)."""
from collections import Counter
from mesa.nucleo.almacen import almacen_por_defecto
e = almacen_por_defecto().get("ui/estado") or {}
c = Counter(s.get("agente") for s in (e.get("senales") or []))
print(f"::notice::estado fecha={e.get('fecha')} hora={e.get('hora')} senales={sum(c.values())} mundo_titulares={(e.get('mundo') or {}).get('titulares')}")
print("::notice::hablaron " + " ".join(f"{k}={v}" for k, v in sorted(c.items())))
va = (e.get("vigia") or {}).get("agentes") or {}
print("::notice::vigia_no_cuenta " + " ".join(sorted(set(c) - set(va))))
a = almacen_por_defecto()
for clave, campo in (("ganadores/prueba", "estrategias"), ("profesionales/prueba", "herramientas")):
    p = a.get(clave) or {}
    print(f"::notice::{clave} fecha={p.get('fecha')} activas=" + ",".join(k for k, v in (p.get(campo) or {}).items() if v.get("activa")) + f" de {len(p.get(campo) or {})}")
from mesa.agentes import anticipadores as _antic
for ag, (clave, _n) in _antic.AGENTES.items():
    l = a.get(clave) or {}
    print(f"::notice::{ag} fecha={l.get('fecha')} activo={l.get('activo')} lista={len(l.get('lista') or [])} motivo={str(l.get('motivo') or '')[:160]}")
