# La cuenta honesta: resultado (30/12/2026)

Reglas, vara y límites: scripts/probar_cuenta_honesta.py (definidos antes de mirar datos reales; la segunda mitad de la vara 1 se corrigió tras un control con datos inventados). Yahoo, sin IOL.
Salida: cuenta_honesta_salida.txt. Lo anotado en la mesa: scripts/medir_cuenta_viva.py, solo lectura (corrida 52668961720).

- SIMULADOR: NO pasa la vara. Honesta menos mesa, por operación: argentinas -0,12 (rango -0,27 a +0,01) y +0,05; CEDEARs -0,03 (-0,06 a 0,00) y +0,09 (0,06 a 0,12) (plan corto y largo).
  Los saltos debajo de la alarma se compensan con los saltos arriba del objetivo. Las límites que solo se tocaron: 2% a 5% de las compras.
  En lo anotado por la mesa (pocas semanas): CEDEARs, 515 cerradas, -0,33 por operación (59 de 366 alarmas con salto); argentinas, sin cambio. Un analista (Cedears) pasa de ganar a perder.
- ACIERTOS: pasa la vara en los dos grupos. Con 30 señales salidas de menos de 4 ventanas de 10 ruedas, lo que muestra el analista erra más que suponer 50%:
  argentinas 27 contra 15 puntos (283 arranques), CEDEARs 21 contra 8 (824). El peso no sumó: -0,12 (-0,35 a 0,11) y +0,05 (-0,03 a 0,12).
  Pasa en 65 y 84 de cada 100 arranques. Con 4 o más ventanas erra menos, pero sigue peor que suponer 50% (23 contra 18; 18 contra 13).
- Hoy afecta a tres: Anticipador (x0, 6 días, 2 ventanas), Profesionales (x0,71, 4 días, 2 ventanas) y Ministro (x0,48, 17 días, 3 ventanas).
- Límites: las reglas hacen de analistas, solo compras; no se midieron los votos reales del Comité.
- Conclusión: dejar el simulador como está. Pedir 4 ventanas antes de que un peso se mueva de x1. NO mezclar esta rama en main.
