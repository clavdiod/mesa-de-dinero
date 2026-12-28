# ¿Un modelo entrenado (machine learning) elige papeles mejor que el grupo? (28/12/2026)

Origen: guía de 10 láminas en X. Reglas fijadas antes de mirar: `scripts/probar_aprendizaje.py` y `scripts/confirmar_aprendizaje.py`.
Neto de costo, contra el promedio del grupo del mismo día. Rango 99% por semestres.

| Examen | 20 ruedas (principal) | 60 ruedas (informativo) |
|---|---|---|
| CEDEARs, 2016-2026 | +0,64 (-0,29 a +1,69) | +3,10 (+0,56 a +5,65) |
| S&P fuera de CEDEARs, 2008-2026 | +0,26 (-0,21 a +0,76) | +1,83 (+0,12 a +3,53) |

Confirmación a 60 ruedas:

| Grupo | Principal | Contra papeles igual de movidos | Sin los caídos |
|---|---|---|---|
| Medianas (S&P 400), nunca usadas | +1,31 (-0,35 a +2,82) | +0,25 (-0,85 a +1,25) | +0,85 (-0,29 a +1,99) |
| S&P fuera de CEDEARs (ya visto) | +1,83 (+0,09 a +3,59) | +0,52 (-0,61 a +1,88) | +1,09 (-0,31 a +2,58) |
| CEDEARs (ya visto) | +3,10 (+0,62 a +5,74) | +1,82 (+0,27 a +3,32) | +3,34 (+0,84 a +6,05) |

**No confirma.** Elige sobre todo papeles muy movidos (puesto 0,80 en volatilidad). En CEDEARs aguanta los controles, pero la lista de CEDEARs es la de hoy: muchos se
sumaron porque ya habían subido. Eso no se puede separar con esta historia; solo anotando elecciones hacia adelante.
Volatilidad: mejora 19% y 16% contra "últimos 10 días" (el rival del tweet), pero 4,5% y 0,7% contra la EWMA corregida: no llega a la vara de 5%.
Argentinas: pocos datos para entrenar; sin resultado.
Controles: el testigo al azar no pasa, el tramposo sí. Con 30 mercados inventados sin nada que aprender, la ventaja media fue -0,09 (no hay filtración).
Límite: solo empresas que hoy existen, lo que favorece al modelo.

## Agregado el mismo día: acciones, bonos y CEDEARs "de la época"

- **Acciones argentinas** (67, en dólares, examen 2018-2026, 60 ruedas): -1,30 (-3,64 a +1,09). Entrenado con EE.UU.: -2,36 (-5,20 a +0,19). No pasa.
- **Bonos soberanos en dólares** (11, desde 09/2021, con pagos sumados): no alcanzan los semestres para examinarlo. Bonos en pesos y letras: sin historia pública.
- **CEDEARs con historia propia en cada fecha** (`probar_cedears_epoca.py`): +0,42 (-4,68 a +5,52). Los que todavía no tenían historia como CEDEAR: +3,35 (+0,82 a +6,00).
  La ventaja estaba en los que se sumaron después. Límite: la primera fecha de data912 puede ser posterior al alta real, y el grupo queda chico (6 a 41 papeles hasta 2025).
