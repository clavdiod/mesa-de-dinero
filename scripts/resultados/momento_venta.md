# Deducir el momento de vender una ganadora: resultado (27/12/2026)

Yahoo, 10 años, sin IOL. Definiciones, correcciones previas y límites: scripts/probar_momento_venta.py. Salida completa: momento_venta_salida.txt.
Escuela: 175 CEDEARs hasta 12/2022. Examen: los otros 176 desde 12/2022, y argentinas desde 12/2022.

- Momento: 2.520 reglas y un modelo de árboles, con dos metas. De 12 candidatos, ninguno pasó el examen en CEDEARs ni en argentinas.
  La mejor regla de la escuela le ganaba a la suerte ahí (t -25,7) y se desarmó afuera (-1,9; rango 99%: -11,1 a +4,0).
- Salida, 120 ruedas desde que el papel suma 25% en 63 (623 casos en el examen): ninguna le ganó a mantener.
  La elegida en la escuela (cierre bajo la media de 200) dio -1,5 en el examen (-3,7 a +0,4).
- Observado DESPUÉS, no era la vara definida: alarma móvil al 25% del máximo, reinvirtiendo: 10,9% contra 10,9% de mantener; peor 5% de los casos
  -27,5% contra -47,3%. En la escuela 8,5 contra 7,2 (-34 contra -54); argentinas 7,6 contra 8,0 (-40 contra -49).
- Alarmas de 8 a 15%: 8,3 a 8,6% reinvirtiendo y 1,5 a 4,5% si queda en efectivo, contra 10,9% de mantener (diferencia no concluyente reinvirtiendo).
- Conclusión: no se incorpora ninguna señal de momento. NO mezclar en main.
