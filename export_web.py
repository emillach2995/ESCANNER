"""Calcula el escáner y escribe web/data.json para la página publicada.

    python export_web.py                 # datos reales de FRED (con o sin clave)
    python export_web.py --demo          # datos simulados
    python export_web.py --portafolio mi_portafolio.csv
"""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from dxysent.indicators import TARGET_ID
from dxysent.pipeline import run
from dxysent.portfolio import (FACTOR_NAMES, analyze_portfolio, factor_exposures, factor_summary,
                               load_portfolio, narrative, scanner_factor_readings)


def clean(x):
    """Convierte a tipos JSON (NaN -> null, fechas -> 'YYYY-MM-DD')."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (pd.Timestamp, datetime)):
        return x.strftime("%Y-%m-%d")
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) or math.isinf(float(x)) else round(float(x), 4)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if x is pd.NaT:
        return None
    return x


def series_points(s: pd.Series, years: int | None = None):
    s = s.dropna()
    if years:
        s = s[s.index >= s.index.max() - pd.DateOffset(years=years)]
    return [[d.strftime("%Y-%m-%d"), v] for d, v in s.items()]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    p.add_argument("--pesos", choices=["fija", "adaptativa"], default="adaptativa")
    p.add_argument("--portafolio", type=Path, default=Path("mi_portafolio.csv"))
    p.add_argument("--out", type=Path, default=Path("web/data.json"))
    a = p.parse_args()

    r = run(use_demo=a.demo, weighting=a.pesos, use_cache=False)
    res = r.res
    target = r.data[TARGET_ID]
    month_end = target.resample("ME").last()

    cat_last = res["categories"].dropna(how="all").iloc[-1].to_dict()
    regime = {k: v for k, v in (r.regime or {}).items() if k not in ("risk_hist", "growth_hist")}

    out = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": r.mode,
        "weighting": a.pesos,
        "final": {"score": r.final_score, "label": r.final_label, "macro": r.macro_score,
                  "macro_date": r.macro_date, "news": r.news_score, "fed_tone": r.fed_tone},
        "categories": cat_last,
        "regime": regime,
        "turning": r.turning,
        "trend": r.trend,
        "history": {
            "score": series_points(res["macro_score"], 15),
            "score_fixed": series_points(res["fixed_score"], 15),
            "dollar_monthly": series_points(month_end, 15),
            "dollar_daily": series_points(target, 2),
            "categories": {c: series_points(res["categories"][c], 10) for c in res["categories"]},
        },
        "indicators": r.table.drop(columns=["Por qué importa"]).assign(
            why=r.table["Por qué importa"]).to_dict(orient="records"),
        "backtest": r.backtest.to_dict(orient="records"),
        "leads": [[int(k), v] for k, v in r.leads.items()],
        "news": [],
        "errors": r.errors,
    }
    if not r.news_table.empty:
        nt = r.news_table.head(40)
        out["news"] = [{"date": (row["Fecha"].strftime("%Y-%m-%d %H:%M") if pd.notna(row["Fecha"]) else None),
                        "source": row["Fuente"], "title": row["Titular"], "score": row["Puntaje"],
                        "fed": bool(row["Fed"]), "fed_tone": row["Tono Fed"],
                        "terms": row["Términos detectados"], "link": row["link"]}
                       for _, row in nt.iterrows()]

    if a.portafolio.exists():
        port = load_portfolio(a.portafolio)
        ptab, psum = analyze_portfolio(port, r.final_score, target, use_prices=False)
        expo = factor_exposures(ptab)
        readings = scanner_factor_readings(res, r.regime, r.final_score)
        fs = factor_summary(expo, readings)
        pos = expo.merge(ptab[["ticker", "sector", "valor", "exposicion_internacional"]], on="ticker")
        out["portfolio"] = {
            "total": float(port["valor"].sum()),
            "positions": pos.sort_values("peso", ascending=False).to_dict(orient="records"),
            "factors": [{"key": k, **row} for k, (_, row) in zip(FACTOR_NAMES, fs.iterrows())],
            "readings": readings,
            "narrative": narrative(psum, r.final_score),
        }

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(clean(out), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{a.out} · puntaje {r.final_score:+.0f} ({r.final_label}) · {out['updated_at']}")


if __name__ == "__main__":
    main()
