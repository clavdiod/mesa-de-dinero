"""28/12: agrega los 104 huecos con dividendo cerca, con respaldo. ESCRIBE. Correr con la mesa cerrada."""
import json
from mesa.datos import reparar
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.config import RAIZ
N = "2026-12-28"
plan = json.loads((RAIZ / "config" / f"reparacion_ruedas_{N}.json").read_text(encoding="utf-8"))
c = CacheHistorico(almacen_por_defecto())
print("::notice::", reparar.aplicar(c, plan, N))
