"""09/12: la lista del Anticipador ARG la armó el cierre de las 2 AM con velas del 09/12 copiadas de la última rueda
(ya borradas): quedó vacía y el agente no habló. Se rehace con los datos buenos. Solo cantidades (el log es público)."""
from mesa.cierre import anticipo_arg
from mesa.datos.cache import CacheHistorico
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import ahora

a = almacen_por_defecto()
n = anticipo_arg(a, CacheHistorico(a, None), ahora().date())
print(f"::notice::Anticipador ARG: {n} papeles en la lista")
