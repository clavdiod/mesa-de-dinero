# Suba (o baja) de 5% con volumen x3, filtro de Finviz (video de @ThiccTeddy): resultado (31/12/2026)

Reglas, vara y límites, escritos antes de mirar: scripts/probar_suba_volumen3.py. Salida completa: suba_volumen3_salida.txt. Yahoo, sin IOL. Comisión 1,2%.

## NO pasa, ni para comprar ni como aviso de venta

Compra a 20 ruedas (el plazo principal), neto, contra el promedio de todos los papeles esos mismos días (rango 95%):

| Regla | CEDEARs desde 12/2016 | S&P 500 fuera de CEDEARs desde 2003 | S&P 400 (informa) |
|---|---|---|---|
| +5% con volumen x3 | +0,68 (-0,70 a +2,14), 1.960 casos | -0,76 (-1,16 a -0,36), 3.695 | -0,69 (-1,08 a -0,27), 5.221 |
| +5% sin pedir volumen | -0,62 (-1,22 a -0,06) | -0,54 (-0,82 a -0,27) | -0,83 (-1,04 a -0,62) |
| La que el Cazador ya ve | +1,50 (-0,19 a +2,99), 846 | -0,68 (-1,13 a -0,23), 1.444 | -0,71 (-1,32 a -0,08), 1.839 |
| La que el Cazador no ve | +0,61 (-1,16 a +2,52), 1.309 | -0,73 (-1,31 a -0,15), 2.395 | -0,53 (-1,00 a -0,02), 3.650 |

- A 5, 10 y 60 ruedas tampoco pasa. A 60: +1,39 (-0,81 a +3,64), +0,69 (-0,39 a +1,87) y +0,09 (-0,68 a +0,90).
- Con las alarmas de hoy de la mesa, contra el grupo: +0,05 (-0,70 a +0,84) en CEDEARs y -1,24 (-1,59 a -0,89) en el S&P 500.
- Suba de 10% con volumen, a 60 ruedas: pasa solo en el S&P 500, +2,55 (+0,58 a +4,62). CEDEARs +3,04 (-0,77 a +6,84) y S&P 400 +0,96 (-0,49 a +2,44): no se confirma.
- En CEDEARs la ganancia viene de pocos casos: sin el 5% mejor, -2,35 a 20 ruedas.
- Aviso de venta: después de -5% con volumen x3 el papel NO rinde menos que el grupo a 20 ruedas, sin comisión: +0,68 (-0,02 a +1,38) y +0,32 (-0,08 a +0,75). En papeles que venían ganando, +1,41 (-0,55 a +3,47) y +0,36 (-0,61 a +1,29).
- Argentinas (informa, pocos casos): comprar la suba dio -1,33 (-2,63 a +0,41) a 20 ruedas, 252 casos, y -3,61 (-5,19 a -1,37) a 60, 248 casos.

La señal tramposa (mira el futuro) pasa en CEDEARs, S&P 500 y S&P 400: la prueba detecta una ventaja cuando existe.
Límites: solo papeles que hoy existen; se decide con el cierre (el video mira a mitad de la rueda); el filtro "con opciones" no se pudo reconstruir.
