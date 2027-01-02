"""02/01/2027: arma el informe semanal que no salió el 30/12, con la lección de hoy (scripts/leccion_hoy.py) en lugar de la
automática. Manda un solo aviso. Muestra los feriados de 2027 guardados (dato público); no imprime datos personales."""
from mesa import cierre
from mesa.agentes import informe_semanal as inf
from mesa.nucleo.almacen import almacen_por_defecto
from scripts.leccion_hoy import NUEVOS, secciones

a = almacen_por_defecto()
print(f"::notice::feriados 2027 guardados: {a.get('ref/feriados_2027')}")
_armar = inf.armar


def armar(*x, **k):
    r = _armar(*x, **k)
    resto = [s for s in r["secciones"] if "lección de la semana" not in s["titulo"].lower() and s["titulo"] != NUEVOS]
    return {**r, "secciones": secciones() + resto}


inf.armar = armar
r = cierre.informe_semana(a)
g = a.get("informe/semanal") or {}
print(f"::notice::guardado: {g.get('fecha') == r['fecha']}; {g.get('titulo')}; {len(g.get('secciones') or [])} partes: " + " | ".join(s["titulo"] for s in g.get("secciones") or []))
