# Teoría Dabul, versión 1: resultado (30/12/2026)

Reglas y vara, escritas antes de mirar: scripts/teoria_dabul.py. Salida completa: teoria_dabul_salida.txt. Yahoo, sin IOL. A 60 ruedas.
Aprendió con 176 CEDEARs (2003-2018). Examen desde 4/2019: 1 = otros 175 CEDEARs; 2 = 340 empresas del S&P 500 fuera de CEDEARs.

| Frecuencia de la etapa: con aviso / los demás papeles ese día | Examen 1 | Examen 2 | ¿Avisa en los dos? |
|---|---|---|---|
| Suba fuerte, 26 pistas juntas | 13,9% / 10,3% | 10,9% / 8,3% | Sí |
| Suba fuerte, regla simple | 14,1% / 12,5% | 12,2% / 10,8% | No (en el 2, rango -0,09 a +3,25) |
| Baja fuerte, 26 pistas juntas | 10,7% / 9,9% | 11,2% / 10,2% | No |
| Baja fuerte, regla simple | 11,5% / 10,3% | 9,9% / 9,0% | No (solo en el 1) |
| Meseta, 26 pistas juntas | 38,2% / 31,5% | 39,4% / 33,3% | Sí |
| Meseta, regla simple | 34,1% / 29,0% | 40,8% / 31,9% | Sí |

- Acierto de orden (50 = moneda): suba 56,1 y 56,6; baja 52,0 y 51,1; meseta 56,2 y 55,9.
- El aviso de suba con 26 pistas no aumenta las bajas en la misma medida (+0,5 y +0,3): tiene algo de dirección.
- Plata, contra el grupo a 60 ruedas y SIN comisión: suba +1,73 (0,04 a 3,63) y +0,58 (-0,15 a +1,44). La comisión es 1,2: NO pasa.
- Meseta: -0,98 (-1,84 a -0,16) y -0,60 (-1,22 a -0,03). NO alcanza para pagar la venta.
- Argentinas: no avisa ninguna.
- Reglas simples. Suba: 5 ruedas entre el 20% que más cayó, 20 ruedas entre el 40% más flojo y nervios de 60 ruedas altos contra los de 250.
  Meseta: cerca del máximo de 60 ruedas, con volumen en los días de suba, cuando pocos papeles están arriba de su media de 200.
- Estos exámenes ya se usaron: una versión 2 necesita datos nuevos (en vivo) para confirmarse.
Límite: solo papeles que hoy existen.

# Examen nuevo: los años anteriores a 2003, que la v1 nunca vio (30/12/2026)

Reglas: scripts/teoria_dabul_historia.py. Salida: teoria_dabul_historia_salida.txt. La v1 no se tocó (misma escuela: 176 papeles, 97.407 casos).
Examen 3 = 195 CEDEARs, 1969 a 9/2002. Examen 4 = 240 empresas del S&P 500 fuera de CEDEARs, 1974 a 9/2002.

| Modelo de 26 pistas: con aviso / los demás ese día | Examen 3 | Examen 4 |
|---|---|---|
| Suba fuerte | 15,0% / 12,0% | 14,5% / 11,4% |
| Meseta | 36,8% / 30,9% | 39,1% / 31,7% |
| Baja fuerte | 10,4% / 9,3% | 10,6% / 9,6% |

- Avisan las tres, con el rango 99% sobre cero en los dos. La baja no sirve como dirección: el mismo aviso sube también las subas (+1,1 y +1,7).
- El aviso de suba se repite en las cuatro épocas y en los dos grupos: entre +2,5 y +4,0 puntos de frecuencia.
- Plata del aviso de suba contra el grupo, SIN comisión: +1,50 (0,72 a 2,42) y +0,77 (0,33 a 1,25). Con 1,2 de comisión: +0,3 y -0,4. NO pasa.
- Papel por papel (17): el aviso acertó más que un día cualquiera en 11 y menos en 6 (NVDA, INTC, VIST, BABA, VALE, PFE).
- Límite: solo papeles que hoy existen. En años viejos favorece a comprar caídas, porque los que quebraron no están.

# 30 CEDEARs de cerca: 13 más, de rubros distintos (30/12/2026)

Reglas: scripts/teoria_dabul_30.py. Salida: teoria_dabul_30_salida.txt. v1 sin tocar; solo años que no estudió. Un aviso por papel cada 20 ruedas, contra los demás CEDEARs el mismo día.

| Aviso de suba | Avisos | Con aviso / los demás | Diferencia (rango 99%) | Contra el grupo a 60 ruedas, sin comisión |
|---|---|---|---|---|
| 13 nuevos | 1.258 | 13,8% / 12,1% | +1,8 (-0,5 a +4,2) | +0,55 (-0,67 a +1,92) |
| 17 de antes | 1.173 | 13,9% / 11,2% | +2,7 (-0,4 a +5,8) | +3,13 (+1,18 a +5,51) |
| Los 30 | 2.431 | 13,9% / 11,6% | +2,2 (+0,4 a +4,0) | +1,79 (+0,58 a +3,17) |
| Todos los CEDEARs | 18.982 | 14,2% / 11,2% | +3,0 (+2,1 a +4,0) | +1,41 (+0,68 a +2,22) |

- Meseta: 13 nuevos 36,0% / 30,9% (+5,1; +0,9 a +9,2); los 30, +5,2 (+2,6 a +8,0).
- Los 17 se eligieron por conocidos (NVDA, TSLA, AMZN): su plata está inflada por ser ganadores vistos desde hoy. El número a mirar es el de todos.
- Papel por papel la suba avisó mejor en 18 de 30. Con esta medida NVDA y VIST pasan a favor y JPM y XOM en contra (antes se comparaba contra un día cualquiera del papel): de a uno, el dato es frágil.
- ¿Se repite en el mismo papel? Acierto hasta 2002 contra desde 2019: relación 0,06 (-0,19 a +0,31). No. Plata: 0,44 (0,05 a 0,71), pero puede ser que hay papeles que suben más que el grupo con o sin aviso; sin probar.

# Acciones argentinas, 2000-2026 (30/12/2026)

Reglas, escritas antes de mirar: scripts/teoria_dabul_arg.py. Salida: teoria_dabul_arg_salida.txt. IOL (96 consultas en total con el sondeo; quedaron 13.277) y Yahoo, en dólares CCL. 73 papeles con datos, 62 operables; 5 ya no cotizan (TS, PSUR, INDU, CAPU, IRCP).

- La v1 tal cual, 2001-2026: suba 12,3% con aviso / 11,4% (+0,95; -0,01 a +2,06): NO avisa. Meseta 35,4% / 32,8% (+2,6; +1,1 a +3,9): avisa. Baja: no. Plata: ninguna. Desde 2019 la suba da 0,0.
- Teoría propia (aprendió 2001-2013, examen desde 4/2014): ninguna etapa pasa, ni con modelo ni con regla, ni con US$ 20.000 ni 100.000 por día.
- Se mueven en bloque: el día solo explica 45% de las bajas (CEDEARs 23%), 24% de las subas (8%) y 22% de las mesetas (13%). Relación mediana entre papeles 0,57 contra 0,27.
- El momento del país, seis condiciones. SIRVEN dos, y solo para las bajas del promedio argentino a 60 ruedas:
  promedio debajo de su media de 200: baja fuerte 28,4% contra 11,0% (rango de la diferencia 2,9 a 31,6; mitades 23 y 10);
  riesgo país arriba de su promedio de 250: 27,9% contra 9,8% (4,1 a 32,3; mitades 23 y 12).
  Ninguna anuncia la suba. Lo que rindió después (+5,4% contra -1,2%) no alcanza para probar que venda o compre mejor (rango -4 a +16).
- Límites: 26 subas y 23 bajas del promedio en 26 años, son pocas. Faltan la mayoría de las que quebraron. MIRG perdió su historia por una división de acciones mal cargada en las dos fuentes; VALO, antes de 2017.

# Semáforo argentino con más historia: 1994-2026 (30/12/2026)

Reglas, escritas antes de mirar: scripts/semaforo_arg_historia.py. Salida: semaforo_arg_historia_salida.txt. El Merval anterior a 11/2023 ya no está en Yahoo, IOL ni stooq: ese examen quedó sin datos.
Se usó el promedio de ADR en dólares (2 papeles en 1994, 5 o 6 de 1995 a 2000). Las cuentas de las dos luces con ADR se agregaron después de la primera corrida, por esa falta.

- EXAMEN NUEVO 11/1994-12/2000, índice bajo su media de 200: bajas fuertes 19,0% contra 16,8%, con las mitades de signo opuesto. No confirma la señal del índice en esos años (tampoco la desmiente: rango -25 a +28).
- Toda la historia 1994-2026, índice bajo su media: 25,9% contra 11,6% (0,9 a 28,0).
- Riesgo país arriba de su promedio de 250, 2000-2026: 30,0% contra 9,0% (7,5 a 35,3; mitades 24 y 15). Es la más firme.
- Juntas, 2000-2026: ninguna 8,3%; una 17,1%; las dos 34,0% (las dos contra el resto: 5,4 a 40,6).
- Peor 5% de los casos a 60 ruedas: -22% sin luces, -50% con las dos. El rendimiento promedio no se distingue (-3,5% contra +5,7%; -20 a +4).
- Otros 13 países, solo el índice: más bajas bajo la media en 12, diferencia mediana 6 puntos.
