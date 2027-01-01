# Fisher Transform de Ehlers para comprar caídas (1/1/2027)

Reglas y vara, escritas antes de mirar: `scripts/probar_fisher.py`. Salida: `probar_fisher_salida.txt`. En dólares, con dividendos. Costo 1,2% ida y vuelta.
"Grupo" = papeles que el día de la señal estaban arriba de su media de 200, en las mismas fechas, sin costo.

**No pasa.**

| | CEDEARs (37.729 compras, 2000-2026) | S&P fuera de CEDEARs (42.480) | Argentinas (2.234, 2017-2026, informa) |
|---|---|---|---|
| Ganancia promedio sin costo / neta | +0,33% / -0,87% | +0,31% / -0,89% | +0,08% / -1,12% |
| Termina ganando sin costo / neto | 66 / 41 de 100 | 68 / 41 de 100 | 58 / 48 de 100 |
| Contra el grupo, neto (rango 99%) | -1,15 (-1,22 a -1,09) | -1,17 (-1,22 a -1,11) | -1,15 (-1,42 a -0,86) |
| Contra el grupo, sin costo | +0,05 (-0,02 a +0,11) | +0,03 (-0,02 a +0,09) | +0,05 (-0,23 a +0,34) |
| Tramo final, costo doble | -2,43 | -2,40 | -2,49 |
| Estocástico común (14, 3) bajo 20, sin costo contra el grupo | +0,10 | +0,09 | +0,20 |

- SPY desde 2017: 50 compras, acierta 80 de 100, +0,66% sin costo y -0,54% neto (el tweet: 52 y 76,9). Contra cualquier día arriba de la media, +0,55 (-0,38 a +1,24).
- Las 12 combinaciones del tweet en SPY desde 2017 ganan sin costo (+0,07% a +0,66%) y pierden con 1,2% (-0,54% a -1,13%).
- GLD desde 2017 con la regla del oro (-2, sin media de 200): +0,52% sin costo, -0,68% neto. Contra cualquier día, +0,38 (0,00 a +0,89).
- La mejor variante, Fisher sin el último suavizado: CEDEARs +0,28 (+0,15 a +0,43) y S&P +0,16 (+0,04 a +0,28) sin costo contra el grupo; neto -0,92 y -1,04.
- Control: con precios inventados al azar la misma regla acierta 68 de 100, por la forma de salir, y da cero contra el grupo.

Límites: solo papeles que hoy existen (infla comprar caídas). SPY y GLD no son los futuros del tweet. No se probaron ventas en corto.
