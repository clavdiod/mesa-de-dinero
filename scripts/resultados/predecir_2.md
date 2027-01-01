# Otras formas de predecir acciones argentinas (1/1/2027, pedido de Clau)

Reglas escritas antes de mirar: scripts/probar_predecir_2.py. Salida: predecir_2_salida.txt. Yahoo y argentinadatos, sin IOL. Entrada al cierre siguiente, contra las 30 más operadas.

**1. ORDENAR LOS PAPELES CON TODAS LAS PISTAS JUNTAS: predice en Argentina, no paga la comisión.** Árboles reentrenados cada año solo con el pasado, 2019-2026:

| | A 10 ruedas | A 20 ruedas |
|---|---|---|
| Los 5 mejores | +0,57 (t 3,4; 8 de 8 años) | +0,98 (t 3,5; 8 de 8) |
| Los 5 peores | -0,93 (t -4,7; 7 de 8) | -1,73 (t -4,8; 8 de 8) |
| Cartera de 5, por año, sin costo | +14,2 (6,7 a 21,8) | +10,7 (2,7 a 18,3) |
| Cartera de 5, por año, con 0,6% por punta | +1,1 (-6,1 a +8,6; 3 de 8) | +3,7 (-4,4 a +11,2; 4 de 8) |

- NO SIRVE como cartera que rota sola. Puede servir sin costo extra para elegir entre compras ya decididas y para no comprar los 5 peores.
- Solo con las 10 más operadas no funciona (-3,6 y +0,8 por año, con costo). En Brasil la misma máquina no predice nada (+0,03 y -0,09). Con blancos mezclados, negativo.
**2. VUELTA CONTRA EL SECTOR:** el papel que en 5 ruedas quedó atrás de los de su rubro recupera +0,65 a 10 ruedas; el que se adelantó, -0,54. Predice en las dos épocas y es la pista sola más fuerte. No paga 1,2.
**3. EL DESPEGUE SIN VOLUMEN AFUERA: no pasa la vara.** A 10 ruedas, hasta 2018 y desde 2019: Brasil -1,08 y -0,09; México -0,01 y -0,48; Chile -0,46 y -1,27. Mismo sentido, pero en Brasil se apagó.
**4. NO PREDICEN:** sector fuerte, mismo mes de otros años, cerca del máximo del año, subió en 12 meses, amplificar al mercado, tamaño, facilidad para moverlo. Lo que «le toca» por riesgo país, petróleo, Brasil, S&P o dólar
  es la misma vuelta de siempre: las cinco dan casi igual. Calendario: 0 de 20 (día de la semana, cambio de mes, feriados y meses).
Límites: solo papeles que hoy existen; 2019-2026 argentino ya se había mirado en las dos partes anteriores.
