"""Dashboard del escáner de sentimiento del dólar.

    streamlit run app.py
"""
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from dxysent import fred
from dxysent.indicators import CATEGORY_WEIGHTS, TARGET_NAME
from dxysent.pipeline import fmt, run
from dxysent.portfolio import (analyze_portfolio, factor_exposures, factor_summary, load_portfolio, narrative,
                               scanner_factor_readings)

st.set_page_config(page_title="Escáner del dólar", page_icon="💵", layout="wide")

# Paleta (validada para daltonismo): categóricos en orden fijo y par divergente azul/rojo.
CAT_COLORS = {"adelantado": "#257de0", "sorpresas": "#f47230", "coincidente": "#00b894", "rezagado": "#f2a600"}
BULL, BEAR, NEUTRAL = "#257de0", "#ec4647", "#9c9c9c"
GRID = "rgba(128,128,128,0.18)"


def base_layout(fig, height=380):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def score_color(v):
    if v is None or np.isnan(v):
        return NEUTRAL
    return BULL if v >= 20 else (BEAR if v <= -20 else NEUTRAL)


# ---------------- Barra lateral ----------------
st.sidebar.header("Configuración")
key_default = fred.get_api_key() or ""
api_key = st.sidebar.text_input("FRED API key", value=key_default, type="password",
                                help="Gratis en fredaccount.stlouisfed.org/apikeys. También puedes ponerla en .env")
use_demo = st.sidebar.toggle("Modo demo (datos simulados)", value=not bool(api_key))
with_news = st.sidebar.toggle("Analizar noticias (RSS)", value=True)
news_weight = st.sidebar.slider("Peso de las noticias en el puntaje final", 0.0, 0.5, 0.2, 0.05)
weighting = st.sidebar.radio("Ponderación de indicadores", ["fija", "adaptativa"],
                             help="Fija: pesos por categoría. Adaptativa: cada señal pesa según su poder "
                                  "predictivo reciente (IC) sobre el dólar, sin mirar al futuro.")
refresh = st.sidebar.button("Actualizar datos (ignorar caché)")
st.sidebar.caption("FOMC-RoBERTa para el tono de la Fed: "
                   + ("activado" if os.environ.get("DXY_USE_FOMC_ROBERTA") == "1" else "desactivado (léxico)"))


@st.cache_data(ttl=3600, show_spinner="Descargando datos y calculando señales…")
def analyze(api_key, use_demo, with_news, news_weight, weighting, nonce):
    return run(api_key=api_key or None, use_demo=use_demo, with_news=with_news,
               news_weight=news_weight, use_cache=nonce == 0, weighting=weighting)


if "nonce" not in st.session_state:
    st.session_state.nonce = 0
if refresh:
    st.session_state.nonce += 1

try:
    r = analyze(api_key, use_demo, with_news, news_weight, weighting, st.session_state.nonce)
except Exception as exc:
    st.error(f"No se pudo ejecutar el análisis: {exc}")
    st.stop()

# ---------------- Encabezado ----------------
st.title("💵 Escáner de sentimiento del dólar")
st.caption(f"Objetivo: {TARGET_NAME}. Combina indicadores adelantados, coincidentes y rezagados, "
           "sorpresas macro y noticias.")
if r.mode == "demo":
    st.warning("Estás viendo **datos simulados**. Agrega tu FRED API key para ver datos reales.")

c1, c2 = st.columns([1.1, 2])
with c1:
    gauge = go.Figure(go.Indicator(
        mode="gauge+number", value=r.final_score,
        number={"suffix": " / 100", "valueformat": "+.0f"},
        title={"text": f"<b>{r.final_label}</b>"},
        gauge={"axis": {"range": [-100, 100], "tickvals": [-100, -50, -20, 20, 50, 100]},
               "bar": {"color": score_color(r.final_score), "thickness": 0.3},
               "steps": [{"range": [-100, -20], "color": "rgba(236,70,71,0.15)"},
                         {"range": [-20, 20], "color": "rgba(156,156,156,0.15)"},
                         {"range": [20, 100], "color": "rgba(37,125,224,0.15)"}]}))
    gauge.update_layout(height=270, margin=dict(l=45, r=45, t=50, b=10), paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(gauge, use_container_width=True)
with c2:
    m = st.columns(4)
    m[0].metric("Macro", fmt(r.macro_score, 0), help=f"Datos al {r.macro_date:%Y-%m}" if r.macro_date else None)
    m[1].metric("Noticias", fmt(r.news_score, 0))
    m[2].metric("Tono Fed", fmt(r.fed_tone, 0), help="+ halcón (alcista USD) / − paloma")
    if r.trend:
        m[3].metric("Dólar amplio", f"{r.trend['last']:.2f}", f"{r.trend['ret_1m']:+.1f}% 1m")
    cat_last = r.res["categories"].dropna(how="all").iloc[-1]
    cm = st.columns(len(cat_last))
    for col, (k, v) in zip(cm, cat_last.items()):
        col.metric(k.capitalize(), fmt(v, 2), help=f"z-score; peso {CATEGORY_WEIGHTS[k]:.0%}")
    if r.regime:
        st.info(f"**Régimen:** {r.regime['name']} → {r.regime['bias']} "
                f"(riesgo z={r.regime['risk']:+.2f}, crecimiento z={r.regime['growth']:+.2f})")
        if r.regime.get("warning"):
            st.warning(r.regime["warning"])
    if r.turning:
        st.warning(f"⚠ {r.turning}")
    if r.trend:
        st.caption(f"Tendencia técnica: {r.trend['trend']} · 3m {fmt(r.trend['ret_3m'])}% · "
                   f"12m {fmt(r.trend['ret_12m'])}%")

tabs = st.tabs(["Panorama", "Categorías", "Indicadores", "Noticias", "Prueba histórica", "Mi portafolio", "Metodología"])

# ---------------- Panorama ----------------
with tabs[0]:
    years = st.slider("Años a mostrar", 2, 20, 8, key="yrs")
    start = pd.Timestamp.today() - pd.DateOffset(years=years)
    px = r.data["DTWEXBGS"]
    px = px[px.index >= start]
    sc = r.res["macro_score"].dropna()
    sc = sc[sc.index >= start]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.6, 0.4], vertical_spacing=0.06,
                        subplot_titles=("Índice del dólar amplio", "Puntaje macro (−100 a +100)"))
    fig.add_trace(go.Scatter(x=px.index, y=px.values, name="Dólar", line=dict(color="#6a4ce2", width=2),
                             hovertemplate="%{y:.2f}"), 1, 1)
    fig.add_trace(go.Bar(x=sc.index, y=sc.values, name="Puntaje",
                         marker_color=[score_color(v) for v in sc.values], hovertemplate="%{y:+.0f}"), 2, 1)
    fig.update_yaxes(range=[-100, 100], row=2, col=1)
    base_layout(fig, 560).update_layout(showlegend=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Barras azules = sesgo alcista USD (≥ +20), rojas = bajista (≤ −20), grises = neutral.")

# ---------------- Categorías ----------------
with tabs[1]:
    cat = r.res["categories"]
    cat = cat[cat.index >= pd.Timestamp.today() - pd.DateOffset(years=st.session_state.get("yrs", 8))]
    fig = go.Figure()
    for c in cat.columns:
        fig.add_trace(go.Scatter(x=cat.index, y=cat[c], name=c.capitalize(),
                                 line=dict(color=CAT_COLORS.get(c), width=2), hovertemplate="%{y:+.2f}"))
    fig.add_hline(y=0, line_color=NEUTRAL, line_width=1)
    base_layout(fig, 420).update_yaxes(title="z-score")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Cuando los adelantados cruzan cero antes que los rezagados suele anticiparse un cambio de ciclo.")
    if r.regime:
        rh = pd.DataFrame({"Riesgo": r.regime["risk_hist"], "Crecimiento": r.regime["growth_hist"]}).dropna()
        rh = rh[rh.index >= cat.index.min()] if len(cat) else rh
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(x=rh.index, y=rh["Riesgo"], name="Riesgo (↑ = más aversión)",
                                  line=dict(color="#ec4647", width=2), hovertemplate="%{y:+.2f}"))
        fig2.add_trace(go.Scatter(x=rh.index, y=rh["Crecimiento"], name="Crecimiento EE. UU.",
                                  line=dict(color="#00b894", width=2), hovertemplate="%{y:+.2f}"))
        fig2.add_hline(y=0, line_color=NEUTRAL, line_width=1)
        st.subheader("Ejes de la sonrisa del dólar")
        st.plotly_chart(base_layout(fig2, 320), use_container_width=True)

# ---------------- Indicadores ----------------
with tabs[2]:
    t = r.table.sort_values("Contribución")
    fig = go.Figure(go.Bar(x=t["Contribución"], y=t["Indicador"], orientation="h",
                           marker_color=[BULL if v > 0 else BEAR for v in t["Contribución"]],
                           customdata=np.stack([t["Señal (z)"], t["Categoría"]], axis=1),
                           hovertemplate="%{y}<br>Contribución %{x:+.3f}<br>z %{customdata[0]:+.2f} · %{customdata[1]}<extra></extra>"))
    base_layout(fig, max(420, 26 * len(t))).update_layout(hovermode="closest", xaxis_title="Contribución al z compuesto")
    st.plotly_chart(fig, use_container_width=True)
    show = r.table.drop(columns=["id"]).sort_values("Contribución", key=abs, ascending=False)
    st.dataframe(show, use_container_width=True, hide_index=True,
                 column_config={c: st.column_config.NumberColumn(format="%.2f")
                                for c in ["Último valor", "Momentum", "Señal (z)", "Contribución", "IC reciente"]})

# ---------------- Noticias ----------------
with tabs[3]:
    if r.news_table.empty:
        st.info("No hay titulares (desactivado o los feeds no respondieron).")
    else:
        nt = r.news_table.copy()
        st.write(f"{len(nt)} titulares relevantes · puntaje de noticias **{fmt(r.news_score, 0)}** · "
                 f"tono Fed **{fmt(r.fed_tone, 0)}**")
        st.dataframe(nt[["Fecha", "Fuente", "Titular", "Puntaje", "Tono Fed", "Términos detectados", "link"]],
                     use_container_width=True, hide_index=True,
                     column_config={"link": st.column_config.LinkColumn("Enlace"),
                                    "Puntaje": st.column_config.ProgressColumn(min_value=-1, max_value=1, format="%.2f"),
                                    "Tono Fed": st.column_config.NumberColumn(format="%.2f")})
    news_errs = {k: v for k, v in r.errors.items() if k.startswith("news:")}
    if news_errs:
        with st.expander("Feeds con error"):
            st.json(news_errs)

# ---------------- Prueba histórica ----------------
with tabs[4]:
    st.markdown("¿El puntaje de cada mes anticipó el rendimiento del dólar en los meses siguientes? "
                "La vara mínima es superar el 50% de acierto **y** al benchmark de momentum.")
    st.dataframe(r.backtest, use_container_width=True, hide_index=True,
                 column_config={"Acierto de dirección": st.column_config.NumberColumn(format="percent"),
                                **{c: st.column_config.NumberColumn(format="%.2f")
                                   for c in ["Correlación (rangos)", "Rend. medio si alcista", "Rend. medio si bajista"]}})
    lc = r.leads.dropna()
    fig = go.Figure(go.Bar(x=lc.index, y=lc.values, marker_color=[BULL if v > 0 else BEAR for v in lc.values],
                           hovertemplate="Rendimiento a %{x} meses: corr %{y:+.2f}<extra></extra>"))
    base_layout(fig, 300).update_layout(hovermode="closest", xaxis_title="Meses hacia adelante",
                                        yaxis_title="Correlación con el rendimiento mensual")
    st.subheader("¿Con cuántos meses de anticipación funciona?")
    st.plotly_chart(fig, use_container_width=True)
    if r.res.get("ic_weights") is not None:
        icw = r.res["ic_weights"].dropna(how="all")
        if len(icw):
            st.subheader("Poder predictivo reciente de cada señal (IC, 60 meses)")
            ic = icw.iloc[-1].dropna().sort_values()
            fig = go.Figure(go.Bar(x=ic.values, y=ic.index, orientation="h",
                                   marker_color=[BULL if v > 0 else NEUTRAL for v in ic.values],
                                   hovertemplate="%{y}: IC %{x:+.2f}<extra></extra>"))
            base_layout(fig, max(360, 22 * len(ic))).update_layout(
                hovermode="closest", xaxis_title="IC (señales con IC ≤ 0 reciben peso cero)")
            st.plotly_chart(fig, use_container_width=True)

# ---------------- Portafolio ----------------
with tabs[5]:
    st.markdown("Escribe o sube tus posiciones (por ejemplo, exportadas o copiadas de tu bróker). "
                "Columnas: `ticker`, `valor` en USD y, opcionalmente, `sector` y `exposicion_internacional` "
                "(alta/media/baja).")
    up = st.file_uploader("CSV del portafolio", type="csv")
    default = os.path.join(os.path.dirname(__file__), "portafolio_ejemplo.csv")
    base_df = pd.read_csv(up) if up else (pd.read_csv("mi_portafolio.csv") if os.path.exists("mi_portafolio.csv")
                                          else pd.read_csv(default))
    edited = st.data_editor(base_df, num_rows="dynamic", use_container_width=True, key="port_editor")
    use_px = st.toggle("Calcular beta empírica con precios (requiere yfinance)", value=r.mode == "fred")
    try:
        port = load_portfolio(edited.dropna(subset=["ticker"]))
        ptab, psum = analyze_portfolio(port, r.final_score, r.data["DTWEXBGS"], use_prices=use_px)
        for line in narrative(psum, r.final_score):
            st.markdown(f"- {line}")
        fig = go.Figure(go.Bar(x=ptab["sensibilidad"], y=ptab["ticker"], orientation="h",
                               marker_color=[BULL if v > 0 else BEAR for v in ptab["sensibilidad"]],
                               customdata=np.stack([ptab["peso"], ptab["fuente"]], axis=1),
                               hovertemplate="%{y}: sensibilidad %{x:+.2f}<br>peso %{customdata[0]:.0%} · "
                                             "%{customdata[1]}<extra></extra>"))
        base_layout(fig, max(300, 32 * len(ptab))).update_layout(
            hovermode="closest", xaxis_title="Sensibilidad a un dólar fuerte (− se perjudica, + se beneficia)")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(ptab, use_container_width=True, hide_index=True,
                     column_config={"peso": st.column_config.NumberColumn(format="percent"),
                                    **{c: st.column_config.NumberColumn(format="%+.2f")
                                       for c in ["beta_usd", "sens_heuristica", "sensibilidad", "impacto"]}})
        st.subheader("Exposición a los factores que sigue el escáner")
        fs = factor_summary(factor_exposures(ptab), scanner_factor_readings(r.res, r.regime, r.final_score))
        st.dataframe(fs, use_container_width=True, hide_index=True,
                     column_config={c: st.column_config.NumberColumn(format="%+.2f")
                                    for c in ["Exposición del portafolio", "Lectura del escáner (z)", "Efecto estimado"]})
        st.caption("Exposición: cómo reacciona el portafolio si el factor sube (heurística por sector). "
                   "Efecto estimado = exposición × lectura actual del escáner; positivo = viento a favor. "
                   "Esto es orientativo y no es una recomendación de inversión.")
    except Exception as exc:
        st.error(f"Revisa el portafolio: {exc}")

# ---------------- Metodología ----------------
with tabs[6]:
    st.markdown(open(os.path.join(os.path.dirname(__file__), "METODOLOGIA.md"), encoding="utf-8").read())
    if r.errors:
        with st.expander("Avisos de descarga"):
            st.json(r.errors)
