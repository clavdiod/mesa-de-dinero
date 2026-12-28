# Los 15 indicadores gratis de alblanz para TradingView (28/12/2026)

Reglas y vara: `scripts/probar_alblanz.py`. Salida: `probar_alblanz_salida.txt`. Contra el promedio del grupo en los mismos días. Rango 99% por semestres.
D = diaria a 20 ruedas; S = semanal a 60; M = mensual (crt a 60, estacional a 20). Son 36 reglas para comprar y 35 para vender.

**No pasó ninguna.** Se pedía el rango 99% del lado correcto en CEDEARs y en el S&P. Testigos bien: el azar no pasa y la tramposa sí.
Tampoco pasa ninguna de compra en los dos exámenes si se saca la comisión.

## Comprar (neto de 1,2%; sirve arriba de cero)

| Señal | CEDEARs (desde 12/2016) | S&P fuera de CEDEARs (desde 2003) | Argentinas (desde 2018) |
|---|---|---|---|
| D_adr | -1,18 (-1,28 a -1,09) | -1,17 (-1,22 a -1,11) | -1,02 (-1,32 a -0,72) |
| D_armonico | -0,60 (-1,85 a +0,72) | -0,69 (-1,35 a -0,03) | pocos casos |
| D_armonico_prz | -0,83 (-1,90 a +0,63) | -1,01 (-1,52 a -0,43) | +0,09 (-3,20 a +3,36) |
| D_barrida | -1,32 (-1,61 a -1,02) | -1,17 (-1,37 a -0,98) | -1,27 (-2,57 a -0,14) |
| D_bos | -1,25 (-1,65 a -0,87) | -1,35 (-1,51 a -1,18) | -1,78 (-2,88 a -0,98) |
| D_choch | -1,05 (-1,38 a -0,71) | -1,26 (-1,46 a -1,05) | -1,87 (-3,06 a -0,68) |
| D_confluencia | -1,20 (-1,38 a -1,01) | -1,21 (-1,29 a -1,13) | -1,09 (-1,64 a -0,58) |
| D_crt | -1,15 (-1,24 a -1,04) | -1,21 (-1,26 a -1,17) | -1,19 (-1,53 a -0,86) |
| D_fvg_nueva | -1,27 (-1,44 a -1,12) | -1,26 (-1,33 a -1,18) | -1,63 (-2,17 a -1,19) |
| D_fvg_vuelta | -1,18 (-1,30 a -1,07) | -1,18 (-1,26 a -1,10) | -0,95 (-1,50 a -0,44) |
| D_ob_con_tendencia | -1,46 (-1,88 a -1,03) | -1,35 (-1,52 a -1,17) | -0,61 (-1,56 a +0,15) |
| D_ob_nuevo | -1,05 (-1,34 a -0,77) | -1,34 (-1,46 a -1,22) | -2,03 (-3,11 a -1,10) |
| D_ob_vuelta | -1,42 (-1,65 a -1,12) | -1,26 (-1,38 a -1,15) | -0,88 (-1,68 a -0,14) |
| D_ob_vuelta1 | -1,43 (-1,70 a -1,12) | -1,30 (-1,43 a -1,17) | -0,75 (-1,50 a +0,16) |
| D_smt | -1,16 (-1,44 a -0,91) | -1,24 (-1,41 a -1,08) | -1,86 (-2,68 a -1,06) |
| D_squeeze | -1,12 (-1,46 a -0,71) | -1,36 (-1,54 a -1,18) | -1,03 (-2,69 a +0,48) |
| D_zona_nueva | -0,81 (-1,11 a -0,48) | -1,22 (-1,38 a -1,07) | -2,31 (-3,29 a -1,43) |
| D_zona_vuelta | -0,89 (-1,26 a -0,48) | -1,12 (-1,26 a -1,00) | -1,53 (-2,43 a -0,82) |
| M_crt_mes | -1,65 (-2,69 a -0,62) | -1,02 (-1,41 a -0,64) | -1,08 (-5,17 a +1,98) |
| M_estacional | -1,31 (-1,72 a -0,95) | -1,17 (-1,35 a -0,99) | -2,14 (-5,55 a +0,95) |
| S_armonico | -2,74 (-7,88 a +2,80) | -0,90 (-2,57 a +0,78) | pocos casos |
| S_armonico_prz | -0,14 (-3,51 a +3,67) | -1,02 (-3,19 a +1,28) | pocos casos |
| S_barrida | -2,07 (-5,42 a +0,81) | -1,36 (-2,20 a -0,42) | +0,39 (-7,02 a +8,20) |
| S_bos | -0,38 (-1,68 a +1,40) | -1,47 (-2,13 a -0,84) | -2,95 (-9,11 a +0,90) |
| S_choch | -2,00 (-3,21 a -0,88) | -1,55 (-2,39 a -0,74) | -2,54 (-6,69 a +3,13) |
| S_crt | -1,30 (-1,71 a -0,90) | -1,20 (-1,46 a -0,95) | -1,41 (-2,92 a +0,30) |
| S_fvg_nueva | -1,29 (-1,74 a -0,90) | -1,44 (-1,80 a -1,09) | -2,47 (-4,42 a -0,65) |
| S_fvg_vuelta | -1,03 (-1,77 a -0,34) | -1,10 (-1,40 a -0,77) | -0,75 (-2,57 a +1,17) |
| S_ob_con_tendencia | -1,75 (-3,08 a -0,42) | -1,64 (-2,25 a -1,04) | -1,40 (-6,04 a +2,72) |
| S_ob_nuevo | -0,62 (-1,59 a +0,44) | -1,43 (-2,01 a -0,87) | -1,68 (-5,33 a +1,40) |
| S_ob_vuelta | -2,19 (-3,68 a -0,55) | -1,44 (-2,14 a -0,82) | -0,83 (-5,30 a +2,22) |
| S_ob_vuelta1 | -1,95 (-3,65 a -0,05) | -1,17 (-1,96 a -0,47) | -1,00 (-6,03 a +2,49) |
| S_smt | -1,90 (-3,15 a -0,64) | -1,46 (-2,08 a -0,78) | -3,32 (-5,86 a -1,29) |
| S_squeeze | +0,09 (-1,63 a +1,81) | -1,52 (-2,26 a -0,79) | -0,78 (-11,88 a +5,82) |
| S_zona_nueva | -1,46 (-2,60 a -0,23) | -1,46 (-2,01 a -0,92) | -0,42 (-4,29 a +3,04) |
| S_zona_vuelta | -1,12 (-2,17 a -0,21) | -1,21 (-1,66 a -0,78) | +1,46 (-1,82 a +5,31) |

## Vender (sin costo; sirve debajo de cero)

| Señal | CEDEARs (desde 12/2016) | S&P fuera de CEDEARs (desde 2003) | Argentinas (desde 2018) |
|---|---|---|---|
| D_adr | -0,04 (-0,14 a +0,04) | -0,01 (-0,05 a +0,03) | -0,18 (-0,39 a +0,06) |
| D_armonico | +0,27 (-1,09 a +1,58) | -0,04 (-0,66 a +0,63) | pocos casos |
| D_armonico_prz | +0,44 (-0,57 a +1,54) | +0,08 (-0,31 a +0,48) | -0,16 (-3,55 a +4,35) |
| D_barrida | +0,09 (-0,28 a +0,49) | -0,13 (-0,29 a +0,01) | +0,17 (-1,08 a +1,26) |
| D_bos | +0,14 (-0,10 a +0,37) | +0,29 (+0,00 a +0,60) | +0,71 (-0,31 a +1,85) |
| D_choch | -0,25 (-0,51 a +0,02) | -0,01 (-0,20 a +0,18) | -0,11 (-0,96 a +0,69) |
| D_crt | -0,01 (-0,10 a +0,09) | +0,01 (-0,03 a +0,05) | +0,05 (-0,30 a +0,41) |
| D_fvg_nueva | -0,01 (-0,20 a +0,17) | +0,15 (+0,04 a +0,26) | +0,31 (-0,23 a +0,83) |
| D_fvg_vuelta | -0,06 (-0,24 a +0,11) | +0,01 (-0,07 a +0,10) | +0,03 (-0,51 a +0,56) |
| D_ob_con_tendencia | +0,23 (-0,22 a +0,76) | +0,10 (-0,18 a +0,38) | -0,95 (-2,71 a +0,98) |
| D_ob_nuevo | -0,01 (-0,19 a +0,18) | +0,13 (-0,07 a +0,33) | +0,13 (-0,76 a +0,88) |
| D_ob_vuelta | +0,13 (-0,16 a +0,45) | -0,09 (-0,24 a +0,06) | -0,61 (-1,79 a +0,45) |
| D_ob_vuelta1 | +0,17 (-0,17 a +0,53) | -0,12 (-0,27 a +0,06) | -1,02 (-2,24 a +0,32) |
| D_smt | +0,03 (-0,16 a +0,21) | +0,04 (-0,12 a +0,19) | -0,03 (-1,62 a +1,38) |
| D_squeeze | +0,17 (-0,29 a +0,59) | +0,15 (-0,01 a +0,32) | +0,09 (-0,75 a +0,99) |
| D_zona_nueva | -0,15 (-0,48 a +0,12) | +0,03 (-0,16 a +0,19) | +0,28 (-0,71 a +1,33) |
| D_zona_vuelta | +0,17 (-0,12 a +0,46) | -0,10 (-0,21 a +0,01) | -0,18 (-1,24 a +0,73) |
| M_crt_mes | -0,19 (-1,05 a +0,62) | -0,16 (-0,53 a +0,23) | +1,47 (-1,13 a +3,67) |
| M_estacional | +0,06 (-0,54 a +0,73) | +0,01 (-0,33 a +0,35) | pocos casos |
| S_armonico | -1,74 (-6,91 a +4,59) | -0,80 (-2,58 a +1,00) | pocos casos |
| S_armonico_prz | -0,28 (-4,07 a +4,09) | -0,24 (-1,82 a +1,51) | pocos casos |
| S_barrida | +1,16 (+0,16 a +2,38) | -0,24 (-0,80 a +0,30) | -0,20 (-3,27 a +3,90) |
| S_bos | -0,23 (-2,38 a +1,73) | +0,99 (-0,29 a +2,65) | -3,92 (-8,18 a +2,16) |
| S_choch | +0,38 (-1,25 a +2,19) | +0,39 (-0,40 a +1,26) | -1,08 (-4,14 a +0,82) |
| S_crt | +0,06 (-0,33 a +0,49) | -0,03 (-0,23 a +0,15) | -0,33 (-1,52 a +0,60) |
| S_fvg_nueva | +0,02 (-0,73 a +0,89) | -0,21 (-0,62 a +0,20) | +1,67 (-0,31 a +4,04) |
| S_fvg_vuelta | -0,42 (-1,21 a +0,29) | -0,31 (-0,65 a +0,08) | +0,73 (-1,67 a +3,13) |
| S_ob_con_tendencia | -1,27 (-2,90 a +0,24) | -0,78 (-1,75 a +0,27) | -4,42 (-8,07 a +0,96) |
| S_ob_nuevo | -0,19 (-1,75 a +1,37) | +0,65 (-0,24 a +1,82) | -1,57 (-4,80 a +1,83) |
| S_ob_vuelta | -0,32 (-1,31 a +0,63) | -0,66 (-1,34 a +0,00) | -1,48 (-5,73 a +2,34) |
| S_ob_vuelta1 | -0,29 (-1,18 a +0,56) | -0,77 (-1,56 a -0,02) | -1,34 (-5,87 a +3,85) |
| S_smt | +0,10 (-1,71 a +1,92) | -0,21 (-0,78 a +0,37) | -0,90 (-5,48 a +2,70) |
| S_squeeze | +0,65 (-0,96 a +1,99) | -0,25 (-1,47 a +0,75) | -3,10 (-11,74 a +4,97) |
| S_zona_nueva | -0,41 (-1,57 a +0,74) | -0,19 (-0,65 a +0,28) | +1,64 (-2,88 a +6,71) |
| S_zona_vuelta | -0,25 (-1,23 a +0,70) | -0,59 (-1,02 a -0,23) | +0,08 (-3,43 a +4,28) |

S_ob_vuelta1 y S_zona_vuelta pasan solo en el S&P; en CEDEARs, no. Con 71 reglas, alguna pasa sola por azar.

## La estadística de order blocks del autor

Primera vuelta alcista: su cuenta da 50,8 de cada 100 en CEDEARs, 53,0 en el S&P y 46,8 en argentinas, casi lo mismo que cualquier papel ese día. No cuenta las zonas que se rompen en la primera vuelta; contándolas como falla, 44,9, 48,1 y 42,1.

## Fuerza de monedas

Que el dólar sea la más débil o la más fuerte de las 8 no anticipa al grupo, y la moneda más fuerte no le sigue ganando a la más débil (a 20 y 60 ruedas, el cero adentro en todas).

## No probado

Sesiones y killzones (horarios dentro del día) y ADR en su versión intradiaria. La calculadora de tamaño no predice y la matriz de correlación no da señal (la idea se probó el 27/12). Solo papeles que hoy existen; parámetros normales del autor.
