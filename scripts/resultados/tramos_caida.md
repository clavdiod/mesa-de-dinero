# Comprar una caída en 4 tramos en lugar de todo junto (30/12/2026)

Reglas y vara, escritas antes de mirar: `scripts/probar_tramos_caida.py`. Salida: `probar_tramos_caida_salida.txt`. En dólares, con dividendos, con 1,2% ida y vuelta. Una sola corrida, sin ajustes.

**No pasa: ni gana más, ni cuida mejor que simplemente comprar menos.**

## Resultado a 2 años, desde la primera caída de 15%

| | Tramos | Todo junto | 12 cuotas | Tramos menos todo (rango 99%) | Peor 5%: tramos y todo |
|---|---|---|---|---|---|
| CEDEARs, 3.191 casos desde 1990 | +21,1% | +36,9% | +27,8% | -15,8 (-28,3 a -4,6) | -36% y -60% |
| S&P 500 fuera de CEDEARs, 4.058 | +20,4% | +36,9% | +27,9% | -16,5 (-27,6 a -6,8) | -15% y -46% |
| Índices, 119 (16 mercados) | +18,7% | +22,3% | +18,7% | -3,6 (-32,6 a +13,7) | -4% y -33% |
| Solo EE.UU. desde 1926, 19 | +16,8% | +30,8% | +23,8% | -14,0 (-28,2 a +1,6) | +1% y -21% |

- Contra tener siempre comprada la misma parte (36 a 38%): CEDEARs +3,4 (-0,3 a +7,7), S&P +3,5 (-0,2 a +7,2), índices +6,9 (-3,1 a +15,6). Cerca, pero el cero queda adentro en los tres. A 5 años pasa solo en S&P.
- Por qué rinde menos: en CEDEARs, 43 de cada 100 veces la caída no llega a -30% y queda comprado solo el 20% (tramos +19%, todo junto +71%). Si llega a -60%, es al revés (+4% contra -33%). De antemano no se sabe cuál toca.
- Plata nueva, esperar los tramos contra comprar ya: EE.UU. desde 1926 -10,8 (-17,6 a -4,1), CEDEARs -12,2 (-18,8 a -6,3), S&P -14,0 (-21,3 a -6,4).

## ¿Siempre vuelven? Caídas de 60% que recuperaron el máximo

| | En 2 años | En 5 años | En 10 años |
|---|---|---|---|
| CEDEARs | 23% | 50% | 65% |
| S&P 500 fuera de CEDEARs | 26% | 64% | 84% |
| Índices | 0% | 39% | 71% |

La realidad es peor: las empresas que quebraron no están en la lista.

Comprar recién a -60%, contra el grupo ese día, a 2 años y sin costo: CEDEARs +21 (-7 a +94), S&P +28 (+2 a +70). Se infla por lo mismo; no alcanza como señal.

## Notas

- Testigo con los días del mercado mezclados al azar: tramos contra la misma parte fija da -0,1, como debe ser.
- La columna ALARMA_8 no mide la alarma de la mesa: después de vender deja la plata en letras hasta el final, sin volver a comprar.
- Bitcoin y ethereum: 20 casos en 3 bloques, no alcanza para decidir.
