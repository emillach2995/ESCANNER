"""Datos SIMULADOS para probar la herramienta sin conexión ni API key.

Los números no son reales: un factor latente de "ciclo" mueve a los indicadores
(adelantados antes, rezagados después) y al dólar con algo de ruido.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .indicators import INDICATORS, TARGET_ID

BASE_LEVELS = {
    "DGS2": 2.5, "DFII10": 0.8, "GS10": 3.0, "IRLTLT01DEM156N": 1.5, "ICSA": 230_000,
    "UMCSENT": 80, "PERMIT": 1400, "NEWORDER": 70_000, "AWHMAN": 41, "NFCI": -0.3,
    "VIXCLS": 18, "BAMLH0A0HYM2": 4.0, "PAYEMS": 140_000, "INDPRO": 100, "RSAFS": 500_000,
    "W875RX1": 14_000, "UNRATE": 5.0, "CPILFESL": 250, "PCEPILFE": 110, "FEDFUNDS": 2.0,
    "BUSLOANS": 2300, "USEPUINDXD": 130,
}
# Desfase (meses) respecto al factor de ciclo: negativo = se adelanta.
LAGS = {"adelantado": -3, "coincidente": 0, "rezagado": 4}


def generate(seed: int = 7, start: str = "2004-01-01", end: str | None = None) -> dict[str, pd.Series]:
    rng = np.random.default_rng(seed)
    end = end or pd.Timestamp.today().normalize()
    months = pd.date_range(start, end, freq="ME")
    n = len(months) + 12
    # Ciclo: AR(1) suavizado + componente sinusoidal de ~5 años.
    eps = rng.normal(0, 1, n)
    f = np.zeros(n)
    for t in range(1, n):
        f[t] = 0.92 * f[t - 1] + 0.35 * eps[t]
    f += 0.8 * np.sin(np.arange(n) * 2 * np.pi / 60)

    out: dict[str, pd.Series] = {}
    by_id = {i.id: i for i in INDICATORS}

    def series_for(sid, category, direction, scale_pct=0.02, absolute=None):
        lag = LAGS[category]
        idx = np.arange(len(months)) + 6 - lag  # offset dentro de f
        sig = f[np.clip(idx, 0, n - 1)] * direction + rng.normal(0, 0.4, len(months))
        base = BASE_LEVELS.get(sid, 100)
        x = np.cumsum(sig)
        t = np.arange(len(x))
        x = x - np.polyval(np.polyfit(t, x, 1), t)  # sin tendencia, para niveles verosímiles
        if absolute is not None:
            vals = base + absolute * x / 6
        else:
            vals = base * np.exp(x * scale_pct / 3)
        return pd.Series(vals, index=months, name=sid)

    for ind in INDICATORS:
        if ind.derived:
            continue
        ids = ind.components or (ind.id,)
        for k, sid in enumerate(ids):
            is_rate = ind.transform == "diff"
            direction = ind.direction if k == 0 else -ind.direction * 0.3
            out[sid] = series_for(sid, ind.category, direction,
                                  absolute=(0.15 if is_rate else None))
    # Inflación: nivel de precios con tendencia + aceleraciones según el ciclo.
    for sid in ("CPILFESL", "PCEPILFE"):
        infl = 0.0022 + 0.0012 * np.convolve(np.r_[np.zeros(4), f[:len(months) + 2]], np.ones(6) / 6, "same")[:len(months)]
        out[sid] = pd.Series(BASE_LEVELS[sid] * np.exp(np.cumsum(infl)), index=months, name=sid)

    # Tasa natural de desempleo (CBO), trimestral y casi constante.
    q = pd.date_range(start, end, freq="QE")
    out["NROU"] = pd.Series(np.linspace(4.9, 4.3, len(q)), index=q, name="NROU")

    # Dólar diario: sigue al ciclo con 2 meses de retraso.
    days = pd.bdate_range(months[0], end)
    m_idx = np.searchsorted(months, days)
    drift = f[np.clip(m_idx + 4, 0, n - 1)] * 0.0005
    x = np.cumsum(drift + rng.normal(0, 0.003, len(days)))
    t = np.arange(len(x))
    x = x - np.polyval(np.polyfit(t, x, 1), t)
    dollar = 115 * np.exp(x)
    out[TARGET_ID] = pd.Series(dollar, index=days, name=TARGET_ID)
    return out


DEMO_HEADLINES = [
    "Dollar rises as Fed officials signal higher for longer rates",
    "EUR/USD falls toward 1.05 after hotter-than-expected US CPI",
    "Treasury yields jump on strong jobs report",
    "Gold slips as dollar firms ahead of FOMC minutes",
    "USD/JPY climbs to fresh highs on hawkish Powell remarks",
    "Dollar slips after weaker-than-expected retail sales",
    "Jobless claims rise more than forecast",
    "El dólar se fortalece ante la aversión al riesgo global",
    "GBP/USD rallies as Bank of England holds rates",
    "Fed's Waller says no rate cut likely in December",
]


def demo_headlines() -> list[dict]:
    now = datetime.now(timezone.utc)
    return [{"title": t, "summary": "", "source": "Demo", "published": now - timedelta(hours=7 * i),
             "link": None} for i, t in enumerate(DEMO_HEADLINES)]
