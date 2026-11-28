### Cómo se calcula el puntaje

1. **Datos (FRED).** 24 series de EE. UU. Se llevan a frecuencia mensual y se desplazan según su rezago de publicación, para no usar datos que todavía no existían.
2. **Señal por indicador.** Momentum (cambio de 1 a 6 meses) o nivel, normalizado con un z-score móvil de 10 años y con el signo de su efecto sobre el USD. Ejemplo: si las solicitudes de desempleo suben, la señal es negativa para el dólar.
3. **Cuatro bloques:**
   - **Adelantados (40%)**: tasas a 2 años, rendimiento real, diferencial con Alemania, brecha de la regla de Taylor, solicitudes de desempleo, permisos, pedidos, confianza, condiciones financieras, VIX, spreads e incertidumbre EPU (basada en noticias).
   - **Sorpresas (20%)**: cada dato publicado comparado con lo que se esperaba, al estilo del Citi Economic Surprise Index, con decaimiento exponencial.
   - **Coincidentes (25%)**: empleo, producción, ventas e ingreso.
   - **Rezagados (15%)**: desempleo, inflación subyacente, Fed Funds y crédito.
4. **Pesos adaptativos (opcional).** Cada señal pesa según su correlación de rangos (IC) con el rendimiento del dólar a 3 meses. El IC se mide con los últimos 60 meses y sólo con datos ya conocidos en cada fecha.
5. **Noticias.** Usa un léxico *direccional para el USD*, no un sentimiento genérico: "la Fed recorta tasas" es bajista para el dólar aunque suene "positivo". Tiene reglas para pares de divisas (si EUR/USD sube, el USD baja) y para negaciones. El **tono de la Fed** (halcón/paloma) se mide aparte, y opcionalmente con el modelo FOMC-RoBERTa.
6. **Régimen ("sonrisa del dólar").** Cruza el eje de riesgo con el de crecimiento de EE. UU. También avisa cuando el riesgo sube y el dólar cae, es decir, cuando falla su papel de refugio, como ocurrió en abril de 2025.
7. **Escala.** El z compuesto se convierte en un puntaje de −100 a +100 con `100·tanh(z)`. Hasta ±20 se lee como neutral, desde ±20 como sesgo y desde ±50 como sesgo fuerte.

### Limitaciones

- Las divisas son muy difíciles de predecir a corto plazo (rompecabezas de Meese-Rogoff). Por eso la prueba histórica compara contra un benchmark de momentum.
- FRED publica los datos **ya revisados**, no los que se conocían en tiempo real, y eso hace la prueba histórica algo optimista. Para evitarlo habría que usar ALFRED, que guarda las versiones originales.
- El DXY de ICE no está en FRED. Se usa como sustituto el índice amplio de la Fed (DTWEXBGS).
- Esto no es una recomendación de inversión.
