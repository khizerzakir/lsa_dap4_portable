# Zarr-VIZ integration: cloud-native climate cube

Frontend: https://github.com/khizerzakir/Zarr-VIZ

The existing `src/main.ts` uses CarbonPlan's demo Zarr source, a hardcoded
`climate` variable and selector `{band: 'tavg', month: 1}`. It is a working
prototype, **not** yet a generic reader for arbitrary Xarray-produced Zarr stores.
Do not replace it without first inspecting metadata, dimension order, coordinate
values, codec support and the browser-side `@carbonplan/zarr-layer` API.

## Separation of responsibilities

- **Zarr-VIZ frontend:** MapLibre + `@carbonplan/zarr-layer` for already
  published, browser-readable Zarr raster chunks and a time slider.
- **FastAPI (`dashboard_api.py`):** access to original source via the authenticated
  DAP4/PyDAP/Xarray datastore, local NetCDF/Zarr where coverage is available,
  point time series and regional statistics.
- **OPeNDAP server:** scientific DAP4 endpoints for published NetCDF (see
  [PUBLISHING.md](PUBLISHING.md)); no raster tiles from DAP4 per map tile.

## Start a prototype backend

In the `lsasaf_unified/` directory, with dependencies installed and `.env`
containing authorised source credentials:

```bash
# Development only. One worker because NETRC is process-wide and remote
# access is currently sequential.
uv run --no-project uvicorn dashboard_api:app --host 127.0.0.1 --port 8000 --workers 1
```

Cross-origin development uses explicit allowed origins; set `DASHBOARD_ORIGINS`
to `http://localhost:5173` (or comma-separated trusted origins). Do not use `*`
with private datasets. The API does not include user auth; protect it behind a
reverse proxy before any public deployment.

### HTTP API

```text
GET /health
GET /catalog
GET /point?product=FAPAR&date=2004-02-19&lat=14.5&lon=-15.3
GET /timeseries?product=FAPAR&start=2004-02-19&end=2004-02-21&lat=14.5&lon=-15.3
GET /statistics?product=FAPAR&start=2004-02-19&end=2004-02-21&bbox=-17.3,12.2,-11.2,16.8
GET /subset?product=FAPAR&date=2004-02-19&bbox=-17.3,12.2,-11.2,16.8
```

`mode=auto|local|remote` is optional (default `auto`).

`/point` and `/timeseries` return the nearest grid-cell coordinates and value(s).
`/statistics` computes a latitude-weighted spatial mean/std/min/max over the
requested region, per observation. `/subset` is **only for small JSON grids**;
its default ceiling is 20,000 cells. Serving a whole raster or map tiles as JSON
is inefficient. `DASHBOARD_MAX_SLOTS` defaults to 31 and `DASHBOARD_MAX_CELLS`
to 20000; validation is per request.

All endpoints share a nonblocking lock and return HTTP 503 when another query is
running. Do not deploy with more than one Uvicorn worker unless replacing the
process-global `NETRC` strategy and adding a true shared rate limiter; different
workers would not share the lock. Remote timeouts at the PyDAP layer are not a
hard request deadline; isolate provider jobs in production.

## Browser catalogue

Generate a `catalog.json` file for a physically published Zarr URL:

```bash
uv run --no-project python catalog.py --id sahel-fapar --title 'Sahel FAPAR' \
  --variable FAPAR \
  --zarr-url 'https://YOUR-DOMAIN/zarr/fapar.zarr' \
  --api-url 'https://YOUR-DOMAIN/api' \
  --units '1' --vmin 0 --vmax 1 \
  --out catalog.json
```

URLs are examples only. This command makes metadata; it does not upload data,
validate network access or automatically connect Zarr-VIZ. Copy the file to
`Zarr-VIZ/public/catalog.json` and adapt the frontend to load and use its entries.

## Frontend integration checklist

1. Fetch `/catalog.json` and show a dataset/variable dropdown.
2. Open the selected Zarr URL using `@carbonplan/zarr-layer` and map its actual
   dimension names (e.g. `time,lat,lon`) to the library's selector. Inspect the
   exact metadata before replacing `{band:'tavg',month:1}`.
3. Generate time controls from the cube's real temporal coordinate; don't assume
   12 month-of-year bands.
4. Use the existing MapLibre point-click handler to call `/timeseries` once,
   rather than requesting each date in a browser loop.
5. Add polygon drawing as an optional *server-side* operation, applying xvec or
   exactextract to the subset. The current backend has not implemented zonal
   polygons yet; do not advertise that as complete.
6. Test Zarr v3 codecs/sharding, CORS, authentication and browser render speed.
   CarbonPlan's zarr-layer supports Zarr v2/v3, but your selected codecs and
   organization require a compatibility test.
7. For multi-resolution maps, evaluate overviews/pyramids or tile serving;
   avoid making one remote DAP4 query for each map tile.

## Existing app files to update (separate Zarr-VIZ repository)

- `src/main.ts`: replace demo `ZARR_SOURCE`, `VARIABLE`, `DEFAULT_SELECTOR`,
  and fixed `CLIM` with a catalogue-driven layer configuration.
- `src/panel.ts`: add dataset/time/AOI control with backend status.
- `src/chart.ts`: make labels, units and time values dynamic.
- `src/style.css`: implement responsive map-first layout.

This repository supplies the backend and a JSON catalogue generator; **it does
not change the separate Zarr-VIZ GitHub repository**.
