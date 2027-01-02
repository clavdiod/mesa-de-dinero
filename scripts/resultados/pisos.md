# Vix Fix, WaveTrend y UT Bot para comprar el piso (tweet de @_zheergen): resultado (02/01/2027)

Reglas, vara y límites, escritos antes de mirar: scripts/probar_pisos.py. Salida completa: pisos_salida.txt. Yahoo, sin IOL. Comisión 1,2%. Velas diarias.

## NO pasa ninguna

Neto contra el grupo a 20 ruedas (UT Bot, con su propia salida), rango 99%:

| Regla | CEDEARs desde 12/2016 | S&P 500 fuera de CEDEARs desde 2002 | S&P 400 (informa) |
|---|---|---|---|
| Vix Fix, primer día de pánico | -1,28 (-1,48 a -1,10), 20.054 | -1,09 (-1,20 a -0,98), 45.900 | -1,12 |
| Vix Fix, se apaga el pánico | -1,34 (-1,52 a -1,17), 20.604 | -1,18 (-1,28 a -1,09), 47.027 | -1,23 |
| WaveTrend | -1,27 (-1,83 a -0,62), 5.751 | -1,00 (-1,33 a -0,66), 12.009 | -1,12 |
| WaveTrend con divergencia | -0,98 (-1,82 a -0,22), 1.450 | -0,46 (-1,15 a +0,22), 3.008 | -1,08 |
| UT Bot | -1,23 (-1,34 a -1,12), 57.012 | -1,28 (-1,35 a -1,22), 125.191 | -1,32 |
| Los tres juntos | -1,56 (-2,25 a -0,72), 4.240 | -1,18 (-1,58 a -0,82), 8.998 | -1,40 |

- Contra papeles que cayeron parecido el mismo día, sin comisión: entre -0,27 y +0,37, con el cero adentro. El indicador no agrega nada a saber que el papel cayó.
- ¿Agarra el piso? Siguen cayendo 10% o más en 60 ruedas, contra los que cayeron parecido: Vix Fix 38,1 y 38,4 de cada 100 en CEDEARs, 31,1 y 31,2 en el S&P. WaveTrend 40,8 contra 43,7 y 35,5 contra 37,6: una mejora chica que se repite, pero no da más ganancia.
- UT Bot: unas 17 compras por papel por año, gana 31 de cada 100, +0,46% y +0,27% por compra antes de comisión.
- Vix Fix sobre el propio SPY desde 2000, sin comisión: a 5 ruedas +0,36 contra +0,13 de un día cualquiera; a 20 y 60 ruedas, igual que siempre.
- Argentinas: Vix Fix -1,07 (-1,78 a -0,44), WaveTrend -0,85 (-1,68 a -0,11), UT Bot -2,51 (-3,06 a -1,86).
- La señal tramposa pasa en todos; el mercado inventado no pasa ninguna regla.
Aclaración: antes de correr con datos reales se corrigió el desvío del Vix Fix de 1,8 a 2, que es el del código publicado. Límite: solo papeles que hoy existen, lo que favorece a comprar caídas.
