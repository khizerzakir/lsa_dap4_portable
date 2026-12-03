"""Small map/dashboard API for Zarr-VIZ.

This is a SERIAL research prototype: use one uvicorn worker. Remote IO happens
through the same native PyDAP/Xarray datastore as the CLI. Keep authentication
outside browser requests; NEVER return provider credentials or full source URLs.
"""
from __future__ import annotations

import os
import threading
from contextlib import nullcontext

import dask
import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from access import bbox_check
from authentication import auth_scope
from query import Client, transform, contains

app = FastAPI(title="Sahel Climate Cube API", version="0.2.0")
_origins = [s.strip() for s in os.getenv("DASHBOARD_ORIGINS", "").split(",") if s.strip()]
if _origins:
    app.add_middleware(CORSMiddleware, allow_origins=_origins,
                       allow_methods=["GET"], allow_headers=["*"])

_client = Client(os.getenv("LSASAF_CONFIG", os.path.join(os.path.dirname(__file__), "config.yaml")))
_lock = threading.Lock()
_MAX_SLOTS = int(os.getenv("DASHBOARD_MAX_SLOTS", "31"))
_MAX_CELLS = int(os.getenv("DASHBOARD_MAX_CELLS", "20000"))


def _python(values):
    arr = np.asarray(values)
    if np.issubdtype(arr.dtype, np.datetime64):
        return np.datetime_as_string(arr, unit="s").tolist()
    if np.issubdtype(arr.dtype, np.number):
        # JSON cannot represent nonfinite values.
        return np.where(np.isfinite(arr), arr, None).tolist()
    return arr.tolist()


def _run_context(mode):
    return nullcontext() if mode == "local" else auth_scope(_client.path.parent / ".env")


def _check(product, mode, start, end, bbox):
    if product not in _client.cfg["products"]:
        raise ValueError(f"Unknown product {product}")
    if mode not in ("auto", "local", "remote"):
        raise ValueError("Invalid source mode")
    box = bbox_check(bbox)
    if not contains(bbox_check(_client.cfg["bbox"]), box):
        raise ValueError("AOI outside published service coverage")
    dates = _client.dates(product, start, end)
    if not 1 <= len(dates) <= _MAX_SLOTS:
        raise ValueError(f"Query must contain 1 to {_MAX_SLOTS} observation slots")
    return dates, box


def _safe_call(fn):
    if not _lock.acquire(blocking=False):
        raise HTTPException(503, "Another query is active; retry later")
    try:
        return fn()
    except (ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, "Local observation not available") from exc
    except Exception as exc:
        # Internal exceptions, credentials and provider URLs stay in server logs.
        raise HTTPException(502, "Provider or processing error") from exc
    finally:
        _lock.release()


@app.get("/health")
def health():
    return {"status": "ok", "service": "climate-cube", "remote_tested": False}


@app.get("/catalog")
def catalog():
    return {
        "bbox": _client.cfg["bbox"],
        "products": [
            {"id": name, "variables": spec["variables"], "frequency": spec["frequency"]}
            for name, spec in _client.cfg["products"].items()
        ],
        "sources": ["auto", "local", "remote"],
        "formats": ["json", "netcdf", "zarr"],
    }


@app.get("/point")
def point(product: str = "FAPAR", date: str = "2004-02-19",
          lon: float = Query(..., ge=-180, le=180),
          lat: float = Query(..., ge=-90, le=90), mode: str = "auto"):
    """Return the nearest cell value and its real grid coordinate."""
    def work():
        # Small bbox avoids fetching the whole configured region for one point.
        epsilon = 0.11  # degrees; accommodates tested 0.05-degree grid only
        allowed = _client.cfg["bbox"]
        box = (max(allowed[0], lon - epsilon), max(allowed[1], lat - epsilon),
               min(allowed[2], lon + epsilon), min(allowed[3], lat + epsilon))
        if not (box[0] <= lon <= box[2] and box[1] <= lat <= box[3]):
            raise ValueError("Point outside service coverage")
        dates, box = _check(product, mode, date, date, box)
        with _run_context(mode):
            with _client.open_batch(product, dates, box, mode) as ds:
                value = ds[_client.cfg["products"][product]["variables"][0]].sel(
                    lat=lat, lon=lon, method="nearest")
                with dask.config.set(scheduler="single-threaded"):
                    value = value.compute()
                return {
                    "product": product,
                    "time": _python(value.time.values),
                    "lon": float(value.lon.values),
                    "lat": float(value.lat.values),
                    "value": _python(value.values),
                    "units": value.attrs.get("units", ""),
                    "source": ds.attrs.get("access_sources", "unknown"),
                }
    return _safe_call(work)


@app.get("/timeseries")
def timeseries(product: str = "FAPAR", start: str = "2004-02-19",
               end: str = "2004-02-21", lon: float = Query(..., ge=-180, le=180),
               lat: float = Query(..., ge=-90, le=90), mode: str = "auto"):
    """One response for a chart, not 12 separate browser requests."""
    def work():
        epsilon = 0.11
        allowed = _client.cfg["bbox"]
        box = (max(allowed[0], lon - epsilon), max(allowed[1], lat - epsilon),
               min(allowed[2], lon + epsilon), min(allowed[3], lat + epsilon))
        if not (box[0] <= lon <= box[2] and box[1] <= lat <= box[3]):
            raise ValueError("Point outside service coverage")
        dates, box = _check(product, mode, start, end, box)
        with _run_context(mode):
            with _client.open_batch(product, dates, box, mode) as ds:
                variable = _client.cfg["products"][product]["variables"][0]
                series = ds[variable].sel(lat=lat, lon=lon, method="nearest")
                with dask.config.set(scheduler="single-threaded"):
                    series = series.compute()
                return {
                    "product": product,
                    "time": _python(series.time.values),
                    "values": _python(series.values),
                    "lon": float(series.lon.values),
                    "lat": float(series.lat.values),
                    "units": series.attrs.get("units", ""),
                    "source": ds.attrs.get("access_sources", "unknown"),
                }
    return _safe_call(work)


@app.get("/statistics")
def statistics(product: str = "FAPAR", start: str = "2004-02-19",
               end: str = "2004-02-21", bbox: str = "-17.3,12.2,-11.2,16.8",
               mode: str = "auto"):
    """Area-weighted summary per observation; no raster cells returned."""
    def work():
        dates, box = _check(product, mode, start, end, bbox.split(","))
        with _run_context(mode):
            with _client.open_batch(product, dates, box, mode) as ds:
                out = transform(ds, "statistics")
                with dask.config.set(scheduler="single-threaded"):
                    out = out.compute()
                return {
                    "time": _python(out.time.values),
                    "statistics": {k: _python(v.values) for k, v in out.data_vars.items()},
                    "source": ds.attrs.get("access_sources", "unknown"),
                    "bbox": box,
                }
    return _safe_call(work)


@app.get("/subset")
def subset(product: str = "FAPAR", date: str = "2004-02-19",
           bbox: str = "-17.3,12.2,-11.2,16.8", mode: str = "auto"):
    """Small JSON subset ONLY for prototyping; render large rasters from Zarr."""
    def work():
        dates, box = _check(product, mode, date, date, bbox.split(","))
        with _run_context(mode):
            with _client.open_batch(product, dates, box, mode) as ds:
                variable = _client.cfg["products"][product]["variables"][0]
                a = ds[variable]
                if a.sizes.get("lat", 1) * a.sizes.get("lon", 1) > _MAX_CELLS:
                    raise ValueError("Subset too large for JSON; use Zarr map layer")
                with dask.config.set(scheduler="single-threaded"):
                    a = a.compute()
                return {
                    "time": _python(a.time.values),
                    "lat": _python(a.lat.values),
                    "lon": _python(a.lon.values),
                    "values": _python(a.values),
                    "units": a.attrs.get("units", ""),
                    "source": ds.attrs.get("access_sources", "unknown"),
                }
    return _safe_call(work)
