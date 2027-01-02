# ¿Conviene elegir una regla por sus peores años? Acciones argentinas (2/1/2027, tweet de @fff_tt3 sobre TradeGrad, arXiv 2610.03128)

Reglas escritas antes de mirar: scripts/probar_peores_anios.py. Salida completa: peores_anios_salida.txt. Verificación con precios inventados: peores_anios_inventado.txt.
66 acciones de Yahoo en dólares, 56 reglas, 6 años para elegir y 2 para examinar, 10 tramos (2007-08 a 2025-26), 0,6% por punta.

**NO CUMPLE LA VARA.** Ganancia por año en dólares (peor caída):

| | Una regla para todo el grupo | Una regla por acción (516 casos) |
|---|---|---|
| Elegir por los 2 peores años | 1,9% (21%) | 1,7% (35%) |
| Elegir por el promedio | 9,1% (28%) | -1,1% (36%) |
| Mitad acciones, mitad dólares | 7,9% (25%) | 7,3% (33%) |
| Mantener | 16,3% (44%) | 12,4% (56%) |

- Peores contra promedio: grupo -7,1 (rango -18,8 a +4,1); por acción +2,8 (+0,7 a +5,2). Contra mitad y mitad: -6,0 (-13,1 a +1,7) y -5,6 (-11,2 a +0,7).
- Con 0,1% por punta o con la caída de referencia en 30% tampoco cumple en los dos niveles.
- S&P 500 desde 1928 (hecho en el chat, 68 reglas, 46 tramos, 1,2%), con el mínimo de operaciones del paper: peores 1,4% y promedio 0,9%, diferencia +0,5 (-1,3 a +2,5). Mantener, 11,8%.
Límites: solo papeles que hoy existen, sin dividendos ni interés sobre los dólares. «Mantener» del grupo se reacomoda todos los días sin comisión, lo que lo favorece. No se corrió la IA del paper, solo su forma de elegir.
