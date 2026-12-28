# Flujo de caja libre por precio (trabajo "The Alchemy of Multibagger Stocks"): resultado (27/12/2026)

Reglas, vara y límites: scripts/probar_flujo_caja.py. Salida completa: flujo_caja_salida.txt. SEC, Yahoo y Kenneth French; sin IOL.

- CAJA_ALTA (20% con más caja por precio) contra las demás, a 12 meses: NO pasa.
  CEDEARs -6,59 puntos (rango 97,5%: -11,89 a -1,50; 169 empresas, 63 fechas desde 2010); S&P 500 fuera de CEDEARs +3,06 (-0,16 a 6,50; 253 empresas).
- CAJA_ALTA_Y_LEJOS del máximo de 12 meses: NO pasa. CEDEARs -7,95 (-13,21 a -2,79); S&P +3,10 (-1,68 a 8,91).
- En CEDEARs la diferencia de medianas es chica (-1,27, con el cero adentro): pesan unas pocas ganadoras enormes con poca caja. Además, la lista de CEDEARs
  de hoy ya incluye a las que ganaron, y eso castiga a la regla.
- A 6 meses, en S&P, CAJA_ALTA da +1,49 (0,10 a 2,85), pero en CEDEARs -2,32. Era un plazo informativo: no cambia el resultado.
- French (caja contable, no libre; incluye las que desaparecieron), 20% con más caja por precio contra el mercado, ponderado por tamaño, puntos por año:
  1951-2003 +4,67 (2,28 a 6,96); 2004-2026 -0,30 (-4,08 a 3,60); 2010-2026 -2,58 (-7,20 a 2,04).
- Testigos: el azar no pasa y la tramposa sí, en los dos exámenes.
