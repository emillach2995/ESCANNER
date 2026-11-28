"""Catálogo de indicadores y cómo influye cada uno en el dólar.

Cada indicador tiene:
- category: "adelantado", "coincidente" o "rezagado".
- direction: +1 si una SUBIDA del indicador suele fortalecer al USD; -1 si lo debilita.
- transform: cómo se convierte la serie en una señal de "momentum":
    "diff"       -> cambio absoluto en `window` meses (tasas, spreads, índices)
    "pct"        -> cambio % en `window` meses (niveles como ventas, permisos)
    "yoy_diff"   -> cambio en `window` meses de la tasa anual (inflación)
    "level"      -> nivel (promedio mensual), normalizado contra su propia historia
- group: "tasas", "actividad", "inflacion" o "riesgo" (se usa para el régimen).
- release_lag: meses de rezago de publicación (evita usar datos que aún no existían
  en la prueba histórica).
- components: si se define, el indicador es la resta components[0] - components[1].
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Indicator:
    id: str
    name: str
    category: str
    direction: int
    transform: str
    window: int
    release_lag: int
    why: str
    group: str = "actividad"
    components: tuple[str, str] | None = None
    derived: str | None = None   # "taylor" = brecha de la regla de Taylor


# Serie objetivo. El DXY de ICE no está en FRED; el índice amplio de la Fed
# (DTWEXBGS) tiene una correlación muy alta con él y es diario.
TARGET_ID = "DTWEXBGS"
TARGET_NAME = "Índice del dólar amplio (Fed, proxy del DXY)"

INDICATORS: list[Indicator] = [
    # ---------------- ADELANTADOS ----------------
    Indicator("DGS2", "Bono del Tesoro a 2 años", "adelantado", +1, "diff", 3, 0,
              "Descuenta la trayectoria esperada de la Fed: si sube, el mercado espera tasas más altas.", group="tasas"),
    Indicator("DFII10", "Rendimiento real a 10 años (TIPS)", "adelantado", +1, "diff", 3, 0,
              "Rendimientos reales más altos atraen capital hacia activos en USD.", group="tasas"),
    Indicator("US_DE_10Y", "Diferencial 10 años EE. UU. − Alemania", "adelantado", +1, "diff", 3, 1,
              "Un diferencial más amplio a favor de EE. UU. favorece al USD frente al EUR (≈58% del DXY).", group="tasas",
              components=("GS10", "IRLTLT01DEM156N")),
    Indicator("ICSA", "Solicitudes iniciales de desempleo", "adelantado", -1, "pct", 3, 0,
              "Su aumento anticipa un mercado laboral más débil y recortes de la Fed."),
    Indicator("UMCSENT", "Confianza del consumidor (U. Michigan)", "adelantado", +1, "diff", 3, 1,
              "Una mejor confianza anticipa consumo y crecimiento."),
    Indicator("PERMIT", "Permisos de construcción", "adelantado", +1, "pct", 3, 1,
              "Clásico indicador adelantado del ciclo inmobiliario y económico."),
    Indicator("NEWORDER", "Pedidos de bienes de capital (sin defensa ni aviones)", "adelantado", +1, "pct", 3, 1,
              "Anticipa la inversión empresarial."),
    Indicator("AWHMAN", "Horas semanales promedio en manufactura", "adelantado", +1, "diff", 3, 1,
              "Las empresas ajustan horas antes que la plantilla."),
    Indicator("TAYLOR_GAP", "Brecha regla de Taylor (tasa implícita − Fed Funds)", "adelantado", +1, "level", 0, 1,
              "Si la regla de Taylor pide tasas más altas que las actuales, la Fed va 'detrás de la curva' "
              "y el mercado anticipa alzas (Molodtsova y Papell).", group="tasas", derived="taylor"),
    Indicator("USEPUINDXD", "Incertidumbre de política económica (EPU, basado en noticias)", "adelantado", +1, "level", 0, 0,
              "Índice construido a partir de la prensa (Baker, Bloom y Davis): los picos de incertidumbre "
              "suelen generar demanda de USD como refugio.", group="riesgo"),
    Indicator("NFCI", "Condiciones financieras (Chicago Fed)", "adelantado", +1, "diff", 3, 0,
              "Si las condiciones se endurecen (sube), hay aversión al riesgo y demanda de USD como refugio.", group="riesgo"),
    Indicator("VIXCLS", "Volatilidad VIX", "adelantado", +1, "diff", 1, 0,
              "Si sube el miedo, el USD suele actuar como refugio.", group="riesgo"),
    Indicator("BAMLH0A0HYM2", "Spread de bonos high yield", "adelantado", +1, "diff", 3, 0,
              "Spreads más amplios = estrés crediticio = demanda de USD.", group="riesgo"),
    # ---------------- COINCIDENTES ----------------
    Indicator("PAYEMS", "Nóminas no agrícolas", "coincidente", +1, "pct", 3, 1,
              "Empleo fuerte = economía sólida y Fed menos dispuesta a recortar."),
    Indicator("INDPRO", "Producción industrial", "coincidente", +1, "pct", 3, 1,
              "Mide la actividad real actual."),
    Indicator("RSAFS", "Ventas minoristas", "coincidente", +1, "pct", 3, 1,
              "El consumo es ≈70% del PIB de EE. UU."),
    Indicator("W875RX1", "Ingreso personal real sin transferencias", "coincidente", +1, "pct", 3, 1,
              "Componente del índice coincidente del NBER."),
    # ---------------- REZAGADOS ----------------
    Indicator("UNRATE", "Tasa de desempleo", "rezagado", -1, "diff", 3, 1,
              "Confirma el ciclo laboral; si sube, presiona a la Fed a relajar.", group="actividad"),
    Indicator("CPILFESL", "Inflación subyacente (CPI core)", "rezagado", +1, "yoy_diff", 3, 1,
              "Inflación al alza = Fed más restrictiva = USD más fuerte.", group="inflacion"),
    Indicator("PCEPILFE", "Inflación PCE subyacente", "rezagado", +1, "yoy_diff", 3, 1,
              "La medida de inflación preferida por la Fed.", group="inflacion"),
    Indicator("FEDFUNDS", "Tasa de fondos federales", "rezagado", +1, "diff", 6, 0,
              "Confirma la dirección de la política monetaria.", group="tasas"),
    Indicator("BUSLOANS", "Préstamos comerciales e industriales", "rezagado", +1, "pct", 6, 1,
              "El crédito reacciona tarde al ciclo.", group="actividad"),
]

# Series cuyo dato publicado se compara con lo "esperado" para el índice de sorpresas
# (id, dirección para el USD, transformación del dato mensual).
SURPRISE_SERIES = [
    ("PAYEMS", +1, "pct"), ("UNRATE", -1, "diff"), ("ICSA", -1, "pct"), ("INDPRO", +1, "pct"),
    ("RSAFS", +1, "pct"), ("PERMIT", +1, "pct"), ("UMCSENT", +1, "diff"), ("NEWORDER", +1, "pct"),
    ("CPILFESL", +1, "pct"), ("PCEPILFE", +1, "pct"),
]

CATEGORY_WEIGHTS = {"adelantado": 0.40, "sorpresas": 0.20, "coincidente": 0.25, "rezagado": 0.15}
CATEGORIES = list(CATEGORY_WEIGHTS)


def fred_ids() -> list[str]:
    """Todas las series de FRED que hay que descargar (incluye componentes y objetivo)."""
    ids = {TARGET_ID}
    for ind in INDICATORS:
        if ind.derived == "taylor":
            ids.update({"PCEPILFE", "UNRATE", "NROU", "FEDFUNDS"})
        else:
            ids.update(ind.components or (ind.id,))
    return sorted(ids)
