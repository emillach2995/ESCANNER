"""Aplica la señal del dólar a tu portafolio.

    python portafolio.py mi_portafolio.csv          # con datos de FRED
    python portafolio.py portafolio_ejemplo.csv --demo

CSV: ticker,valor   (opcionales: sector,exposicion_internacional = alta/media/baja)
"""
import argparse

import pandas as pd

from dxysent.pipeline import run
from dxysent.portfolio import (analyze_portfolio, factor_exposures, factor_summary, load_portfolio, narrative,
                               scanner_factor_readings)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--sin-precios", action="store_true", help="no descargar precios (sólo heurística)")
    a = p.parse_args()
    r = run(use_demo=a.demo)
    port = load_portfolio(a.csv)
    table, summ = analyze_portfolio(port, r.final_score, r.data["DTWEXBGS"],
                                    use_prices=not (a.sin_precios or a.demo))
    pd.set_option("display.width", 160)
    print(f"\nPuntaje del dólar: {r.final_score:+.0f} ({r.final_label})\n")
    cols = ["ticker", "sector", "exposicion_internacional", "peso", "beta_usd", "sensibilidad", "fuente", "impacto", "lectura"]
    print(table[cols].to_string(index=False, float_format=lambda v: f"{v:+.2f}"))
    expo = factor_exposures(table)
    readings = scanner_factor_readings(r.res, r.regime, r.final_score)
    print("\n--- Exposición a factores macro (heurística) y lectura actual del escáner ---")
    print(factor_summary(expo, readings).to_string(index=False, float_format=lambda v: f"{v:+.2f}"))
    print("  Efecto estimado > 0 = viento a favor; < 0 = viento en contra.")
    print()
    for line in narrative(summ, r.final_score):
        print("•", line)


if __name__ == "__main__":
    main()
