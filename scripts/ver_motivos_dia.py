"""09/12: motivos del veredicto del día (sin precios ni cantidades; los logs son públicos)."""
import re
from mesa.nucleo.almacen import almacen_por_defecto
a = almacen_por_defecto()
al = a.get("ui/alertas") or []
it = next((x for x in al if "Veredicto del día" in str(x.get("ticker"))), None)
if not it:
    print("::notice::sin veredicto del día")
else:
    t = str(it.get("texto"))
    for tk in ("BYMA", "METR", "NVDA"):
        i = t.find(f"{tk} ")
        seg = t[i:i + 2500] if i >= 0 else ""
        m = re.search(r"Para salir:(.*?)Para seguir:(.*?)\.", seg)
        emp = re.findall(r"Empresa: ([^·]{0,150})", seg)
        rec = re.findall(r"Recorrido que le ven: ([^·]{0,8})", seg)
        ag = re.findall(r"Agentes: ([^·]{0,160})", seg)
        sal = re.findall(r"Análisis de salida: ([^·]{0,200})", seg)
        deb = re.findall(r"⚖️ Hoy ([^·]{0,120})", seg)
        print(f"::notice::{tk} {it.get('fecha')} {it.get('hora')} | salir:{m.group(1) if m else '?'} | seguir:{m.group(2) if m else '?'} | agentes:{ag} | salida:{sal} | empresa:{emp} | recorrido:{rec} | debate:{deb}")
