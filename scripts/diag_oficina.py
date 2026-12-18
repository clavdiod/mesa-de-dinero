"""18/12 (Clau: "¿está ok que haya 16 callados?"): quién habló en la última ronda, por agente (solo lectura; nada de la cartera)."""
from collections import Counter
from mesa.nucleo.almacen import almacen_por_defecto
e = almacen_por_defecto().get("ui/estado") or {}
c = Counter(s.get("agente") for s in (e.get("senales") or []))
print(f"::notice::estado fecha={e.get('fecha')} hora={e.get('hora')} senales={sum(c.values())} mundo_titulares={(e.get('mundo') or {}).get('titulares')}")
print("::notice::hablaron " + " ".join(f"{k}={v}" for k, v in sorted(c.items())))
va = (e.get("vigia") or {}).get("agentes") or {}
print("::notice::vigia_no_cuenta " + " ".join(sorted(set(c) - set(va))))
