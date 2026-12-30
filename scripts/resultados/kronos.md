# Kronos, la IA que proyecta velas (30/12/2026)

Reglas y vara, escritas antes de mirar: `scripts/probar_kronos.py`. Salida: `probar_kronos_salida.txt`. En dólares, con dividendos.
200 CEDEARs (los más operados en Nueva York antes del inicio), 32 fechas del 2/9/2025 al 24/11/2026. Los pesos del modelo no cambian desde el 1/7/2025: no pudo haber visto estos precios.

**No pasa, ni a 10 ni a 20 ruedas, ni con el modelo mini.**

| | small, 20 ruedas (principal) | small, 10 | mini, 20 | mini, 10 |
|---|---|---|---|---|
| Acierta si sube o baja | 49,4% | 50,8% | 49,3% | 51,2% |
| Decir siempre "sube" | 53,3% | 52,1% | 53,3% | 52,1% |
| Orden (RankIC, rango 95%) | -0,040 (-0,107 a +0,033) | -0,038 (-0,094 a +0,017) | +0,001 (-0,059 a +0,065) | -0,004 (-0,044 a +0,040) |
| Sus 20 preferidos contra el grupo, sin costo | -1,11 | 0,00 | +0,48 | +0,43 |
| Lo mismo, neto de 1,2% (rango 99%) | -2,31 (-5,39 a +0,72) | -1,20 (-3,18 a +0,60) | -0,72 (-2,79 a +1,44) | -0,77 (-2,09 a +0,61) |
| Ganancia neta por compra | -1,26% | -0,69% | +0,33% | -0,26% |

- El grupo entero ganó +1,05% cada 20 ruedas, sin costo.
- La nota de small es sobre todo la suba reciente dada vuelta (parecido de -0,66): apuesta a que rebota lo que cayó. En estos meses eso no funcionó.
- Los 20 que menos le gustaban a small rindieron +2,48 puntos más que el grupo a 20 ruedas, sin costo. No es motivo para usarla al revés: se vio después y no se puso a prueba.
- Testigos: azar -0,70 (se esperaba cerca de -1,2, dentro de lo normal con 32 fechas); tramposa +21,2, pasa.

Límites: 15 meses de fechas y un solo tipo de mercado; no se probó Kronos-base ni reentrenarlo con nuestros papeles. No se descontó la prima del CEDEAR contra el CCL.
