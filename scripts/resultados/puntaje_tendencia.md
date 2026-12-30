# Tendencia con puntaje, al estilo de Robert Carver (30/12/2026)

Reglas y vara, escritas antes de mirar: `scripts/probar_puntaje_tendencia.py`. Salida: `probar_puntaje_tendencia_salida.txt`. En dólares, con dividendos (argentinas, sin). Costo 1,2% ida y vuelta.

## A. Cuánto tener de cada papel, según el puntaje. No pasa, ni para ganar ni para cuidar.

| Por año, con costo normal | Mantener | Puntaje | Sí o no (puntaje > 0) | Misma proporción promedio, fija | Peor caída (mantener / puntaje / fija) |
|---|---|---|---|---|---|
| CEDEARs, 2002-2026 | 15,2% | 2,0% | 3,8% | 7,8% | -54% / -15% / -25% |
| S&P fuera de CEDEARs, 2002-2026 | 16,2% | 1,4% | 4,1% | 8,6% | -53% / -16% / -26% |
| Mercado de EE.UU., 1927-2001 | 9,6% | 5,1% | 6,2% | 7,7% | -84% / -40% / -62% |
| Mercado de EE.UU., 2002-2026 | 10,3% | 1,2% | 4,1% | 7,3% | -55% / -24% / -36% |
| Argentinas, 2018-2026 | -4,9% | -1,3% | -5,5% | 2,7% | -86% / -31% / -27% |

- Sin comisión tampoco: puntaje 6,6% y 6,1% (CEDEARs y S&P) contra 15,8% y 16,7% de mantener.
- Contra la misma proporción fija, sin comisión, puntos por año (rango 99%): CEDEARs -1,39 (-3,11 a +0,38), S&P -2,61 (-4,18 a -1,07). El puntaje no elige mejor los momentos.
- Con los puntajes corridos a otras fechas, 95 y 100 de cada 100 rindieron igual o más.
- Ponerle nota a la tendencia rindió menos que el sí o no: -2,09 (-4,38 a +0,09) y -2,90 (-5,15 a -0,73).
- De los seis pares, pierde menos el más lento (64/256): 7,2% y 7,4%. Tampoco le gana a mantener.
- Argentinas: pierde menos que mantener, en un solo período malo (rango -35 a +28). Tener siempre la misma proporción fija anduvo mejor.

## B. Comprar cada mes los 20 de mayor puntaje. No pasa.

| Neto | 20 de mayor puntaje | Grupo entero | SPY | Contra el grupo, por mes (rango 99%) |
|---|---|---|---|---|
| CEDEARs | 3,9% | 15,8% | 9,9% | -0,93 (-1,41 a -0,42) |
| S&P fuera de CEDEARs | 0,3% | 16,6% | 9,9% | -1,31 (-1,73 a -0,89) |

Sin comisión: -0,07 (-0,55 a +0,42) y -0,43 (-0,86 a -0,01). Cambia 7 de cada 10 papeles por mes.

## Zona de no tocar (no ajustar por diferencias chicas)

Sumó 0,33 y 0,32 puntos por año a esta regla. Ahorra comisión, pero no la salva. La mesa no hace estos ajustes.

## Límites

- Lista de papeles de hoy: infla a mantener y al puntaje.
- No es el sistema completo de Carver: él opera muchos futuros, también a la baja, con apalancamiento y costos mucho más bajos. Eso no se probó.
