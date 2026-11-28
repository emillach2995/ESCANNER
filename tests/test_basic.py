import numpy as np
import pandas as pd

from dxysent import demo, news, scoring
from dxysent.pipeline import run


def test_news_direction():
    cases = {
        "Dollar rises after strong jobs report": 1,
        "EUR/USD rallies as dollar weakens": -1,
        "USD/JPY climbs to fresh highs": 1,
        "GBP/USD falls on hawkish Fed": 1,
        "Fed signals rate cuts ahead": -1,
        "Fed official says no rate cut likely": 1,
        "El dólar se debilita tras el recorte de tasas": -1,
    }
    for text, sign in cases.items():
        s, _ = news.score_text(text)
        assert np.sign(s) == sign, (text, s)


def test_no_lookahead_in_signals():
    """Las señales hasta una fecha no deben cambiar si se agregan datos posteriores."""
    data = demo.generate()
    cut = pd.Timestamp("2018-12-31")
    trimmed = {k: v[v.index <= cut] for k, v in data.items()}
    full = scoring.compute_signals(data)["fixed_score"]
    part = scoring.compute_signals(trimmed)["fixed_score"]
    common = part.dropna().index[part.dropna().index <= cut - pd.offsets.MonthEnd(1)]
    assert np.allclose(full.loc[common], part.loc[common], atol=1e-6)


def test_pipeline_demo():
    r = run(use_demo=True)
    assert -100 <= r.final_score <= 100
    assert not r.table.empty and not r.backtest.empty
    assert r.regime.get("name")
