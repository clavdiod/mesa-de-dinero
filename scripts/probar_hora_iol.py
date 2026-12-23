"""¿La hora que manda IOL en el panel es la última operación de CADA papel o la del panel entero? Gasta 1 consulta.

Usa el Panel General (tiene papeles poco operados). Solo imprime datos públicos de mercado. No escribe en el almacén.
"""
from collections import Counter
from datetime import datetime

from mesa.datos.consumo import Consumo
from mesa.datos.iol import IOL
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import ahora

a = almacen_por_defecto()
iol = IOL(Consumo(a), almacen=a)
inst, pan = (a.get("iol/paneles") or {}).get("Acciones|Panel General", ("Acciones", "Panel General"))
crudo = iol._get(f"/api/v2/Cotizaciones/{inst}/{pan}/argentina", "panel")
ts = crudo.get("titulos", crudo) if isinstance(crudo, dict) else crudo
t0 = ahora().replace(tzinfo=None)
print(f"::notice::ahora {t0:%d/%m %H:%M:%S}, papeles {len(ts)}, campos: {sorted(ts[0])}")
clave = next((k for k in ("fechaHora", "fecha") if ts[0].get(k)), None)
print(f"::notice::campo de hora: {clave}; ejemplo {ts[0].get(clave) if clave else None}")
if clave:
    h = [(str(t.get(clave) or ""), t.get("simbolo"), t.get("volumen"), t.get("cantidadOperaciones"), t.get("ultimoPrecio")) for t in ts]
    print(f"::notice::horas distintas (al segundo): {len({x[0][:19] for x in h})}; más comunes {Counter(x[0][:19] for x in h).most_common(4)}")
    edad = []
    for f, s, v, n, u in h:
        try:
            edad.append(((t0 - datetime.fromisoformat(f[:19])).total_seconds() / 60, s, v, n, u, f[:19]))
        except ValueError:
            print(f"::notice::hora ilegible {s}: {f!r}")
    edad.sort(key=lambda x: -x[0])
    print("::notice::minutos de atraso: " + str({k: sum(1 for e in edad if a_ <= e[0] < b_) for k, a_, b_ in (("<5", -9e9, 5), ("5-30", 5, 30), ("30-120", 30, 120), ("120+ hoy", 120, 600), ("otro día", 600, 9e9))}))
    print("::notice::más viejos (min, papel, volumen, operaciones, último, hora): " + str([(round(e[0]), *e[1:]) for e in edad[:14]]))
    print("::notice::más nuevos: " + str([(round(e[0], 1), *e[1:]) for e in edad[-8:]]))
