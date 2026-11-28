"""Convierte las series macro en señales normalizadas y un puntaje compuesto para el USD.

Metodología (todo en frecuencia mensual, sin mirar al futuro):
1. Cada serie se lleva a fin de mes y se desplaza su rezago de publicación.
2. Momentum (cambio, cambio %, cambio de la inflación anual) o nivel.
3. z-score MÓVIL (10 años, mínimo 3) y dirección del efecto sobre el USD, recorte ±3.
4. Índice de sorpresas: dato publicado vs. lo esperado por un pronóstico ingenuo
   (al estilo del Citi Economic Surprise Index, con decaimiento exponencial).
5. Promedio por categoría y ponderación entre categorías (fija) o pesos
   ADAPTATIVOS según el poder predictivo reciente de cada señal (IC).
6. Escala −100 (muy bajista USD) a +100 (muy alcista USD).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .indicators import CATEGORY_WEIGHTS, INDICATORS, SURPRISE_SERIES, TARGET_ID, Indicator

Z_WINDOW = 120
Z_MIN = 36
SCORE_SCALE = 1.0          # z compuesto de ±1 ≈ ±76 puntos
SURPRISE_HALFLIFE = 2.0    # meses
IC_WINDOW = 60             # meses usados para estimar el poder predictivo
IC_HORIZON = 3             # meses hacia adelante

BY_ID = {i.id: i for i in INDICATORS}


# ---------------- utilidades ----------------

def to_monthly(s: pd.Series) -> pd.Series:
    return s.resample("ME").mean().dropna()


def month_end(s: pd.Series) -> pd.Series:
    """Precio de cierre de mes (para rendimientos; el promedio mensual crearía
    autocorrelación artificial y una prueba histórica demasiado optimista)."""
    return s.resample("ME").last().dropna()


def spearman(a: pd.Series, b: pd.Series) -> float:
    """Correlación de rangos sin depender de scipy."""
    df = pd.concat([a, b], axis=1).dropna()
    if len(df) < 6:
        return np.nan
    return df.iloc[:, 0].rank().corr(df.iloc[:, 1].rank())


def rolling_z(x: pd.Series, window: int = Z_WINDOW, min_periods: int = Z_MIN) -> pd.Series:
    mean = x.rolling(window, min_periods=min_periods).mean()
    std = x.rolling(window, min_periods=min_periods).std()
    return (x - mean) / std.replace(0, np.nan)


def to_score(z):
    """z compuesto -> escala −100..100."""
    return 100 * np.tanh(np.asarray(z, dtype=float) / SCORE_SCALE)


def label(score: float) -> str:
    if score is None or np.isnan(score):
        return "Sin datos"
    if score >= 50:
        return "Fuertemente alcista USD"
    if score >= 20:
        return "Alcista USD"
    if score > -20:
        return "Neutral"
    if score > -50:
        return "Bajista USD"
    return "Fuertemente bajista USD"


def latest(series: pd.Series) -> tuple[float, pd.Timestamp | None]:
    s = series.dropna()
    return (float(s.iloc[-1]), s.index[-1]) if len(s) else (np.nan, None)


# ---------------- construcción de series ----------------

def taylor_gap(data: dict[str, pd.Series]) -> pd.Series | None:
    """Tasa de Taylor (1993) − Fed Funds. Brecha de producto vía Okun: −2·(u − u*)."""
    need = ("PCEPILFE", "UNRATE", "NROU", "FEDFUNDS")
    if not all(k in data for k in need):
        return None
    pce = to_monthly(data["PCEPILFE"])
    infl = pce.pct_change(12, fill_method=None) * 100
    u = to_monthly(data["UNRATE"])
    ustar = data["NROU"].resample("ME").mean().interpolate(limit_area="inside").reindex(u.index).ffill()
    gap_y = -2.0 * (u - ustar)
    r_star = 0.5  # tasa neutral real aproximada
    taylor = r_star + infl + 0.5 * (infl - 2.0) + 0.5 * gap_y
    return (taylor - to_monthly(data["FEDFUNDS"])).dropna()


def build_raw_frame(data: dict[str, pd.Series]) -> pd.DataFrame:
    """Serie mensual de cada indicador (componentes combinados y rezago aplicado)."""
    cols = {}
    for ind in INDICATORS:
        if ind.derived == "taylor":
            s = taylor_gap(data)
            if s is None:
                continue
        elif ind.components:
            a, b = ind.components
            if a not in data or b not in data:
                continue
            s = to_monthly(data[a]) - to_monthly(data[b])
        else:
            if ind.id not in data:
                continue
            s = to_monthly(data[ind.id])
        cols[ind.id] = s.dropna().shift(ind.release_lag, freq="ME")
    return pd.DataFrame(cols).sort_index()


def momentum(s: pd.Series, ind: Indicator) -> pd.Series:
    s = s.dropna()
    if ind.transform == "diff":
        return s.diff(ind.window)
    if ind.transform == "pct":
        return s.pct_change(ind.window, fill_method=None) * 100
    if ind.transform == "yoy_diff":
        yoy = s.pct_change(12, fill_method=None) * 100
        return yoy.diff(ind.window)
    if ind.transform == "level":
        return s
    raise ValueError(ind.transform)


# ---------------- índice de sorpresas ----------------

def surprise_index(data: dict[str, pd.Series]) -> tuple[pd.Series, pd.DataFrame]:
    """Sorpresa = cambio mensual publicado − cambio esperado (media móvil exponencial previa).

    Sin datos de consenso de analistas usamos un pronóstico ingenuo; la literatura
    (p. ej. índices de actividad simples vs. el CESI) muestra que funciona casi igual
    de bien para la dirección. Cada sorpresa se normaliza, se le da el signo del efecto
    sobre el USD y se agrega con decaimiento exponencial.
    """
    per = {}
    for sid, direction, transform in SURPRISE_SERIES:
        if sid not in data:
            continue
        lag = BY_ID[sid].release_lag if sid in BY_ID else 1
        m = to_monthly(data[sid])
        chg = m.diff() if transform == "diff" else m.pct_change(fill_method=None) * 100
        expected = chg.ewm(span=6, min_periods=6).mean().shift(1)
        surprise = chg - expected
        z = (surprise / surprise.rolling(Z_WINDOW, min_periods=Z_MIN).std()).clip(-3, 3)
        per[sid] = (z * direction).shift(lag, freq="ME")
    df = pd.DataFrame(per).sort_index()
    if df.empty:
        return pd.Series(dtype=float), df
    raw = df.mean(axis=1)
    decayed = raw.ewm(halflife=SURPRISE_HALFLIFE, min_periods=3).mean()
    # Re-normalizamos para que su escala sea comparable con las demás categorías.
    return rolling_z(decayed).clip(-3, 3), df


# ---------------- señales y puntaje ----------------

def compute_signals(data: dict[str, pd.Series], weighting: str = "fija") -> dict:
    raw = build_raw_frame(data)
    signals, moms = {}, {}
    for ind in INDICATORS:
        if ind.id not in raw:
            continue
        m = momentum(raw[ind.id], ind)
        moms[ind.id] = m
        signals[ind.id] = (rolling_z(m) * ind.direction).clip(-3, 3)
    sig = pd.DataFrame(signals).sort_index().ffill(limit=3)

    surp, surp_detail = surprise_index(data)

    cat = {}
    for c in CATEGORY_WEIGHTS:
        if c == "sorpresas":
            if len(surp):
                cat[c] = surp
            continue
        ids = [i.id for i in INDICATORS if i.category == c and i.id in sig]
        if ids:
            cat[c] = sig[ids].mean(axis=1, skipna=True)
    cat = pd.DataFrame(cat).ffill(limit=2)

    w = pd.Series(CATEGORY_WEIGHTS)[cat.columns]
    weighted = cat.mul(w, axis=1)
    avail = cat.notna().mul(w, axis=1).sum(axis=1)
    fixed_z = weighted.sum(axis=1, min_count=1) / avail.replace(0, np.nan)
    fixed_z[cat.notna().sum(axis=1) < 2] = np.nan

    all_sig = sig.copy()
    if len(surp):
        all_sig["SORPRESAS"] = surp
    adaptive_z, ic_weights = (None, None)
    if TARGET_ID in data:
        adaptive_z, ic_weights = adaptive_composite(all_sig, data[TARGET_ID])

    macro_z = adaptive_z if (weighting == "adaptativa" and adaptive_z is not None) else fixed_z
    return {
        "raw": raw,
        "momentum": pd.DataFrame(moms),
        "signals": sig,
        "surprise_detail": surp_detail,
        "categories": cat,
        "macro_z": macro_z,
        "macro_score": pd.Series(to_score(macro_z), index=macro_z.index),
        "fixed_score": pd.Series(to_score(fixed_z), index=fixed_z.index),
        "adaptive_score": (pd.Series(to_score(adaptive_z), index=adaptive_z.index)
                           if adaptive_z is not None else None),
        "ic_weights": ic_weights,
        "weighting": weighting,
    }


def adaptive_composite(sig: pd.DataFrame, target: pd.Series, window: int = IC_WINDOW,
                       horizon: int = IC_HORIZON) -> tuple[pd.Series, pd.DataFrame]:
    """Pondera cada señal por su correlación de rangos (IC) con el rendimiento futuro del USD,
    medida SÓLO con datos que ya se conocían en cada fecha (aprendizaje supervisado simple,
    en el espíritu de Kalamara et al. 2022). Señales con IC ≤ 0 reciben peso cero."""
    px = month_end(target)
    fwd = (px.shift(-horizon) / px - 1) * 100
    idx = sig.index
    weights = pd.DataFrame(np.nan, index=idx, columns=sig.columns)
    sig_a = sig.reindex(idx)
    fwd_a = fwd.reindex(idx)
    for t_i in range(window + horizon, len(idx)):
        # Para la fecha t sólo conocemos rendimientos futuros que terminan en t.
        end = t_i - horizon
        win = slice(max(0, end - window), end)
        y = fwd_a.iloc[win]
        row = {}
        for c in sig.columns:
            row[c] = spearman(sig_a[c].iloc[win], y)
        weights.iloc[t_i] = pd.Series(row)
    w = weights.clip(lower=0)
    valid = sig_a.notna() & w.notna()
    num = (sig_a.where(valid) * w.where(valid)).sum(axis=1, min_count=1)
    den = w.where(valid).sum(axis=1)
    z = num / den.replace(0, np.nan)
    # Si ninguna señal tiene IC positivo, usamos promedio simple.
    z = z.fillna(sig_a.mean(axis=1).where(weights.notna().any(axis=1)))
    # El promedio ponderado de señales tiene menor varianza: re-escalamos.
    z = rolling_z(z, window=Z_WINDOW, min_periods=24).clip(-3, 3)
    return z, weights


def indicator_table(res: dict) -> pd.DataFrame:
    """Lectura actual de cada indicador, con su contribución al puntaje (en z)."""
    rows = []
    sig = res["signals"]
    icw = res.get("ic_weights")
    for ind in INDICATORS:
        if ind.id not in sig or sig[ind.id].dropna().empty:
            continue
        raw = res["raw"][ind.id].dropna()
        z = sig[ind.id].dropna()
        n_cat = sum(1 for i in INDICATORS if i.category == ind.category and i.id in sig)
        contrib = z.iloc[-1] * CATEGORY_WEIGHTS[ind.category] / max(n_cat, 1)
        mom = res["momentum"][ind.id].dropna()
        ic = icw[ind.id].dropna().iloc[-1] if icw is not None and ind.id in icw and icw[ind.id].notna().any() else np.nan
        rows.append({
            "id": ind.id,
            "Indicador": ind.name,
            "Categoría": ind.category,
            "Grupo": ind.group,
            "Último valor": raw.iloc[-1],
            "Dato de": (raw.index[-1] - pd.offsets.MonthEnd(ind.release_lag)).strftime("%Y-%m"),
            "Momentum": mom.iloc[-1] if len(mom) else np.nan,
            "Señal (z)": z.iloc[-1],
            "Contribución": contrib,
            "IC reciente": ic,
            "Lectura": "↑ USD" if z.iloc[-1] > 0.5 else ("↓ USD" if z.iloc[-1] < -0.5 else "→ neutral"),
            "Por qué importa": ind.why,
        })
    surp = res["categories"].get("sorpresas")
    if surp is not None and surp.notna().any():
        z = surp.dropna().iloc[-1]
        ic = (icw["SORPRESAS"].dropna().iloc[-1]
              if icw is not None and "SORPRESAS" in icw and icw["SORPRESAS"].notna().any() else np.nan)
        rows.append({
            "id": "SORPRESAS", "Indicador": "Índice de sorpresas macro (dato vs. esperado)",
            "Categoría": "sorpresas", "Grupo": "actividad", "Último valor": np.nan,
            "Dato de": surp.dropna().index[-1].strftime("%Y-%m"), "Momentum": np.nan,
            "Señal (z)": z, "Contribución": z * CATEGORY_WEIGHTS["sorpresas"], "IC reciente": ic,
            "Lectura": "↑ USD" if z > 0.5 else ("↓ USD" if z < -0.5 else "→ neutral"),
            "Por qué importa": "Los mercados de divisas reaccionan a la SORPRESA de los datos, no a su nivel "
                               "(Andersen, Bollerslev, Diebold y Vega, 2003).",
        })
    return pd.DataFrame(rows)


# ---------------- interpretación ----------------

def turning_point(cat: pd.DataFrame) -> str | None:
    """Detecta divergencias entre adelantados y rezagados (posible giro de tendencia)."""
    if cat.empty or not {"adelantado", "rezagado"} <= set(cat.columns):
        return None
    lead_s = cat["adelantado"].dropna()
    lag_s = cat["rezagado"].dropna()
    if lead_s.empty or lag_s.empty:
        return None
    lead, lag = lead_s.iloc[-1], lag_s.iloc[-1]
    prev = lead_s.iloc[-4] if len(lead_s) >= 4 else np.nan
    if lead > 0.4 and lag < -0.2:
        return "Posible giro ALCISTA: los adelantados mejoran mientras los rezagados aún son negativos."
    if lead < -0.4 and lag > 0.2:
        return "Posible giro BAJISTA: los adelantados se deterioran mientras los rezagados aún son positivos."
    if not np.isnan(prev) and np.sign(lead) != np.sign(prev) and abs(lead - prev) > 0.6:
        return "Los indicadores adelantados cambiaron de signo en los últimos 3 meses: vigilar un cambio de tendencia."
    return None


def regime(res: dict, trend: dict) -> dict:
    """Régimen de la 'sonrisa del dólar' (Stephen Jen):
    - Lado izquierdo: aversión al riesgo global -> USD sube como refugio.
    - Lado derecho: EE. UU. crece más que el resto -> USD sube por rendimiento.
    - Fondo: crecimiento débil de EE. UU. sin pánico -> USD baja.
    """
    sig = res["signals"]
    risk_ids = [i.id for i in INDICATORS if i.group == "riesgo" and i.id in sig]
    grow_ids = [i.id for i in INDICATORS if i.group == "actividad" and i.id in sig]
    risk = sig[risk_ids].mean(axis=1).dropna() if risk_ids else pd.Series(dtype=float)
    growth = sig[grow_ids].mean(axis=1).dropna() if grow_ids else pd.Series(dtype=float)
    if risk.empty or growth.empty:
        return {}
    r, g = risk.iloc[-1], growth.iloc[-1]
    warn = None
    if r > 0.75:
        name, bias = "Aversión al riesgo (lado izquierdo de la sonrisa)", "USD tiende a subir como refugio"
        if trend and trend.get("ret_1m", 0) < -1:
            warn = ("El riesgo sube pero el dólar CAE: el rol de refugio no está funcionando "
                    "(como en abril de 2025). Desconfiar de las señales de riesgo.")
    elif g > 0.3:
        name, bias = "Excepcionalismo de EE. UU. (lado derecho de la sonrisa)", "USD tiende a subir"
    elif g < -0.3:
        name, bias = "Fondo de la sonrisa: EE. UU. se desacelera sin pánico", "USD tiende a bajar"
    else:
        name, bias = "Transición / sin régimen claro", "Sesgo débil"
    return {"name": name, "bias": bias, "risk": r, "growth": g, "warning": warn,
            "risk_hist": risk, "growth_hist": growth}


def dollar_trend(target: pd.Series) -> dict:
    s = target.dropna()
    if len(s) < 210:
        return {}
    last = s.iloc[-1]
    sma50, sma200 = s.rolling(50).mean().iloc[-1], s.rolling(200).mean().iloc[-1]

    def ret(days):
        return (last / s.iloc[-days - 1] - 1) * 100 if len(s) > days else np.nan

    if last > sma50 > sma200:
        trend = "Alcista (precio > SMA50 > SMA200)"
    elif last < sma50 < sma200:
        trend = "Bajista (precio < SMA50 < SMA200)"
    else:
        trend = "Lateral / mixta"
    return {"last": last, "date": s.index[-1], "sma50": sma50, "sma200": sma200,
            "ret_1m": ret(21), "ret_3m": ret(63), "ret_12m": ret(252), "trend": trend}


# ---------------- prueba histórica ----------------

def _eval(score: pd.Series, fwd: pd.Series, threshold: float) -> dict:
    df = pd.concat({"score": score, "fwd": fwd}, axis=1).dropna()
    strong = df[df["score"].abs() >= threshold]
    hit = (np.sign(strong["score"]) == np.sign(strong["fwd"])).mean() if len(strong) else np.nan
    return {"corr": spearman(df["score"], df["fwd"]), "hit": hit, "n": len(df),
            "up": df.loc[df["score"] >= threshold, "fwd"].mean(),
            "dn": df.loc[df["score"] <= -threshold, "fwd"].mean()}


def backtest(scores: dict[str, pd.Series], target: pd.Series, horizons=(1, 3, 6),
             threshold: float = 20.0) -> tuple[pd.DataFrame, pd.Series]:
    """Compara los puntajes con el rendimiento futuro del dólar y con un benchmark de
    momentum (signo del rendimiento de los últimos 3 meses). Superar al momentum y al
    50% de acierto es la vara mínima (rompecabezas de Meese-Rogoff)."""
    px = month_end(target)
    momentum_bench = (px / px.shift(3) - 1) * 100 * 10  # escala para superar el umbral
    candidates = dict(scores)
    candidates["Benchmark: momentum 3m"] = momentum_bench
    rows = []
    for h in horizons:
        fwd = (px.shift(-h) / px - 1) * 100
        for name, sc in candidates.items():
            if sc is None:
                continue
            e = _eval(sc, fwd, threshold)
            if e["n"] < 24:
                continue
            rows.append({"Modelo": name, "Horizonte": f"{h} mes{'es' if h > 1 else ''}",
                         "Correlación (rangos)": e["corr"], "Acierto de dirección": e["hit"],
                         "Rend. medio si alcista": e["up"], "Rend. medio si bajista": e["dn"],
                         "Meses evaluados": e["n"]})
    main = next(iter(scores.values()))
    ret1 = px.pct_change(fill_method=None) * 100
    leads = pd.Series({k: spearman(main, ret1.shift(-k)) for k in range(0, 13)}, name="corr")
    return pd.DataFrame(rows), leads


def combine_with_news(macro_score: float, news_score: float | None, news_weight: float = 0.2) -> float:
    if news_score is None or np.isnan(news_score):
        return macro_score
    return (1 - news_weight) * macro_score + news_weight * news_score
