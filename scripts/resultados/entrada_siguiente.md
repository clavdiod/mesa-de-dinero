# ¿Alguna regla gana solo por comprar a un precio que ya pasó? Resultado (01/01/2027)

Reglas, vara y límites: scripts/probar_entrada_siguiente.py (definidos antes de mirar). Salidas: entrada_siguiente_*.txt. Yahoo, sin IOL. Comisión 1,2%.

- NINGUNA de las 16 mediciones de reglas que hoy pueden originar una compra depende del precio que ya pasó. Del cierre de la señal a la entrada real, la ventaja cambia entre -0,53 y +0,30 puntos, ninguna con t >= 2 y ninguna pasa de ganar a perder.
  Ejemplos, neto por compra (cierre / real): gap a 60 ruedas +8,16 / +8,07; Wall Street +3,49 / +3,43; Anticipador ARG +3,93 / +3,69; pánico en empresas que ganan +6,48 / +6,79.
- Cuánto inflaría el error del paper (anotarse la suba del día de la señal): gap a 20 ruedas, de +2,60 a +17,70; máximo de 52 semanas, de +0,57 a +5,57.
- Controles: el azar no depende; "subió 5%" muestra la trampa (ventaja 7,26 contra 0,68 en CEDEARs) y en argentinas es la única que da "depende".
- Funciones de la mesa con las dos entradas: Cazador (solo gap activo, 60 ruedas) y Anticipador ARG deciden lo mismo. Wall Street, Técnico, Historiador y la historia de pánicos todavía miden desde el cierre de la señal:
  con la entrada siguiente no cambia ninguna decisión. Lo que más se mueve: Técnico «fuerte» en argentinas, peso 1,06 a 0,83 (solo confirma).
- PÁNICOS: 0 de 9 grupos cambia. El único que se propone (CEDEAR que gana plata, con el mercado cayendo) sigue: típico +10,6 a +9,5; toca la alarma 18 a 20 de cada 100, justo en el tope de 20.
- ANTICIPADOR MUNDO: primer examen de futuro, 300 comparaciones, 0 distintas.
- No se pudo: Nasdaq no dio los sectores (Mundo se midió sin ellos) y el Merval de Yahoo vino con 1 dato (en argentinas los pánicos no se separaron por mercado en baja). Profesionales no tiene historia para rehacerlo.
- No dice que las reglas le ganen al grupo con comisión: eso sigue como lo dejó el Escéptico (29/12).
