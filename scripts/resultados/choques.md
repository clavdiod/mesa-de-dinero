# Choques entre reglas: revisión del funcionamiento (27/12/2026)

Medido en vivo con scripts/medir_choques.py (solo lectura, solo totales) y con 10 años en scripts/probar_choques.py (choques_salida.txt). No cambia nada en main.

1. TOPE POR SECTOR contra CEDEARs. sector() da "otros" a casi todo CEDEAR y riesgo.evaluar frena con 2 abiertas del mismo sector. Cuenta reg.abiertas(), que incluye
   propuestas rechazadas y vencidas sin comprar, y las de 3 meses. Desde el 01/12 hay 2 o más; hoy 15 (9 aprobadas, 4 rechazadas, 2 vencidas). El Comité no votó más CEDEARs
   desde el 30/11. Energía: 5 (1 aprobada). Las abiertas vencen entre febrero y marzo.
2. PLAN DEL COMITÉ contra REVISIÓN EN FRÍO. armar_plan pone el objetivo a 3 veces el stop (mediana 30,5% a 60 ruedas); la ficha lo compara con el rango de UN mes y exige "acompañan".
   CEDEARs con señal de Wall Street: pasa 1 de 20.039. Argentinas a 20 ruedas: 0,77% de 8.302. En vivo: 107 aprobadas por el Comité, 0 propuestas; la última es del 19/11.
   Además Wall Street busca lo más fuerte del año y la ficha frena el 20% más caro del año (73% de esos casos).
   Destrabarlo solo no alcanza: ese plan rindió +1,62% neto por compra, -0,66 contra el grupo (-1,50 a 0,09). Las 10 cerradas del Comité: 2 ganaron, -0,93R promedio.
3. "SIGUE CAYENDO" en argentinas. El Comité las frena; la ficha tiene esa regla apagada desde el 19/11. Con el plan del Comité: las que caen +1,87 contra el grupo (0,71 a 3,20),
   las demás -0,09 (-0,61 a 0,37).
4. TARJETA contra ALARMA. Con la alarma tocada, veredicto_alarma.diario (tarjeta) da mantener o atento y analizar (aviso) da salir: piden distinta cantidad de motivos.
5. DOS PESOS por analista. Para llegar al Comité se usa nivel x calibración (18 de 21 en x0,3); en el Comité, otro peso (Cripto x0,96, Fuerza relativa x1,2).
6. El historial del Comité pierde el motivo de la revisión en frío de una ronda a la otra (88 de 107 sin motivo).

Sin choque: las dos vías de venta se ordenan (sin ok del supervisor no se pide vender); la línea de posiciones usa su propio tope por tema.
Pánico con Wall Street en contra: +0,86% contra +1,88% neto; los rangos se pisan, no se puede afirmar que ese voto sobre.
Posiciones: 30 propuestas; 9 cerradas, 8 ganaron, +0,76R; 21 abiertas, 8 ganando, +0,11R promedio.
