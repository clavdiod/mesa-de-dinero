# Duplicadoras del año y regla 60/260 (2/1/2027, tweets de @NickDrendel y @TOT_podcast_)

Reglas y vara, escritas antes de mirar: `scripts/probar_duplicadoras_60_260.py`. Salida: `probar_duplicadoras_60_260_salida.txt`. Yahoo, sin IOL. En dólares, con dividendos (argentinas, sin). Costo 1,2% ida y vuelta.

## A. Tener el papel solo si su media de 60 está arriba de la de 260. No pasa, ni para ganar ni para cuidar.

| Por año, neto | Mantener | 60/260 | Misma parte promedio, fija | Peor caída (mantener / 60/260 / fija) |
|---|---|---|---|---|
| CEDEARs, 2002-2026 | 15,3% | 10,4% | 10,9% | -54% / -27% / -38% |
| S&P fuera de CEDEARs, 2002-2026 | 16,2% | 9,7% | 12,0% | -53% / -33% / -39% |
| Mercado de EE.UU., 1927-2001 (informa) | 9,6% | 8,7% | 8,6% | -84% / -51% / -71% |
| Mercado de EE.UU., 2002-2026 (informa) | 10,3% | 9,4% | 8,7% | -55% / -38% / -44% |
| Argentinas, 2018-2026 (informa) | -5,5% | 2,7% | 1,7% | -86% / -44% / -52% |

- Contra mantener, puntos por año (rango 99%): CEDEARs -5,8 (-10,1 a -1,6), S&P -7,1 (-10,4 a -3,8).
- ¿Elige bien los momentos? Sin comisión y contra la misma parte fija: 0,0 (-2,8 a +2,4) y -1,6 (-4,4 a +0,7). Mercado de EE.UU. desde 1967: +1,0 (-1,4 a +3,6). No se distingue del azar.
- En el mercado de EE.UU. entero sí cumple la vara de cuidar (cuesta 0,9 puntos por año) en los dos períodos; en SPY cuesta 1,5. Cumplen 2 de 14 fondos (QQQ y XLF).
- Vecinas (50/200, 40/260, 60/200, 90/260): 9,4% a 10,4% por año. No depende del par elegido.
- Argentinas: rindió más, en un solo período malo; contra mantener +0,8 con rango -18 a +20.

## B. Comprar en enero las que subieron 100% o más el año anterior y tenerlas un año. No pasa.

| | Años | Compras | Neto promedio | Mediana | Ganan | Contra igual de nerviosos (rango 99%) | Vuelven a duplicar (nerviosos) |
|---|---|---|---|---|---|---|---|
| CEDEARs | 21 | 311 | +25,0% | +7,2% | 57% | -2,2 (-15,2 a +9,4) | 12% (9%) |
| S&P fuera de CEDEARs | 18 | 161 | +32,5% | +26,9% | 70% | +9,1 (-11,2 a +37,1) | 11% (5%) |
| S&P 400 (informa) | 20 | 250 | +28,5% | +9,7% | 60% | +2,3 (-13,6 a +19,9) | 8% (7%) |
| S&P 600 (informa) | 23 | 430 | +28,8% | +8,7% | 57% | +2,4 (-14,4 a +22,9) | 9% (8%) |

- A 20, 60 y 120 ruedas tampoco: CEDEARs +0,2, -0,2 y -0,3; S&P +1,2, +2,0 y +8,2, siempre con el cero adentro.
- Umbral 75% en el S&P: +10,7 (+0,5 a +23,9), pero CEDEARs -4,2 y S&P 400 0,0. No se confirma.
- Las CEDEARs que duplicaron en 2007 cayeron 56% al año siguiente; las de 2025, 21%.
- Argentinas: 3 años con casos, no alcanza.

## Límites

- Listas de hoy: faltan las que duplicaron y después quebraron o salieron. Eso infla a las duplicadoras y a mantener.
- Se probó solo del lado de la compra. Narang habla también de vender en corto; con futuros y comisiones bajas puede ser distinto.
- No se aplicó el filtro de liquidez del tweet (más de 50 millones de dólares por día).
