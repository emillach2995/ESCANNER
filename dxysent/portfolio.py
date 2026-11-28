"""Cruza la señal del dólar con un portafolio de acciones/ETF de EE. UU.

Dos formas de medir la sensibilidad de cada posición al dólar:
1. EMPÍRICA (preferida): beta de los rendimientos mensuales de la acción frente al
   índice del dólar, controlando por el mercado (S&P 500), con ~5 años de datos.
   Requiere `pip install yfinance` y conexión a Yahoo Finance.
2. HEURÍSTICA: según sector y exposición internacional de las ventas. Un dólar fuerte
   reduce el valor en USD de las ventas en el extranjero y abarata las materias primas.

Beta < 0  => la posición tiende a sufrir cuando el dólar sube.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Sensibilidad base por sector a un dólar FUERTE (−1 muy perjudicado, +1 beneficiado).
SECTOR_SENS = {
    "tecnologia": -0.5, "semiconductores": -0.6, "materiales": -0.8, "mineria": -0.9, "oro": -0.9,
    "energia": -0.5, "industriales": -0.35, "consumo basico": -0.4, "consumo discrecional": -0.2,
    "salud": -0.2, "comunicaciones": -0.25, "financiero": 0.15, "bancos regionales": 0.25,
    "inmobiliario": 0.05, "servicios publicos": 0.25, "etf sp500": -0.3, "etf nasdaq": -0.45,
    "etf internacional": -1.0, "etf emergentes": -1.1, "etf bonos tesoro": 0.2, "cripto": -0.4,
    "latam": -1.0, "restaurantes": -0.1, "china adr": -1.0, "etf nasdaq 3x": -1.35, "autos ev": -0.2,
    "biotecnologia": -0.1, "generacion electrica": 0.2, "otro": -0.2,
}
INTL_ADJ = {"alta": -0.3, "media": 0.0, "baja": 0.25}

# Clasificación orientativa de tickers comunes. Verifica la exposición internacional
# en el reporte anual (10-K) de cada empresa; puedes sobrescribirla en tu CSV.
KNOWN = {
    "AAPL": ("tecnologia", "alta"), "MSFT": ("tecnologia", "alta"), "NVDA": ("semiconductores", "alta"),
    "AMD": ("semiconductores", "alta"), "INTC": ("semiconductores", "alta"), "AVGO": ("semiconductores", "alta"),
    "TSM": ("semiconductores", "alta"), "GOOGL": ("comunicaciones", "alta"), "GOOG": ("comunicaciones", "alta"),
    "META": ("comunicaciones", "alta"), "NFLX": ("comunicaciones", "alta"), "AMZN": ("consumo discrecional", "media"),
    "TSLA": ("consumo discrecional", "alta"), "NKE": ("consumo discrecional", "alta"), "MCD": ("consumo discrecional", "alta"),
    "SBUX": ("consumo discrecional", "media"), "HD": ("consumo discrecional", "baja"), "WMT": ("consumo basico", "baja"),
    "COST": ("consumo basico", "media"), "KO": ("consumo basico", "alta"), "PEP": ("consumo basico", "media"),
    "PG": ("consumo basico", "alta"), "JNJ": ("salud", "media"), "PFE": ("salud", "media"), "LLY": ("salud", "media"),
    "UNH": ("salud", "baja"), "JPM": ("financiero", "media"), "BAC": ("financiero", "baja"), "WFC": ("financiero", "baja"),
    "V": ("financiero", "alta"), "MA": ("financiero", "alta"), "BRK.B": ("financiero", "baja"), "XOM": ("energia", "alta"),
    "CVX": ("energia", "media"), "BA": ("industriales", "alta"), "CAT": ("industriales", "alta"), "DIS": ("comunicaciones", "media"),
    "PLTR": ("tecnologia", "media"), "COIN": ("cripto", "media"), "MSTR": ("cripto", "baja"), "UBER": ("tecnologia", "media"),
    "SPY": ("etf sp500", "media"), "VOO": ("etf sp500", "media"), "IVV": ("etf sp500", "media"), "QQQ": ("etf nasdaq", "alta"),
    "VTI": ("etf sp500", "media"), "EEM": ("etf emergentes", "alta"), "VWO": ("etf emergentes", "alta"),
    "EFA": ("etf internacional", "alta"), "VEA": ("etf internacional", "alta"), "GLD": ("oro", "alta"), "IAU": ("oro", "alta"),
    "TLT": ("etf bonos tesoro", "baja"), "SHY": ("etf bonos tesoro", "baja"), "MELI": ("latam", "alta"),
    "NU": ("latam", "alta"),
 "EWZ": ("latam", "alta"), "EWW": ("latam", "alta"), "AMX": ("latam", "alta"),
}


def load_portfolio(path_or_df) -> pd.DataFrame:
    """CSV con columnas: ticker, valor (USD) [opcionales: sector, exposicion_internacional]."""
    df = pd.read_csv(path_or_df) if not isinstance(path_or_df, pd.DataFrame) else path_or_df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    df["ticker"] = df["ticker"].astype(str).str.upper().str.strip()
    if "valor" not in df:
        df["valor"] = 1.0
    for col in ("sector", "exposicion_internacional"):
        if col not in df:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str)
    for i, row in df.iterrows():
        sec, intl = KNOWN.get(row["ticker"], ("otro", "media"))
        if not row["sector"].strip():
            df.at[i, "sector"] = sec
        if not row["exposicion_internacional"].strip():
            df.at[i, "exposicion_internacional"] = intl
    df["peso"] = df["valor"] / df["valor"].sum()
    return df


def heuristic_sensitivity(sector: str, intl: str) -> float:
    base = SECTOR_SENS.get(str(sector).lower().strip(), SECTOR_SENS["otro"])
    return float(np.clip(base + INTL_ADJ.get(str(intl).lower().strip(), 0.0), -1.5, 1.5))


def empirical_betas(tickers: list[str], dollar: pd.Series, years: int = 5) -> pd.Series:
    """Beta al dólar controlando por el mercado. Requiere yfinance (opcional)."""
    try:
        import yfinance as yf
    except ImportError:
        return pd.Series(dtype=float)
    start = (pd.Timestamp.today() - pd.DateOffset(years=years, months=1)).strftime("%Y-%m-%d")
    try:
        px = yf.download(list(set(tickers) | {"SPY"}), start=start, interval="1mo",
                         auto_adjust=True, progress=False)["Close"]
    except Exception:
        return pd.Series(dtype=float)
    if isinstance(px, pd.Series):
        px = px.to_frame()
    rets = px.resample("ME").last().pct_change(fill_method=None)
    usd = dollar.resample("ME").last().pct_change(fill_method=None).rename("USD")
    out = {}
    for t in tickers:
        if t not in rets:
            continue
        df = pd.concat([rets[t], rets["SPY"], usd], axis=1).dropna()
        if len(df) < 24:
            continue
        X = np.column_stack([np.ones(len(df)), df.iloc[:, 1], df["USD"]])
        if t == "SPY":
            X = X[:, [0, 2]]
        coef, *_ = np.linalg.lstsq(X, df.iloc[:, 0].values, rcond=None)
        out[t] = coef[-1]
    return pd.Series(out, name="beta_usd")


def analyze_portfolio(port: pd.DataFrame, dollar_score: float, dollar: pd.Series | None = None,
                      use_prices: bool = True) -> tuple[pd.DataFrame, dict]:
    """Devuelve tabla por posición y resumen.

    impacto = sensibilidad × (puntaje del dólar / 100). Positivo = viento a favor.
    """
    df = port.copy()
    df["sens_heuristica"] = [heuristic_sensitivity(s, i) for s, i in zip(df["sector"], df["exposicion_internacional"])]
    df["beta_usd"] = np.nan
    if use_prices and dollar is not None:
        betas = empirical_betas(df["ticker"].tolist(), dollar)
        df["beta_usd"] = df["ticker"].map(betas)
    # Una beta de −1 (cae 1% si el dólar sube 1%) equivale aprox. a la sensibilidad −1.
    df["sensibilidad"] = df["beta_usd"].clip(-2, 2).fillna(df["sens_heuristica"])
    df["fuente"] = np.where(df["beta_usd"].notna(), "beta empírica", "sector/exposición")
    sig = 0.0 if dollar_score is None or np.isnan(dollar_score) else dollar_score / 100
    df["impacto"] = df["sensibilidad"] * sig
    df["lectura"] = np.select(
        [df["impacto"] > 0.1, df["impacto"] < -0.1], ["viento a favor", "viento en contra"], "neutral")
    port_sens = float((df["sensibilidad"] * df["peso"]).sum())
    summary = {
        "sensibilidad_portafolio": port_sens,
        "impacto_portafolio": port_sens * sig,
        "en_contra": df.loc[df["lectura"] == "viento en contra", "ticker"].tolist(),
        "a_favor": df.loc[df["lectura"] == "viento a favor", "ticker"].tolist(),
        "peso_sensible": float(df.loc[df["sensibilidad"] < -0.4, "peso"].sum()),
    }
    return df.sort_values("impacto"), summary


def narrative(summary: dict, dollar_score: float) -> list[str]:
    lines = []
    d = "fortalecimiento" if dollar_score > 20 else ("debilitamiento" if dollar_score < -20 else "neutralidad")
    lines.append(f"El escáner indica {d} del dólar (puntaje {dollar_score:+.0f}).")
    s = summary["sensibilidad_portafolio"]
    lines.append(f"Sensibilidad ponderada del portafolio a un dólar fuerte: {s:+.2f} "
                 f"({'se perjudica' if s < -0.15 else 'se beneficia' if s > 0.15 else 'poco sensible'}).")
    lines.append(f"{summary['peso_sensible']:.0%} del portafolio está en posiciones muy sensibles a un dólar fuerte "
                 "(multinacionales, materias primas, emergentes).")
    lines.append("Si inviertes desde Latinoamérica, recuerda el efecto cambiario: tus posiciones están en USD, así que "
                 "un dólar fuerte frente a tu moneda local aumenta su valor en moneda local, lo que compensa en parte "
                 "el impacto sobre las acciones.")
    return lines


# ---------------- Exposición a factores macro que sigue el escáner ----------------
# Cómo reacciona cada tipo de posición cuando el factor SUBE (−1 sufre, +1 se beneficia):
#   tasas        -> suben los rendimientos de EE. UU. (bono a 2 años, rendimiento real, regla de Taylor)
#   consumo_eeuu -> el consumidor de EE. UU. se fortalece (ventas, confianza, ingreso, desempleo bajo)
#   riesgo       -> sube la aversión al riesgo (VIX, spreads, condiciones financieras, EPU)
FACTOR_PROFILE = {
    "restaurantes":         {"tasas": -0.3, "consumo_eeuu": 0.9, "riesgo": -0.4},
    "consumo discrecional": {"tasas": -0.3, "consumo_eeuu": 0.8, "riesgo": -0.5},
    "consumo basico":       {"tasas": -0.2, "consumo_eeuu": 0.2, "riesgo": 0.2},
    "comunicaciones":       {"tasas": -0.4, "consumo_eeuu": 0.3, "riesgo": -0.7},
    "tecnologia":           {"tasas": -0.5, "consumo_eeuu": 0.1, "riesgo": -0.8},
    "semiconductores":      {"tasas": -0.5, "consumo_eeuu": 0.1, "riesgo": -1.0},
    "etf nasdaq 3x":        {"tasas": -1.5, "consumo_eeuu": 0.3, "riesgo": -1.5},
    "autos ev":             {"tasas": -0.7, "consumo_eeuu": 0.6, "riesgo": -1.0},
    "biotecnologia":        {"tasas": -0.7, "consumo_eeuu": 0.0, "riesgo": -0.7},
    "inmobiliario":         {"tasas": -0.8, "consumo_eeuu": 0.3, "riesgo": -0.2},
    "generacion electrica": {"tasas": -0.3, "consumo_eeuu": 0.1, "riesgo": -0.5},
    "china adr":            {"tasas": -0.2, "consumo_eeuu": 0.0, "riesgo": -0.7},
}
DEFAULT_PROFILE = {"tasas": -0.3, "consumo_eeuu": 0.3, "riesgo": -0.5}
# Empresas que aún no tienen utilidades sostenidas o salieron a bolsa recientemente: su valor
# depende más de flujos lejanos (más sensibles a tasas) y del apetito por riesgo.
# Se marca por posición con la columna opcional `larga_duracion` (si/no) del CSV.
LONG_DURATION: set[str] = set()

FACTOR_NAMES = {"dolar": "Dólar fuerte", "tasas": "Tasas al alza", "consumo_eeuu": "Consumidor de EE. UU. fuerte",
                "riesgo": "Aversión al riesgo"}


def factor_exposures(port: pd.DataFrame) -> pd.DataFrame:
    """Exposición de cada posición a los 4 factores (heurística orientativa)."""
    rows = []
    for _, r in port.iterrows():
        prof = dict(FACTOR_PROFILE.get(str(r["sector"]).lower(), DEFAULT_PROFILE))
        if r["ticker"] in LONG_DURATION or str(r.get("larga_duracion", "")).strip().lower() in ("si", "sí", "1", "true"):
            prof["tasas"] -= 0.4
            prof["riesgo"] -= 0.4
        dol = r["sensibilidad"] if "sensibilidad" in r else heuristic_sensitivity(r["sector"], r["exposicion_internacional"])
        rows.append({"ticker": r["ticker"], "peso": r["peso"], "dolar": dol, **prof})
    return pd.DataFrame(rows)


def scanner_factor_readings(res: dict, regime: dict, dollar_score: float) -> dict:
    """Lectura actual de cada factor según el escáner, en z (positivo = el factor sube)."""
    sig = res["signals"]

    def avg(ids, flip=()):
        vals = []
        for i in ids:
            if i in sig and sig[i].notna().any():
                v = sig[i].dropna().iloc[-1]
                vals.append(-v if i in flip else v)
        return float(np.mean(vals)) if vals else np.nan

    # Las señales ya tienen el signo "bueno para el USD"; para tasas coincide con "tasas suben".
    tasas = avg(["DGS2", "DFII10", "TAYLOR_GAP"])
    consumo = avg(["RSAFS", "UMCSENT", "W875RX1", "ICSA", "PAYEMS"])
    riesgo = regime.get("risk", np.nan) if regime else np.nan
    return {"dolar": dollar_score / 100 * 2 if dollar_score == dollar_score else np.nan,
            "tasas": tasas, "consumo_eeuu": consumo, "riesgo": riesgo}


def factor_summary(expo: pd.DataFrame, readings: dict | None = None) -> pd.DataFrame:
    rows = []
    for f, name in FACTOR_NAMES.items():
        e = float((expo[f] * expo["peso"]).sum())
        c = expo[f] * expo["peso"]
        top = expo.assign(c=c.abs()).sort_values("c", ascending=False).head(3)["ticker"].tolist()
        row = {"Factor": name, "Exposición del portafolio": e, "Más expuestas": ", ".join(top)}
        if readings is not None:
            z = readings.get(f, np.nan)
            row["Lectura del escáner (z)"] = z
            row["Efecto estimado"] = e * z if z == z else np.nan
        rows.append(row)
    return pd.DataFrame(rows)
