# Predecir subas y caídas de acciones argentinas a 1-20 ruedas, con volumen (1/1/2027, pedido de Clau)

Reglas escritas antes de mirar: scripts/probar_volumen_corto.py (26 pistas x 4 plazos, árboles y mercado entero) y scripts/probar_goma.py (segunda parte, escrita después de ver la primera).
Yahoo, sin IOL. 66 acciones desde 2000, las 30 más operadas de cada día, contra el promedio de ese grupo. Se aprende hasta 2018 y se examina 2019-2026; los ADR, como segundo examen. Con precios al azar no pasa nada.

**LO QUE QUEDA: despegue sin volumen.** El papel que en 5 ruedas subió 8% o más que el grupo, con volumen igual o menor al normal, después rinde menos. Entrando al cierre siguiente, sin comisión:

| Ruedas | Hasta 2018 | 2019-2026 | Pierde contra el grupo (un día cualquiera: 54 de cada 100) |
|---|---|---|---|
| 5 | -0,77 (-1,30 a -0,24), 727 casos | -1,09 (-1,81 a -0,39), 497 | 59 y 59 |
| 10 | -1,21 (-1,94 a -0,41), 691 | -1,93 (-3,30 a -0,48), 470 | 62 y 62 |
| 20 | -1,53 (-2,45 a -0,51), 612 | -2,76 (-4,42 a -1,12), 414 | 61 y 62 |

- Es quedarse atrás, no caer: en pesos bajó 51 y 49 de cada 100 a 10 ruedas, casi lo mismo que cualquier día (48).
- Con volumen de 1,5 veces o más el efecto es más chico (-0,02 y -0,64 a 10 ruedas; no pasa).
- ADR: mismo sentido (-1,70 y -0,57 a 10 ruedas), pero desde 2019 con el cero adentro. En las 10 más operadas el despegue solo tampoco pasa.
- No alcanza para vender y recomprar (1,2%): el rango lo toca. Sirve para no comprar ese día y para elegir cuándo hacer una venta ya decidida.

**PREDICE PERO NO PAGA**
- La vuelta contraria: comprar lo que cayó 8% más que el grupo con volumen de 1,5 veces: +0,85 y +1,32 a 5 ruedas, sin comisión. Con 1,2% queda en cero.
- Suba con volumen del doble: sigue un día más (+0,44), pero al cierre siguiente ya no queda nada.
- Nueva York subió más que acá: +0,31 a 1 rueda; al cierre siguiente, +0,04.
- Árboles con todo junto, a 5 ruedas: +0,34 por lado, positivo los 8 años. No cubre la comisión.

**NO PREDICE**
- El mercado entero (sube o baja): 0 de 27 cruces pasaron; lo que andaba hasta 2018 se apagó.
- El lado de un movimiento fuerte: el volumen no lo dice (0,49; 0,50 es una moneda). Que viene uno, apenas (0,54).
Límites: solo papeles que hoy existen; volumen de Yahoo; el promedio del examen ya se había visto al elegir el despegue, los escalones y el cruce con volumen no.
