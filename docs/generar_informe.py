"""Genera docs/Informe_investigacion_dolar.pdf (python docs/generar_informe.py)."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

FONT_DIR = "/usr/share/fonts/truetype/liberation/"  # en Windows/Mac cambia a una ruta con Arial o similar
pdfmetrics.registerFont(TTFont("DV", FONT_DIR + "LiberationSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", FONT_DIR + "LiberationSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-I", FONT_DIR + "LiberationSans-Italic.ttf"))
pdfmetrics.registerFont(TTFont("DV-BI", FONT_DIR + "LiberationSans-BoldItalic.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")

INK, MUTED, ACCENT, RULE, SOFT = (colors.HexColor(c) for c in ("#191919", "#666666", "#1b64be", "#d9d9d9", "#eef4fc"))

base = ParagraphStyle("base", fontName="DV", fontSize=9.6, leading=14.2, textColor=INK, alignment=TA_LEFT,
                      spaceAfter=6)
small = ParagraphStyle("small", parent=base, fontSize=8, leading=11, textColor=MUTED)
cell = ParagraphStyle("cell", parent=base, fontSize=8.2, leading=11.2, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="DV-B")
h1 = ParagraphStyle("h1", parent=base, keepWithNext=1, fontName="DV-B", fontSize=15, leading=20, spaceBefore=10, spaceAfter=8,
                    textColor=ACCENT)
h2 = ParagraphStyle("h2", parent=base, keepWithNext=1, fontName="DV-B", fontSize=11.2, leading=15, spaceBefore=8, spaceAfter=4)
title = ParagraphStyle("title", parent=base, fontName="DV-B", fontSize=24, leading=30, spaceAfter=10)
subtitle = ParagraphStyle("subtitle", parent=base, fontSize=12.5, leading=18, textColor=MUTED, spaceAfter=18)
bullet = ParagraphStyle("bullet", parent=base, leftIndent=14, bulletIndent=3, spaceAfter=3)
callout = ParagraphStyle("callout", parent=base, backColor=SOFT, borderPadding=(8, 10, 8, 10), leftIndent=10,
                         rightIndent=10, spaceBefore=6, spaceAfter=12)


def P(t, s=base):
    return Paragraph(t, s)


def bullets(items):
    return [Paragraph(i, bullet, bulletText="•") for i in items]


def table(rows, widths, header=True):
    data = [[P(c, cellb if (header and r == 0) else cell) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, ACCENT)]
    t.setStyle(TableStyle(style))
    return t


def on_page(c, doc):
    c.saveState()
    c.setFont("DV", 7.5)
    c.setFillColor(MUTED)
    c.drawString(2 * cm, 1.2 * cm, "Métodos para anticipar la tendencia del dólar · Noviembre 2026")
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{doc.page}")
    c.restoreState()


W = A4[0] - 4 * cm
story = []

# ---------------- Portada ----------------
story += [Spacer(1, 3 * cm),
          P("Cómo anticipar la tendencia del dólar con datos macroeconómicos y noticias", title),
          P("Revisión de la evidencia académica y de los bancos centrales, y cómo se aplicó en el escáner "
            "de sentimiento del DXY", subtitle),
          P("28 de noviembre de 2026", small),
          Spacer(1, 1.2 * cm),
          P("<b>Resumen ejecutivo</b>", h2)]
story += bullets([
    "Predecir divisas a corto plazo es difícil. Desde Meese y Rogoff (1983), la mayoría de los modelos "
    "con fundamentos no supera a una caminata aleatoria a 1-3 meses. Toda señal debe compararse contra un "
    "benchmark simple, y es razonable esperar ventajas modestas.",
    "Los métodos con mejor evidencia para el dólar son: <b>(1)</b> los fundamentos de política monetaria "
    "(regla de Taylor y diferenciales de tasas), <b>(2)</b> el ciclo económico de EE. UU. (la producción industrial "
    "anticipa hasta 25% de la variación del dólar a un año), <b>(3)</b> las <b>sorpresas</b> de los datos frente "
    "a lo esperado y <b>(4)</b> los índices de riesgo e incertidumbre construidos a partir de la prensa.",
    "En noticias, la evidencia favorece claramente los modelos de lenguaje (FinBERT, RoBERTa, LLMs) sobre los "
    "diccionarios. Además, el tono de la Fed debe medirse como <b>halcón/paloma</b> y no como positivo/negativo.",
    "El sentimiento extremo en los medios tiende a <b>revertirse</b> en divisas (Filippou, Taylor y Wang). "
    "Por eso las noticias sirven más como confirmación o alerta de corto plazo que como señal principal.",
    "Las relaciones cambian de régimen. En abril de 2025 el dólar cayó en plena aversión al riesgo y con "
    "diferenciales a su favor. El escáner incluye un detector de régimen (la \"sonrisa del dólar\") "
    "y una alerta para ese tipo de ruptura.",
    "El escáner aplica 9 de estos métodos. Se validó sin mirar al futuro, pero <b>todavía no se ha probado con datos "
    "reales</b>, porque el entorno de desarrollo no tenía acceso a FRED. Ese es el primer paso al instalarlo.",
])
story.append(PageBreak())

# ---------------- 1. Punto de partida ----------------
story += [P("1. El punto de partida: por qué es difícil", h1),
          P("Meese y Rogoff (1983) mostraron que los modelos basados en dinero, balanza comercial e ingreso no "
            "pronosticaban los tipos de cambio mejor que una caminata aleatoria fuera de muestra. Engel y West (2005) "
            "dieron una explicación: si los agentes descuentan mucho el futuro, el tipo de cambio <i>debe</i> "
            "comportarse casi como una caminata aleatoria aunque los fundamentos importen. Engel, Mark y West "
            "proponen otra vara: verificar si el tipo de cambio contiene información sobre los fundamentos futuros. "
            "Para horizontes de 2 a 4 años sí se encuentra cierto poder predictivo (Rogoff y Stavrakeva)."),
          P("<b>Implicación práctica:</b> el escáner apunta a horizontes de 1 a 6 meses y compara su acierto "
            "con un benchmark de momentum (signo del rendimiento de los últimos 3 meses). Si no lo supera, la señal "
            "no aporta valor.", callout)]

# ---------------- 2. Métodos ----------------
story += [P("2. Métodos con mejor evidencia", h1)]

methods = [
    ("2.1 Fundamentos de política monetaria: regla de Taylor y diferenciales",
     ["Molodtsova y Papell encontraron predictibilidad significativa fuera de muestra, a corto plazo, "
      "para 11 de 12 monedas frente al dólar usando los fundamentos de la regla de Taylor. La evidencia fue "
      "más fuerte que con los modelos de paridad de tasas, PPA o monetarios.",
      "La relación se rompió en 2008-2009, en el límite inferior de tasas. Ince, Molodtsova y Papell (2015) "
      "la reevaluaron hasta 2014, y las especificaciones más sólidas usan coeficientes heterogéneos.",
      "Según una nota de la Fed, el dólar se apreció entre 2.5% y 5% tras una sorpresa de 100 pb en las "
      "expectativas de política monetaria de EE. UU."],
     "Escáner: brecha de Taylor (tasa implícita menos Fed Funds), bono a 2 años, rendimiento real a 10 años y "
     "diferencial 10 años EE. UU. menos Alemania."),
    ("2.2 El ciclo de EE. UU. y la prima de riesgo del dólar",
     ["Lustig, Roussanov y Verdelhan (2014, JFE) muestran que el descuento forward promedio y el crecimiento "
      "de la producción industrial de EE. UU. anticipan hasta el 25% de la variación del rendimiento del dólar "
      "a un año. La prima es contracíclica y aumenta en las recesiones de EE. UU."],
     "Escáner: bloque de actividad (producción industrial, empleo, ventas, ingreso) y el eje de crecimiento "
     "del régimen."),
    ("2.3 Sorpresas macroeconómicas",
     ["Andersen, Bollerslev, Diebold y Vega (2003, AER): las sorpresas de los anuncios, es decir, el dato "
      "publicado menos lo esperado, mueven el dólar casi de inmediato. Las sorpresas negativas pesan más "
      "que las positivas.",
      "Un trabajo del Boston Fed atribuye a las sorpresas macro cerca de la mitad de la variación del "
      "componente de prima de riesgo de las divisas.",
      "Los índices de sorpresas predicen mejor la <i>dirección</i> que la magnitud. Un índice simple de "
      "actividad funciona casi igual de bien que el Citi Economic Surprise Index."],
     "Escáner: índice de sorpresas propio (10 series, dato vs. pronóstico ingenuo, decaimiento exponencial). "
     "Sin datos de consenso de analistas es una aproximación."),
    ("2.4 Nowcasting con modelos de factores dinámicos",
     ["Giannone, Reichlin y Small (2008) formalizaron el nowcasting: un modelo de factores con filtro de Kalman "
      "que maneja frecuencias mixtas y el \"borde irregular\" de las publicaciones. Cada dato nuevo se "
      "compara con su pronóstico, y esa diferencia (la \"noticia\") revisa la estimación. Es la base del "
      "Staff Nowcast de la Fed de Nueva York."],
     "Escáner: hoy usa promedios ponderados de z-scores, una versión simplificada. La hoja de ruta incluye "
     "un modelo de factores (statsmodels DynamicFactorMQ)."),
    ("2.5 Índices de incertidumbre y riesgo construidos con noticias",
     ["EPU (Baker, Bloom y Davis, QJE 2016) cuenta artículos de prensa sobre economía, incertidumbre y política. "
      "Está disponible a diario en FRED (USEPUINDXD).",
      "El Índice de Riesgo Geopolítico (Caldara e Iacoviello, AER 2022) muestra que un mayor riesgo geopolítico "
      "global viene acompañado de una apreciación del dólar.",
      "El Daily News Sentiment Index del SF Fed es un índice léxico basado en 24 periódicos que anticipa la "
      "confianza del consumidor."],
     "Escáner: EPU diario dentro del grupo de riesgo. GPR y el índice del SF Fed quedan como mejoras."),
    ("2.6 Sentimiento de noticias: diccionarios, FinBERT y LLMs",
     ["Un estudio reporta 88.2% de exactitud para FinBERT frente a 62.1% del diccionario Loughran-McDonald. En "
      "regresiones comparativas, FinBERT absorbe por completo al diccionario. Los diccionarios no entienden "
      "negaciones ni contexto, aunque son fáciles de interpretar.",
      "Lopez-Lira y Tang: los puntajes de ChatGPT sobre titulares predicen rendimientos al día siguiente; "
      "modelos más pequeños (GPT-1/2, BERT) no lo logran.",
      "En divisas, Filippou, Taylor y Wang (1.2 millones de artículos, 35 años, 48 monedas) encuentran "
      "<b>reversiones</b>: comprar las monedas con peor sentimiento en los medios y vender las de mejor "
      "sentimiento resulta rentable. Gholampour y van Wincoop (2019) muestran que el sentimiento en tuits "
      "anticipa la dirección del EUR/USD.",
      "El signo depende del par: buenas noticias de EE. UU. suben el USD y bajan el EUR/USD."],
     "Escáner: léxico direccional para el USD (inglés y español), con reglas para pares y negaciones y peso "
     "limitado (20%). Se recomienda pasar a un clasificador con modelo de lenguaje (sección 6)."),
    ("2.7 Comunicación de la Fed: halcón vs. paloma",
     ["\"Trillion Dollar Words\" (Shah, Paturi y Chava, ACL 2023) muestra que el sentimiento positivo/negativo "
      "no captura la postura monetaria, y que los modelos basados en reglas funcionan mal. RoBERTa-large "
      "entrenado con textos del FOMC obtiene los mejores resultados y está publicado como FOMC-RoBERTa."],
     "Escáner: canal separado de tono de la Fed (40% del puntaje de noticias). Por defecto usa léxico; "
     "FOMC-RoBERTa es opcional."),
    ("2.8 Aprendizaje supervisado sobre texto e indicadores",
     ["Kalamara et al. (Banco de Inglaterra; JAE 2022): el texto de prensa combinado con aprendizaje "
      "supervisado mejora los pronósticos de PIB, inflación y desempleo. Las mayores ganancias aparecen en "
      "periodos de estrés."],
     "Escáner: pesos adaptativos. Cada señal pondera según su correlación reciente (IC a 60 meses) con el "
     "dólar a 3 meses, medida sólo con datos pasados."),
    ("2.9 Regímenes: la sonrisa del dólar y su ruptura en 2025",
     ["La \"sonrisa\" (Stephen Jen): el dólar sube con aversión al riesgo global (refugio) y cuando EE. UU. "
      "crece más que el resto, y baja en el punto intermedio. J.P. Morgan habla ahora de una \"mueca\" "
      "(smirk), y otros gestores la siguen considerando válida.",
      "En abril de 2025 se revirtió de forma estadísticamente significativa la respuesta del dólar a la "
      "volatilidad (CEPR), y el dólar cayó aunque los diferenciales se movían a su favor (Brookings). "
      "Fue su peor primer semestre en décadas."],
     "Escáner: clasificador de régimen (riesgo vs. crecimiento) con una alerta de \"refugio roto\" cuando el riesgo "
     "sube y el dólar cae."),
]
for name, pts, applied in methods:
    block = [P(name, h2)] + bullets(pts) + [P(f"<b>→</b> {applied}", small), Spacer(1, 4)]
    story.append(KeepTogether(block))

# ---------------- 3. Ranking ----------------
story += [P("3. Comparación de métodos", h1)]
rows = [["Método", "Evidencia", "Horizonte útil", "Datos necesarios", "En el escáner"],
        ["Regla de Taylor / diferenciales", "Alta (con quiebres)", "1-12 meses", "FRED (gratis)", "Sí"],
        ["Ciclo EE. UU. (producción industrial)", "Alta", "3-12 meses", "FRED", "Sí"],
        ["Sorpresas macro", "Alta (dirección)", "Días-3 meses", "Ideal: consenso de analistas", "Sí (aprox.)"],
        ["Nowcasting de factores", "Alta para PIB", "Mes en curso", "FRED / ALFRED", "Simplificado"],
        ["Incertidumbre EPU / GPR", "Media-alta", "Semanas-meses", "FRED (EPU), web (GPR)", "EPU sí"],
        ["Sentimiento con LLM / FinBERT", "Alta en acciones, creciente en FX", "Días", "Feeds + modelo", "Léxico (mejora pendiente)"],
        ["Tono Fed halcón/paloma", "Alta", "Días-semanas", "Comunicados Fed", "Sí"],
        ["Sentimiento contrario (reversión)", "Media-alta en FX", "1-3 meses", "Muchas noticias históricas", "No"],
        ["Pesos supervisados (IC)", "Media", "Según la señal", "Historia de señales", "Sí (opcional)"],
        ["Régimen sonrisa del dólar", "Marco conceptual", "Contexto", "Riesgo + crecimiento", "Sí"]]
story.append(table(rows, [4.4 * cm, 3.2 * cm, 2.8 * cm, 3.4 * cm, 3.2 * cm]))

# ---------------- 4. Arquitectura ----------------
story += [P("4. Cómo quedó el escáner", h1),
          P("El puntaje final va de −100 (muy bajista para el USD) a +100 (muy alcista). Se compone así:")]
rows = [["Bloque", "Peso", "Contenido"],
        ["Adelantados", "40% del macro", "Bono 2 años, rendimiento real, diferencial EE. UU.-Alemania, brecha de Taylor, "
         "solicitudes de desempleo, permisos, pedidos de bienes de capital, horas trabajadas, confianza, "
         "condiciones financieras (NFCI), VIX, spread high yield, incertidumbre EPU"],
        ["Sorpresas", "20% del macro", "Nóminas, desempleo, solicitudes, producción, ventas, permisos, confianza, "
         "pedidos, CPI y PCE: dato vs. esperado"],
        ["Coincidentes", "25% del macro", "Nóminas, producción industrial, ventas minoristas, ingreso real"],
        ["Rezagados", "15% del macro", "Desempleo, inflación subyacente CPI y PCE, Fed Funds, crédito comercial"],
        ["Noticias", "20% del final", "Sesgo direccional de titulares RSS (60%) + tono de la Fed (40%)"],
        ["Contexto", "No pondera", "Régimen sonrisa del dólar, alerta de giro (adelantados vs. rezagados), "
         "tendencia técnica (medias de 50/200 días)"]]
story.append(table(rows, [3 * cm, 2.8 * cm, W - 5.8 * cm]))
story += [Spacer(1, 8), P("<b>Salvaguardas contra el sesgo de mirar al futuro:</b>", h2)]
story += bullets([
    "Cada serie se desplaza según su rezago de publicación (por ejemplo, el CPI de octubre se usa en noviembre).",
    "Los z-scores, el índice de sorpresas y los pesos adaptativos sólo usan información anterior a cada fecha. "
    "Una prueba automática verifica que agregar datos nuevos no cambia las señales pasadas.",
    "Los rendimientos del dólar se miden con precios de cierre de mes. El promedio mensual inflaba el acierto.",
    "Limitación pendiente: FRED entrega datos <i>revisados</i>. Para una validación estricta hay que usar las "
    "versiones originales de ALFRED.",
])

# ---------------- 5. Portafolio ----------------
story += [P("5. Aplicación a tu portafolio", h1),
          P("El módulo de portafolio estima cuánto sufre o se beneficia cada posición si el dólar se fortalece:")]
story += bullets([
    "<b>Beta empírica</b> (preferida): regresión de los rendimientos mensuales de la acción contra el S&amp;P 500 "
    "y el índice del dólar, con 5 años de datos (requiere yfinance).",
    "<b>Heurística</b>: por sector y exposición internacional de las ventas. Las multinacionales, las materias "
    "primas, el oro y los mercados emergentes suelen perder con un dólar fuerte. Las empresas domésticas, los "
    "bancos regionales y los servicios públicos tienden a ser más resistentes.",
    "<b>Efecto cambiario para inversionistas en Latinoamérica:</b> las posiciones en un bróker de acciones "
    "estadounidenses están en USD. Un dólar fuerte frente a la moneda local aumenta su valor en moneda local y "
    "compensa en parte la presión sobre las acciones.",
])
story.append(P("Para analizar tu portafolio real, carga tus posiciones (ticker y valor) en la pestaña "
               "<b>Mi portafolio</b> o en <i>mi_portafolio.csv</i>.", callout))

# ---------------- 6. Hoja de ruta ----------------
story += [P("6. Hoja de ruta recomendada", h1)]
story += bullets([
    "<b>Validar con datos reales</b> (prioridad 1): ejecutar <i>python report.py --csv salida</i> con tu clave de FRED "
    "y revisar si el puntaje supera al benchmark de momentum a 3 y 6 meses.",
    "<b>Clasificador de noticias con LLM</b>: reemplazar el léxico por un modelo de lenguaje que etiquete cada "
    "titular como alcista, bajista o neutral para el USD, con justificación. Es lo que respalda la evidencia más reciente.",
    "<b>Sentimiento contrario</b>: probar si los extremos del puntaje de noticias anticipan reversiones a 1-3 meses, "
    "como en Filippou, Taylor y Wang.",
    "<b>Sorpresas reales</b>: incorporar el consenso de analistas mediante un calendario económico, para "
    "reemplazar el pronóstico ingenuo.",
    "<b>Fundamentos relativos</b>: agregar las tasas y la actividad de la eurozona, Japón y el Reino Unido, "
    "que pesan cerca del 83% del DXY, para construir diferenciales de Taylor completos.",
    "<b>Posicionamiento</b>: el reporte COT de la CFTC sobre especuladores en el dólar, como filtro de "
    "posiciones extremas.",
    "<b>Nowcasting de factores</b> y <b>datos en tiempo real (ALFRED)</b> para una prueba histórica rigurosa.",
])
story.append(P("Este informe es material de investigación y no constituye una recomendación de inversión.", small))

# ---------------- Referencias ----------------
story += [PageBreak(), P("Referencias", h1)]
refs = [
    "Andersen, T., Bollerslev, T., Diebold, F. y Vega, C. (2003). Micro Effects of Macro Announcements: Real-Time Price "
    "Discovery in Foreign Exchange. <i>American Economic Review</i>. nber.org/papers/w8959",
    "Baker, S., Bloom, N. y Davis, S. (2016). Measuring Economic Policy Uncertainty. <i>QJE</i> 131(4). nber.org/papers/w21633 "
    "· Serie diaria: fred.stlouisfed.org/series/USEPUINDXD",
    "Bok, B., Caratelli, D., Giannone, D., Sbordone, A. y Tambalotti, A. (2017). Macroeconomic Nowcasting and Forecasting "
    "with Big Data. NY Fed Staff Report 830.",
    "Buckman, S., Shapiro, A., Sudhof, M. y Wilson, D. Daily News Sentiment Index. frbsf.org/research-and-insights/"
    "data-and-indicators/daily-news-sentiment-index/",
    "Caldara, D. e Iacoviello, M. (2022). Measuring Geopolitical Risk. <i>American Economic Review</i>. "
    "aeaweb.org/doi/10.1257/aer.20191823",
    "CEPR VoxEU. Dollar dominance and the Trump administration. cepr.org/voxeu/columns/dollar-dominance-and-trump-administration",
    "Brookings. Worrying signs for the US dollar. brookings.edu/articles/worrying-signs-for-the-us-dollar",
    "Engel, C. y West, K. (2005). Exchange Rates and Fundamentals. <i>Journal of Political Economy</i>.",
    "Filippou, I., Taylor, M. y Wang, G. Media Sentiment and Currency Reversals. <i>JFQA</i>. CEPR DP16049.",
    "Giannone, D., Reichlin, L. y Small, D. (2008). Nowcasting: The real-time informational content of macroeconomic "
    "data. <i>Journal of Monetary Economics</i>.",
    "Ince, O., Molodtsova, T. y Papell, D. (2015). Taylor Rule Deviations and Out-of-Sample Exchange Rate Predictability.",
    "J.P. Morgan Asset Management. PM Perspectives: The evolution of the dollar smile.",
    "Kalamara, E., Turrell, A., Redl, C., Kapetanios, G. y Kapadia, S. (2022). Making text count: economic forecasting "
    "using newspaper text. <i>Journal of Applied Econometrics</i> 37(5). BoE Staff WP 865.",
    "Lopez-Lira, A. y Tang, Y. Can ChatGPT Forecast Stock Price Movements? arxiv.org/abs/2304.07619",
    "Lustig, H., Roussanov, N. y Verdelhan, A. (2014). Countercyclical Currency Risk Premia. <i>JFE</i> 111(3). "
    "nber.org/papers/w16427",
    "Meese, R. y Rogoff, K. (1983). Empirical exchange rate models of the seventies. <i>JIE</i>.",
    "Molodtsova, T. y Papell, D. Out-of-Sample Exchange Rate Predictability with Taylor Rule Fundamentals. "
    "uh.edu/~dpapell/Taylor Rule Fundamentals.pdf · Fed IFDP 963.",
    "Federal Reserve (2017). The Sensitivity of the US Dollar Exchange Rate to Changes in Monetary Policy Expectations. "
    "IFDP Notes.",
    "Shah, A., Paturi, S. y Chava, S. (2023). Trillion Dollar Words: A New Financial Dataset, Task & Market Analysis. "
    "ACL 2023. arxiv.org/abs/2305.07972 · huggingface.co/gtfintechlab/FOMC-RoBERTa",
    "Schroders. The dollar smile theory: is it still valid in the new market regime?",
    "Estudios comparativos de FinBERT vs. Loughran-McDonald: arxiv.org/abs/2412.19245; Bank of England (2025), "
    "EcoFinBench.",
]
for i, r in enumerate(refs, 1):
    story.append(Paragraph(r.replace("&", "&amp;").replace("&amp;amp;", "&amp;"), ParagraphStyle(
        "ref", parent=small, leftIndent=16, firstLineIndent=-16, spaceAfter=4, textColor=INK)))

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "Informe_investigacion_dolar.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                            bottomMargin=2 * cm, title="Métodos para anticipar la tendencia del dólar",
                            author="Escáner DXY")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(out)
