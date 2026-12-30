# COT de comerciales y calendario: las cuatro reglas de @buildalpha (30/12/2026)

Reglas y vara, escritas antes de mirar: `scripts/probar_cot_calendario.py`. Salida: `probar_cot_calendario_salida.txt`. En dólares, con dividendos, 2005 a 2026.
Tras la primera corrida se corrigió un error del filtro (contaba informes anteriores a que existiera el ETF). Reglas y vara no cambiaron; el veredicto tampoco.

**No pasa ninguna de las dos varas.** El tweet no miente: sin comisión se replica (16,67% anual y Sharpe 1,22 al cierre del viernes; él dice 16,6% y 1,21).

## A. Cartera (principal: se opera al cierre del lunes)

| | Sin costo | Con 0,1% | Con 1,2% ida y vuelta | Idas y vueltas por año |
|---|---|---|---|---|
| Bonos a fin de mes (TLT) | 6,6% | 5,3% | -7,7% | 12 |
| Rotación por COT | 13,4% | 11,1% | -11,1% | 20 |
| Antes de feriados (IWM) | 8,4% | 7,4% | -2,9% | 9 |
| Nasdaq por COT (QQQ) | 10,2% | 9,8% | 5,6% | 3,6 |
| **Combinada** | **15,9%** | **13,3%** | **-12,0%** | 23 |
| Mantener SPY | 10,6% | | | |

- Costo con el que empata con SPY: 0,22% ida y vuelta.
- Peor caída sin costo: -18% contra -55% de SPY.
- Desde mayo de 2020, sin costo: 13,7% contra 16,4% de SPY.
- COT corrido al azar en el tiempo: iguala a la rotación 6,8 de cada 100 veces y a la del Nasdaq 0,3.

## B. COT para decidir cuándo sumar (20 ruedas, contra cualquier semana)

| | Ventaja (rango 99%) | 30% final |
|---|---|---|
| SPY, 1993-2026 | +0,46 (-0,20 a +1,06) | +0,38 |
| QQQ, 1999-2026 | +1,12 (+0,11 a +2,16) | +0,01 |
| IEF (informa) | -0,17 (-0,53 a +0,23) | -0,15 |
| GLD (informa) | -0,21 (-1,46 a +1,04) | -1,85 |

SPY no llega. En QQQ, donde el tweet eligió la regla, la ventaja casi desaparece desde agosto de 2018.

## Los efectos de calendario existen, pero son chicos (por rueda, contra el resto)
- Antes de feriados: IWM +0,23 (+0,09 a +0,37); Russell 2000 1987-2004 +0,18 (+0,06 a +0,29). Las 3 ruedas juntas dejan cerca de 0,7%.
- Fin de mes: TLT +0,09 (+0,04 a +0,14); fondo VUSTX 1986-2004 +0,17 (+0,12 a +0,21). Las 5 ruedas juntas dejan cerca de 0,4%.
- Las dos quedan por debajo de la comisión de 1,2%.

Límites: el tweet no dice la ventana del índice COT (se usó 156 semanas; con 26, 52 y 104 la cartera tampoco pasa). No se descontó la prima del CEDEAR contra el CCL.
