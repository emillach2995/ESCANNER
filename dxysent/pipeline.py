"""Orquesta: datos -> señales -> puntaje -> noticias -> resultado listo para mostrar."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import demo, fred, news, scoring
from .indicators import TARGET_ID, fred_ids


@dataclass
class Analysis:
    mode: str                       # "fred" o "demo"
    data: dict[str, pd.Series]
    res: dict
    table: pd.DataFrame
    macro_score: float
    macro_date: pd.Timestamp | None
    news_score: float | None
    news_table: pd.DataFrame
    final_score: float
    final_label: str
    turning: str | None
    trend: dict
    regime: dict
    fed_tone: float | None
    backtest: pd.DataFrame
    leads: pd.Series
    errors: dict[str, str] = field(default_factory=dict)


def run(api_key: str | None = None, use_demo: bool = False, with_news: bool = True,
        news_weight: float = 0.2, use_cache: bool = True, weighting: str = "fija") -> Analysis:
    errors: dict[str, str] = {}
    if use_demo:
        mode, data = "demo", demo.generate()
    else:
        api_key = api_key or fred.get_api_key()
        data, errors = fred.fetch_many(fred_ids(), api_key, use_cache=use_cache)
        if TARGET_ID not in data:
            raise fred.FredError(f"No se pudo descargar {TARGET_ID}: {errors.get(TARGET_ID)}")
        mode = "fred"

    res = scoring.compute_signals(data, weighting=weighting)
    table = scoring.indicator_table(res)
    macro_score, macro_date = scoring.latest(res["macro_score"])

    news_score, news_table, fed_tone = None, pd.DataFrame(), None
    if with_news:
        if mode == "demo":
            items = demo.demo_headlines()
        else:
            items, nerr = news.fetch_headlines()
            errors.update({f"news:{k}": v for k, v in nerr.items()})
        news_score, news_table, fed_tone = news.score_headlines(items)

    final = scoring.combine_with_news(macro_score, news_score, news_weight)
    scores = {"Puntaje (pesos fijos)": res["fixed_score"]}
    if res["adaptive_score"] is not None:
        scores["Puntaje (pesos adaptativos IC)"] = res["adaptive_score"]
    if weighting == "adaptativa" and res["adaptive_score"] is not None:
        scores = dict(reversed(list(scores.items())))
    bt, leads = scoring.backtest(scores, data[TARGET_ID])
    trend = scoring.dollar_trend(data[TARGET_ID])
    return Analysis(
        mode=mode, data=data, res=res, table=table, macro_score=macro_score, macro_date=macro_date,
        news_score=news_score, news_table=news_table, final_score=final,
        final_label=scoring.label(final), turning=scoring.turning_point(res["categories"]),
        trend=trend, regime=scoring.regime(res, trend), fed_tone=fed_tone,
        backtest=bt, leads=leads, errors=errors,
    )


def fmt(x, nd=1, sign=True):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
