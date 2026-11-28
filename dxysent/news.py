"""Sentimiento de noticias orientado al USD (no requiere API key: usa feeds RSS).

No es un analizador de sentimiento genérico: "la Fed recorta tasas" puede ser
"positivo" para las bolsas pero es BAJISTA para el dólar. Por eso usamos un
léxico direccional (inglés y español) y reglas para pares de divisas
(p. ej. "EUR/USD sube" => USD baja).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import pandas as pd

FEEDS = {
    "FXStreet": "https://www.fxstreet.com/rss/news",
    "Investing.com Forex": "https://www.investing.com/rss/news_1.rss",
    "Fed (comunicados)": "https://www.federalreserve.gov/feeds/press_all.xml",
    "Google News (EN)": "https://news.google.com/rss/search?q=%22US+dollar%22+OR+%22Federal+Reserve%22+OR+%22dollar+index%22+when:7d&hl=en-US&gl=US&ceid=US:en",
    "Google News (ES)": "https://news.google.com/rss/search?q=d%C3%B3lar+OR+%22Reserva+Federal%22+when:7d&hl=es-419&gl=MX&ceid=MX:es-419",
}

# (patrón regex, peso). Peso > 0 => alcista USD.
LEXICON: list[tuple[str, float]] = [
    # Dólar directo
    (r"(?<!/)(?<!australian )(?<!canadian )(?<!zealand )(?<!kong )(?<!singapore )(?<!taiwan )\b(dollar|greenback|usd|dxy)\b(?!\s?/)[^.]{0,30}\b(rise[sd]?|rising|gain(s|ed)?|climb(s|ed)?|jump(s|ed)?|rall(y|ies|ied)|strengthen(s|ed)?|surge[sd]?|firm(s|er)?|advance[sd]?|soar(s|ed)?|higher)\b", 1.0),
    (r"(?<!/)(?<!australian )(?<!canadian )(?<!zealand )(?<!kong )(?<!singapore )(?<!taiwan )\b(dollar|greenback|usd|dxy)\b(?!\s?/)[^.]{0,30}\b(fall(s|en)?|fell|drop(s|ped)?|slip(s|ped)?|slide[sd]?|weaken(s|ed)?|tumble[sd]?|decline[sd]?|sink(s)?|sank|lower|retreat(s|ed)?|slump(s|ed)?)\b", -1.0),
    (r"\b(strong(er)?|firm(er)?) (us )?dollar\b", 0.8),
    (r"\bweak(er)? (us )?dollar\b", -0.8),
    (r"\bd[oó]lar\b(?!\s+(australiano|neozeland[eé]s|canadiense|de hong kong|de singapur|taiwan[eé]s))[^.]{0,30}\b(sube|subi[oó]|gana|avanza|se fortalece|se aprecia|repunta|escala)\b", 1.0),
    (r"\bd[oó]lar\b(?!\s+(australiano|neozeland[eé]s|canadiense|de hong kong|de singapur|taiwan[eé]s))[^.]{0,30}\b(cae|cay[oó]|baja|retrocede|se debilita|se deprecia|pierde|se desploma)\b", -1.0),
    # Política monetaria
    (r"\bhawkish\b|\bhalc[oó]n", 0.8),
    (r"\bdovish\b|\bpaloma", -0.8),
    (r"\b(rate|interest[- ]rate) hikes?\b|\b(raise[sd]?|hike[sd]?|lift(s|ed)?) (interest )?rates\b|\balzas? de (las )?tasas\b|\bsubida de tipos\b", 0.8),
    (r"\b(rate|interest[- ]rate) cuts?\b|\bcut(s|ting)? (interest )?rates\b|\brecortes? de (las )?tasas\b|\bbaja de tipos\b|\brecorte de tipos\b", -0.8),
    (r"\bhigher for longer\b|\bfewer (rate )?cuts\b|\bpushes? back (on )?(rate )?cuts\b", 0.9),
    (r"\bmore (rate )?cuts\b|\bfaster (rate )?cuts\b|\beasing cycle\b|\bquantitative easing\b", -0.7),
    (r"\b(tightening|restrictive policy|pol[ií]tica restrictiva)\b", 0.5),
    # Rendimientos
    (r"\b(treasury )?yields?\b[^.]{0,20}\b(rise|rises|rising|jump|jumps|climb|climbs|surge|surges|spike|higher)\b", 0.6),
    (r"\b(treasury )?yields?\b[^.]{0,20}\b(fall|falls|fell|drop|drops|slide|slides|sink|lower|tumble)\b", -0.6),
    # Datos macro
    (r"\b(hotter|stronger|better)[- ]than[- ]expected\b|\bbeats? (estimates|expectations|forecasts)\b|\bsupera (las )?expectativas\b", 0.6),
    (r"\b(cooler|weaker|softer|worse)[- ]than[- ]expected\b|\bmiss(es|ed)? (estimates|expectations|forecasts)\b|\bpor debajo de (lo )?(esperado|previsto)\b", -0.6),
    (r"\binflation\b[^.]{0,20}\b(accelerat\w*|heats? up|rises|jumps|sticky|hotter)\b|\binflaci[oó]n\b[^.]{0,20}\b(se acelera|repunta|sube)\b", 0.5),
    (r"\binflation\b[^.]{0,20}\b(cool\w*|eases?|slows?|moderat\w*|falls)\b|\binflaci[oó]n\b[^.]{0,20}\b(se modera|baja|cede|se desacelera)\b", -0.5),
    (r"\b(strong|robust|solid|resilient) (jobs|labor|payrolls|economy|hiring|data)\b", 0.5),
    (r"\b(weak|soft|disappointing) (jobs|labor|payrolls|economy|hiring|data)\b|\blayoffs\b|\bdespidos\b", -0.5),
    (r"\bjobless claims\b[^.]{0,20}\b(rise|rises|jump|jumps|climb)\b", -0.4),
    (r"\bjobless claims\b[^.]{0,20}\b(fall|falls|drop|drops|decline)\b", 0.4),
    # Refugio / riesgo
    (r"\bsafe[- ]haven (demand|flows|bid)\b|\bflight to safety\b|\baversi[oó]n al riesgo\b", 0.5),
    (r"\brisk[- ]on\b|\brisk appetite (returns|improves)\b|\bapetito por el riesgo\b", -0.3),
]

# Pares: si USD es la moneda cotizada (EUR/USD), que el par suba es bajista USD.
PAIR_RE = re.compile(
    r"\b(eur|gbp|aud|nzd|usd|jpy|chf|cad|mxn|cnh|cny)\s?/\s?(usd|jpy|chf|cad|mxn|cnh|cny|eur|gbp)\b[^.]{0,30}?"
    r"\b(?:(rise[sd]?|rising|gain(?:s|ed)?|climb(?:s|ed)?|jump(?:s|ed)?|rall(?:y|ies|ied)|advance[sd]?|higher|sube|avanza|gana)"
    r"|(fall(?:s|en)?|fell|drop(?:s|ped)?|slip(?:s|ped)?|slide[sd]?|decline[sd]?|lower|retreat(?:s|ed)?|cae|baja|retrocede))\b",
    re.I,
)

RELEVANCE_RE = re.compile(
    r"dollar|d[oó]lar|greenback|\busd\b|dxy|\bfed\b|fomc|federal reserve|reserva federal|powell|treasur|"
    r"yields?|inflation|inflaci[oó]n|payrolls|jobs|jobless|claims|empleo|cpi|pce|rates?\b|tasas|tipos", re.I)

NEGATION_RE = re.compile(r"\b(not|no|unlikely|won't|didn't|doesn't|sin|descarta)\b", re.I)

COMPILED = [(re.compile(p, re.I), w) for p, w in LEXICON]


@dataclass
class ScoredHeadline:
    title: str
    source: str
    published: datetime | None
    score: float
    matches: list[str]


def score_text(text: str) -> tuple[float, list[str]]:
    total, matches = 0.0, []
    for rx, w in COMPILED:
        for m in rx.finditer(text):
            frag = m.group(0)
            # Negación inmediatamente anterior ("no rate cut") invierte el signo.
            before = text[max(0, m.start() - 15):m.start()]
            sign = -1 if NEGATION_RE.search(before) else 1
            total += sign * w
            matches.append(("¬" if sign < 0 else "") + frag)
    for m in PAIR_RE.finditer(text):
        base, quote, up, down = (g.lower() if g else g for g in m.groups())
        move = 1 if up else -1
        if base == "usd":
            total += 0.8 * move
        elif quote == "usd":
            total -= 0.8 * move
        else:
            continue
        matches.append(m.group(0))
    return math.tanh(total), matches


def fetch_headlines(feeds: dict[str, str] | None = None, timeout: int = 15
                    ) -> tuple[list[dict], dict[str, str]]:
    import feedparser
    import requests

    feeds = feeds or FEEDS
    items, errors = [], {}
    for name, url in feeds.items():
        try:
            resp = requests.get(url, timeout=timeout, headers={"User-Agent": "dxy-sentiment/1.0 (rss reader)"})
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            for e in parsed.entries:
                pub = None
                if getattr(e, "published_parsed", None):
                    pub = datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
                summary = re.sub(r"<[^>]+>", " ", getattr(e, "summary", "") or "")
                items.append({"title": e.get("title", ""), "summary": summary[:400],
                              "source": name, "published": pub, "link": e.get("link")})
        except Exception as exc:
            errors[name] = str(exc)
    return items, errors


FED_RE = re.compile(r"\bfed\b|fomc|federal reserve|reserva federal|powell|waller|williams|"
                    r"jefferson|bowman|barr|cook|goolsbee|logan|daly|hammack|musalem|kashkari|bostic", re.I)

HAWK_DOVE = [(re.compile(p, re.I), w) for p, w in LEXICON
             if any(k in p for k in ("hawkish", "dovish", "hike", "cut", "higher for longer",
                                     "tightening", "easing"))]

_ROBERTA = None


def _fomc_roberta():
    """Clasificador halcón/paloma FOMC-RoBERTa (Shah, Paturi y Chava, ACL 2023).
    Opcional: se activa con DXY_USE_FOMC_ROBERTA=1 y requiere `pip install transformers torch`."""
    global _ROBERTA
    if _ROBERTA is None:
        import os
        _ROBERTA = False
        if os.environ.get("DXY_USE_FOMC_ROBERTA") == "1":
            try:
                from transformers import pipeline
                _ROBERTA = pipeline("text-classification", model="gtfintechlab/FOMC-RoBERTa",
                                    truncation=True)
            except Exception:
                _ROBERTA = False
    return _ROBERTA or None


def fed_tone_scores(texts: list[str]) -> list[float]:
    """+1 = halcón (alcista USD), −1 = paloma (bajista USD)."""
    model = _fomc_roberta()
    if model is not None:
        out = []
        for r in model(texts):
            lab = r["label"].upper()
            sign = 1 if lab in ("LABEL_1", "HAWKISH") else (-1 if lab in ("LABEL_0", "DOVISH") else 0)
            out.append(sign * r["score"])
        return out
    res = []
    for t in texts:
        total = 0.0
        for rx, w in HAWK_DOVE:
            for m in rx.finditer(t):
                before = t[max(0, m.start() - 15):m.start()]
                total += (-w if NEGATION_RE.search(before) else w)
        res.append(math.tanh(total))
    return res


def _weighted_score(df: pd.DataFrame, col: str, min_items: int = 3) -> float | None:
    d = df[df[col].abs() > 0.05]
    if len(d) < min_items:
        return None
    avg = (d[col] * d["peso"]).sum() / d["peso"].sum()
    # avg está en [−1,1]; un promedio de ±0.5 ya es un sesgo muy marcado.
    return 100 * math.tanh(avg * 2.5)


def score_headlines(items: list[dict], half_life_days: float = 2.0, max_age_days: float = 10.0,
                    fed_weight: float = 0.4) -> tuple[float | None, pd.DataFrame, float | None]:
    """Devuelve (puntaje de noticias −100..100, tabla de titulares, tono Fed −100..100).

    El puntaje combina el sesgo direccional general con el tono de la Fed, que se mide
    aparte porque el sentimiento positivo/negativo genérico no captura la postura
    monetaria (Trillion Dollar Words, 2023)."""
    now = datetime.now(timezone.utc)
    rows, seen = [], set()
    for it in items:
        title = (it.get("title") or "").strip()
        key = re.sub(r"\W+", "", title.lower())[:80]
        if not title or key in seen:
            continue
        seen.add(key)
        text = f"{title}. {it.get('summary', '')}"
        if not RELEVANCE_RE.search(text):
            continue
        pub = it.get("published")
        age = (now - pub).total_seconds() / 86400 if pub else max_age_days / 2
        if age > max_age_days:
            continue
        s, matches = score_text(text)
        is_fed = bool(FED_RE.search(text)) or "Fed" in (it.get("source") or "")
        rows.append({"Fecha": pub, "Fuente": it.get("source"), "Titular": title,
                     "Puntaje": s, "Fed": is_fed, "texto": text,
                     "Términos detectados": ", ".join(matches[:4]),
                     "peso": 0.5 ** (max(age, 0) / half_life_days), "link": it.get("link")})
    df = pd.DataFrame(rows)
    if df.empty:
        return None, df, None
    df["Tono Fed"] = 0.0
    if df["Fed"].any():
        df.loc[df["Fed"], "Tono Fed"] = fed_tone_scores(df.loc[df["Fed"], "texto"].tolist())
    df = df.drop(columns="texto").sort_values("Fecha", ascending=False, na_position="last")

    general = _weighted_score(df, "Puntaje")
    fed = _weighted_score(df[df["Fed"]], "Tono Fed", min_items=2)
    if general is None and fed is None:
        return None, df, None
    if general is None:
        return fed, df, fed
    if fed is None:
        return general, df, None
    return (1 - fed_weight) * general + fed_weight * fed, df, fed
