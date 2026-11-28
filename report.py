"""Reporte en terminal.

    python report.py            # datos reales de FRED (requiere FRED_API_KEY)
    python report.py --demo     # datos simulados
    python report.py --csv out  # además guarda tablas en la carpeta out/
"""
import argparse
from pathlib import Path

import pandas as pd

from dxysent.pipeline import fmt, run


def main():
    p = argparse.ArgumentParser(description="Sentimiento del dólar (DXY)")
    p.add_argument("--demo", action="store_true", help="usar datos simulados")
    p.add_argument("--no-news", action="store_true", help="no analizar noticias")
    p.add_argument("--news-weight", type=float, default=0.2)
    p.add_argument("--pesos", choices=["fija", "adaptativa"], default="fija",
                   help="ponderación de las señales")
    p.add_argument("--refresh", action="store_true", help="ignorar la caché")
    p.add_argument("--csv", type=Path, help="carpeta donde guardar las tablas")
    a = p.parse_args()

    r = run(use_demo=a.demo, with_news=not a.no_news, news_weight=a.news_weight, use_cache=not a.refresh,
            weighting=a.pesos)
    pd.set_option("display.width", 160, "display.max_colwidth", 60)

    print(f"\n=== SENTIMIENTO DEL DÓLAR  ({'DATOS SIMULADOS' if r.mode == 'demo' else 'FRED'}) ===")
    print(f"Puntaje final: {fmt(r.final_score, 0)} / 100  →  {r.final_label}")
    print(f"  Macro: {fmt(r.macro_score, 0)} (al {r.macro_date:%Y-%m}, pesos {a.pesos})   "
          f"Noticias: {fmt(r.news_score, 0)}   Tono Fed: {fmt(r.fed_tone, 0)}")
    cat = r.res["categories"].dropna(how="all").iloc[-1]
    print("  Por categoría (z): " + "  ".join(f"{k}={fmt(v, 2)}" for k, v in cat.items()))
    if r.turning:
        print(f"  ⚠ {r.turning}")
    if r.regime:
        g = r.regime
        print(f"  Régimen: {g['name']} → {g['bias']}  (riesgo z={g['risk']:+.2f}, crecimiento z={g['growth']:+.2f})")
        if g["warning"]:
            print(f"  ⚠ {g['warning']}")
    if r.trend:
        t = r.trend
        print(f"\nDólar amplio: {t['last']:.2f} ({t['date']:%Y-%m-%d})  1m {fmt(t['ret_1m'])}%  "
              f"3m {fmt(t['ret_3m'])}%  12m {fmt(t['ret_12m'])}%  Tendencia: {t['trend']}")

    cols = ["Indicador", "Categoría", "Dato de", "Último valor", "Señal (z)", "Contribución", "IC reciente", "Lectura"]
    print("\n--- Indicadores ---")
    print(r.table.sort_values("Contribución", key=abs, ascending=False)[cols]
          .to_string(index=False, float_format=lambda v: f"{v:,.2f}"))

    if not r.backtest.empty:
        print("\n--- Prueba histórica del puntaje macro ---")
        print(r.backtest.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))

    if not r.news_table.empty:
        print("\n--- Titulares con mayor sesgo ---")
        top = r.news_table.reindex(r.news_table["Puntaje"].abs().sort_values(ascending=False).index).head(10)
        for _, row in top.iterrows():
            print(f"  {row['Puntaje']:+.2f}  [{row['Fuente']}] {row['Titular'][:100]}")

    if r.errors:
        print("\nAvisos:")
        for k, v in r.errors.items():
            print(f"  - {k}: {v[:120]}")

    if a.csv:
        a.csv.mkdir(parents=True, exist_ok=True)
        r.table.to_csv(a.csv / "indicadores.csv", index=False)
        r.res["categories"].assign(macro_score=r.res["macro_score"]).to_csv(a.csv / "historico_puntaje.csv")
        r.backtest.to_csv(a.csv / "backtest.csv", index=False)
        if not r.news_table.empty:
            r.news_table.to_csv(a.csv / "noticias.csv", index=False)
        print(f"\nTablas guardadas en {a.csv}/")


if __name__ == "__main__":
    main()
