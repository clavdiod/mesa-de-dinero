# Saltos de apertura por debajo de la alarma: resultado (28/12/2026)

Yahoo y listas públicas, sin IOL ni cartera. Vara y límites: scripts/probar_saltos_apertura.py. Salida completa: saltos_apertura_salida.txt.
Los números son de la corrida "limpio" (desde 2013, sin aperturas falsas de Yahoo). Ese control se agregó después de ver la primera corrida;
el veredicto es el mismo en las dos.

- NO pasa la vara en ningún grupo: la peor apertura propia de 500 ruedas (E) no alcanza como "peor caso" de cada papel.
- Cubre (se pedía 95%): argentinas 86 / 82, CEDEARs 94 / 91, S&P sin CEDEAR 92 / 90 (alarma a 8% / 15%). Con el doble, como dice la guía: 92 / 93, 98 / 98, 98 / 97.
- Distingue papeles (se pedía 0,3): CEDEARs 0,46 y S&P 0,38 sí; argentinas 0,13 no (saltan todas juntas: 12/08/2019).
- Cartera de 10: sumar los peores saltos exagera 2,8 veces en CEDEARs. La peor apertura conjunta se queda corta (0,69% de las ruedas; tope 0,4%).
  En argentinas las dos pasan, pero la peor cartera real perdió 27,6% en una apertura.
- Dato útil: la alarma salta en la apertura 22 de cada 100 veces en CEDEARs y 9 a 12 en argentinas. Pérdida extra mediana 1,0 a 1,3 y 1,3 a 2,0 puntos;
  1 de cada 20, más de 7 a 9 en CEDEARs y más de 15 a 17 en argentinas. Contando todas las alarmas, promedio 0,3 a 0,6.
- La regla de limitar el monto según el salto no se probó aparte: usa la misma medida, que no alcanzó.
- Conclusión: no sumar el cálculo por papel. NO mezclar en main.
