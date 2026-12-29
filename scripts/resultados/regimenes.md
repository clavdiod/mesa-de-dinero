# Hidden Markov: calma, tendencia y pánico para saber cuándo comprar (29/12/2026)

Reglas y vara, escritas antes de mirar: `scripts/probar_regimenes.py`. Salida: `probar_regimenes_salida.txt`. En dólares, con dividendos (argentinas, sin). Una sola corrida, sin ajustes.

**No pasa, ni para esperar ni para salir.**

## 1. Esperar: rendimiento a 60 ruedas según el estado del día de la señal

| | Sin pánico | Con pánico | Diferencia (rango 99%) | Tramo final |
|---|---|---|---|---|
| CEDEARs, 353 papeles, 2000-2026 | +3,5% | +9,3% | -5,8 (-14,2 a +2,2) | -11,6 |
| Mercado EE.UU. 1937-2001 | +2,5% | +5,4% | -2,8 (-5,5 a +0,2) | -4,2 |
| Mercado EE.UU. 2002-2026 | +2,4% | +5,5% | -3,1 (-9,9 a +5,4) | -9,5 |
| Argentinas 2020-2026 (informa) | +5,4% | +35,8% | -30,4 (-43,5 a -10,2) | -46,0 |

- Apunta al revés de lo buscado: comprar en pánico rindió más. Tampoco queda probado como señal de compra (en CEDEARs y mercado el rango cruza el cero; argentinas son 6 años y pocos episodios).
- Esperar a que termine el pánico consiguió mejor precio en 49 de 100 episodios en CEDEARs (37) y 44 de 100 en el mercado (124). En los de 10 ruedas o más: 55 de 100 (11 casos) y 61 de 100 (44).
- A 20 ruedas, el 5% de peores casos en CEDEARs fue peor con pánico: -16,6% contra -6,8%.

## 2. Salir a letras de EE.UU. mientras hay pánico

| Por año, neto | Mantener | Con modelo | Peor caída |
|---|---|---|---|
| CEDEARs 2000-2026 | 16,0% | 10,9% | -54% a -38% |
| Mercado 1937-2001 | 10,7% | 6,9% | -51% a -65% |
| Mercado 2002-2026 | 10,0% | 6,0% | -55% a -39% |

Aun sin costos rinde menos en los tres.

## Controles

- El estado "tendencia" no es una tendencia: su promedio diario da cerca de cero. El modelo separa cuánto se mueve el mercado, no hacia dónde va.
- Estados definidos como en el tweet (por promedio) y regla simple de volatilidad: tampoco pasan.
- Tramposa (sabe el futuro): saliendo en pánico, CEDEARs 16,1% por año con peor caída -25%. La mejora aparece solo si se conoce lo que vino después.

Límite: CEDEARs y argentinas que hoy existen, lo que infla los niveles y sobre todo el rebote de comprar en pánico.
