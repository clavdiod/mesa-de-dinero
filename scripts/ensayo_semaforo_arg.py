"""Ensayo con datos reales, sin escribir nada en la mesa."""
from mesa.agentes import semaforo_arg as S
from mesa.nucleo.almacen import almacen_por_defecto
from mesa.nucleo.reloj import ahora
a = almacen_por_defecto()
class Lee:
    def get(self, k): return None if k == S.CLAVE else a.get(k)
    def put(self, k, v): print("ENSAYO (no se guarda):", k)
x = S.del_dia(Lee(), ahora().date().isoformat()); print("ENSAYO", x)
