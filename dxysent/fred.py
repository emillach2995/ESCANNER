"""Descarga de series de FRED con caché local en disco."""
from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

API_URL = "https://api.stlouisfed.org/fred/series/observations"
GRAPH_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"  # sin clave
CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_TTL_HOURS = 12


class FredError(RuntimeError):
    pass


def get_api_key() -> str | None:
    key = os.environ.get("FRED_API_KEY")
    if key:
        return key.strip()
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("FRED_API_KEY="):
                value = line.split("=", 1)[1].strip().strip('"').strip("'")
                if value and value != "tu_clave_aqui":
                    return value
    return None


def _cache_path(series_id: str) -> Path:
    return CACHE_DIR / f"{series_id}.csv"


def _fetch_keyless(series_id: str, start: str) -> list[dict]:
    import io
    # Ojo: un User-Agent "de navegador" falso hace que FRED retenga la conexión.
    resp = requests.get(GRAPH_URL, params={"id": series_id, "cosd": start}, timeout=(10, 60))
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df.columns = ["date", "value"]
    return [{"date": d, "value": str(v)} for d, v in zip(df["date"], df["value"])]


def fetch_series(series_id: str, api_key: str | None, start: str = "1995-01-01",
                 use_cache: bool = True) -> pd.Series:
    path = _cache_path(series_id)
    if use_cache and path.exists() and time.time() - path.stat().st_mtime < CACHE_TTL_HOURS * 3600:
        df = pd.read_csv(path, parse_dates=["date"], index_col="date")
        return df["value"].rename(series_id)

    params = {"series_id": series_id, "api_key": api_key, "file_type": "json",
              "observation_start": start}
    last_err = None
    for attempt in range(3):
        try:
            if not api_key:
                obs = _fetch_keyless(series_id, start)
                break
            resp = requests.get(API_URL, params=params, timeout=30)
            if resp.status_code == 400:
                raise FredError(f"{series_id}: {resp.json().get('error_message', resp.text)}")
            resp.raise_for_status()
            obs = resp.json()["observations"]
            break
        except FredError:
            raise
        except Exception as exc:  # red, 429, 5xx
            last_err = exc
            time.sleep(1.5 * (attempt + 1))
    else:
        raise FredError(f"{series_id}: no se pudo descargar ({last_err})")

    values = {pd.Timestamp(o["date"]): float(o["value"]) for o in obs
              if o["value"] not in (".", "", "nan", "NaN")}
    s = pd.Series(values, name=series_id, dtype=float).sort_index()
    s.index.name = "date"
    CACHE_DIR.mkdir(exist_ok=True)
    s.rename("value").to_frame().to_csv(path)
    return s


def fetch_many(series_ids: list[str], api_key: str | None, use_cache: bool = True
               ) -> tuple[dict[str, pd.Series], dict[str, str]]:
    """Descarga en paralelo. Devuelve (series, errores)."""
    data, errors = {}, {}

    def _one(sid):
        try:
            return sid, fetch_series(sid, api_key, use_cache=use_cache), None
        except Exception as exc:
            return sid, None, str(exc)

    with ThreadPoolExecutor(max_workers=4) as pool:  # FRED limita ~120 req/min
        for sid, s, err in pool.map(_one, series_ids):
            if err:
                errors[sid] = err
            else:
                data[sid] = s
    return data, errors
