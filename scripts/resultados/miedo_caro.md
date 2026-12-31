# "Miedo caro": VIX muy por encima de lo que el S&P se movió de verdad (31/12/2026)

Reglas, vara y límites, escritos antes de mirar: scripts/probar_miedo_caro.py. Salida: miedo_caro_salida.txt. Yahoo y data912, sin IOL.
**CONCLUSIÓN FINAL: NO SE AGREGA. El promedio por día pasa en el índice, pero convertido en una compra real no le gana a comprar cualquier día.**

- ÍNDICE S&P 500 a 60 ruedas, sin dividendos ni comisión. 2010-2026 (después de publicado el estudio): +5,54% con miedo caro contra +2,48% el resto;
  diferencia +3,07 (rango +1,50 a +4,44; azar hasta +1,47). Sube 83 contra 73 de cada 100. Son 630 días, pero solo 14 episodios.
  1993-2009: +4,17% contra +0,86%, diferencia +3,30 (+1,30 a +5,31), justo dentro del azar (+3,33). Sin 2008, 2009 y 2020: +2,15 (+0,89 a +3,39), pasa.
  A 20 ruedas, 2010-2026: +2,21% contra +0,75%, diferencia +1,46 (+0,73 a +2,11), pasa.
- COMPRAS a 60 ruedas, con las alarmas de hoy y 1,2%: CEDEARs en tendencia +1,71% contra -0,02% (diferencia +1,73, +0,74 a +2,61), pasa;
  S&P 500 fuera de CEDEARs +0,91% contra +0,16% (+0,75, -0,03 a +1,46), no pasa por poco. Gap con volumen: -0,28 y +0,61, dentro del azar.
- El VIX alto solo da lo mismo o más en el índice (+4,58, 2010-2026): restar la volatilidad real no muestra un agregado claro.
- Al revés no sirve: con la prima baja el índice no rindió menos desde 2010 (+1,11, -0,41 a +2,82). No es un motivo para no comprar.
- La cuenta de "esperar" de la salida no se usa: solo mira los casos en que la señal llegó dentro de las 20 ruedas, y eso no se sabe de antemano.
- Control previo con mercados inventados: sin efecto pasó 1 de 60 veces. Con un efecto de unos 3 puntos lo vio solo 5 de 24: es una prueba exigente.
- Límites: pocos episodios; los dos exámenes de compras comparten las mismas fechas; solo papeles que hoy existen.

## Convertida en una compra real del SPY (scripts/probar_miedo_caro_compra.py, salida miedo_caro_compra.txt)

Una compra al aparecer la señal, 60 ruedas, comisión 1,2%, 42 compras por época. Neto medio contra comprar cualquier día:
- 2010-2026: sin alarma +2,14% contra +1,70% (el azar iguala 27 de cada 100 veces); alarma de 8% +1,58% contra +1,18% (30); de 15% +1,62% contra +1,51% (45).
- 1993-2009: sin alarma -0,18% contra +0,40% (75); alarma de 8% -0,17% contra +0,16% (64); de 15% +0,01% contra +0,15% (54).
- Se pedía 1 punto de ventaja en las dos épocas y que el azar igualara menos de 10 de cada 100: no cumple ninguna.
Por qué cambia: el promedio por día cuenta muchas veces los episodios largos, que terminaron bien. Quien compra entra una vez, al principio.
