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
