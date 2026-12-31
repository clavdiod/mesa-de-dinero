# VWAP del día y VWAP anclado (láminas de @waynehopec69): resultado (31/12/2026)

Reglas, vara y límites, escritos antes de mirar: scripts/probar_vwap.py. Salida completa: vwap_salida.txt. Yahoo, sin IOL. Comisión 1,2%.
Los números son propios: las láminas casi no los dan.

## 1. Comprar en la línea anclada: NO pasa

| A 20 ruedas, contra el grupo, neto (rango 95%) | CEDEARs desde 12/2016 | S&P 500 fuera de CEDEARs desde 2002 | S&P 400 (informa) |
|---|---|---|---|
| Primer toque después de un salto | +0,40 (-1,75 a +2,51), 235 casos | -1,07 (-1,89 a -0,22), 509 | -0,14 (-1,13 a +0,88), 607 |
| Primer toque después de un pánico | +0,12 (-1,91 a +2,28), 65 | -1,89 (-3,07 a -0,73), 168 | -1,19 (-2,34 a -0,10), 189 |
| Recupera la línea del salto | +0,96 (-1,18 a +2,99), 280 | -0,41 (-1,46 a +0,62), 367 | -1,52 (-2,87 a -0,09), 563 |
| Recupera la línea del último techo | -0,77 (-1,29 a -0,30), 2.029 | -1,10 (-1,35 a -0,84), 4.172 | -1,18 (-1,52 a -0,84), 4.760 |

- CEDEARs 2002-2016 (informa): el toque después de un salto dio +1,41 (+0,03 a +3,59), pero no se repitió después ni en otras empresas.
- Argentinas: 30 casos del toque (+1,25, -1,09 a +4,80); no alcanza para decidir.

## 2. Como salida del Cazador: NO pasa

- Vender además al cerrar debajo de la línea, contra las alarmas de hoy: CEDEARs -0,46 (-0,98 a -0,01), S&P -0,27 (-0,62 a +0,08), S&P 400 -0,14 (-0,52 a +0,23).
- Con volumen: -0,52, -0,15 y -0,05. Una línea corrida al azar da parecido (-0,25, -0,20 y -0,41).
- Argentinas +2,23 (+0,40 a +5,01) con 84 casos, pero la línea al azar da +1,80: es por vender antes, no por el VWAP.

## 3. Arriba o abajo de la línea: no dice nada

- 10 ruedas después del salto, arriba menos debajo, a 20 ruedas: +0,42 (-1,79 a +2,60), -0,04 (-0,96 a +0,87) y +0,19 (-0,85 a +1,20).
- En el día (351 CEDEARs en Nueva York, velas de 60 minutos, 2/2024 a 12/2026): desde el mediodía hasta el cierre, -0,01% arriba y 0,00% debajo; "recupera", -0,01%.

## 4. Pista aparte (no era la pregunta)

CORREGIDO el mismo día: "las alarmas de hoy" de esta página son la alarma corta (8% y la mitad de lo ganado). El Cazador usa desde el 30/12 un plan de 60 ruedas con la
alarma a cerca de 15%. Contra ese plan, una alarma más amplia no mejora y el VWAP como salida da -2,59 y -1,51: rama claude/prueba-alarma-cazador.

En las compras del salto, mantener 60 ruedas sin alarma rindió más que las alarmas de hoy: CEDEARs +6,40 (+2,39 a +10,48), S&P +2,42 (+1,47 a +3,43), S&P 400 +3,32
(+1,52 a +5,60). El peor 5% empeora mucho: de -21% a -48%, de -25% a -39% y de -29% a -43%. Los papeles que quebraron no están, y eso favorece a mantener. No se probó una
alarma intermedia para el Cazador.

La señal tramposa (mira el futuro) pasa en todos: la prueba detecta una ventaja cuando existe.
Límite: solo papeles que hoy existen.
