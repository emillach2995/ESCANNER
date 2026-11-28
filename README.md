# Escáner de sentimiento del dólar (DXY)

Detecta el sesgo del dólar estadounidense combinando:

- **Indicadores adelantados, coincidentes y rezagados** de FRED: tasas, diferenciales, brecha de la regla de Taylor, empleo, actividad, inflación, riesgo e incertidumbre EPU.
- Un **índice de sorpresas macro**, que compara cada dato publicado con lo esperado.
- **Noticias RSS** con un léxico direccional para el USD, más un canal separado para el **tono de la Fed** (halcón/paloma).
- El **régimen de la "sonrisa del dólar"** y una alerta de giro cuando los adelantados y los rezagados divergen.
- Una **prueba histórica sin mirar al futuro**, comparada contra un benchmark de momentum.
- Un **análisis de portafolio** que muestra qué posiciones ganan o pierden si el dólar se fortalece.

## Instalación

```bash
cd dxy-sentiment
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # y pega tu FRED_API_KEY (gratis en fredaccount.stlouisfed.org/apikeys)
```

## Uso

```bash
streamlit run app.py                         # dashboard
python report.py                             # reporte en terminal
python report.py --pesos adaptativa --csv salida
python portafolio.py mi_portafolio.csv       # señal aplicada a tu portafolio
python report.py --demo                      # datos simulados, sin clave
```

Opcionales: `pip install yfinance` calcula la beta empírica de tus acciones frente al dólar. `pip install transformers torch` junto con `DXY_USE_FOMC_ROBERTA=1` clasifica el tono de la Fed con FOMC-RoBERTa.

## Web con actualización automática

`python export_web.py` calcula el escáner y escribe `web/data.json`. La página `web/index.html` lee ese archivo. En claude.ai, una tarea programada ejecuta el exportador cada 30 minutos y vuelve a publicar la página con los datos nuevos.

Sin `FRED_API_KEY`, las series se descargan del endpoint público de gráficos de FRED (`fredgraph.csv`).

Tu portafolio va en `mi_portafolio.csv`, con las columnas `ticker,valor` y, de forma opcional, `sector,exposicion_internacional,larga_duracion`. Este archivo no se sube al repositorio.

## Página pública en GitHub Pages

El workflow `.github/workflows/pages.yml` corre cada 30 minutos, con cada push a `main` y a mano desde la pestaña Actions. Calcula el escáner **sin portafolio**, arma `_site/` con `build_site.py` y lo publica en GitHub Pages. Para activarlo ve a Settings → Pages → Source: **GitHub Actions**. La clave de FRED es opcional: puedes guardarla como secreto `FRED_API_KEY` en Settings → Secrets → Actions.

## Estructura

| Archivo | Qué hace |
|---|---|
| `dxysent/indicators.py` | Catálogo de indicadores, su categoría y su efecto sobre el USD |
| `dxysent/fred.py` | Descarga de FRED con caché |
| `dxysent/scoring.py` | Señales, índice de sorpresas, regla de Taylor, pesos adaptativos, régimen y prueba histórica |
| `dxysent/news.py` | Feeds RSS, léxico direccional y tono de la Fed |
| `dxysent/portfolio.py` | Sensibilidad del portafolio al dólar |
| `METODOLOGIA.md` | Explicación detallada y limitaciones |

Pruebas: `python -m pytest -q tests`

> Herramienta de análisis. No es una recomendación de inversión.
