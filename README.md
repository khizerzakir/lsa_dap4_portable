# LSA SAF DAP4 → Climate Cube / Zarr-VIZ / OPeNDAP

**Current primary implementation:** [`lsasaf_unified/`](lsasaf_unified/)

This project investigates server-side spatial subsetting with LSA SAF's DAP4
service, then lazy client-side analysis with PyDAP/Xarray/Dask, with optional
NetCDF4 or Zarr v3 output. The resulting cube may be queried by a dashboard
(Zarr-VIZ) or separately published as DAP4 through Hyrax/THREDDS.

## What is confirmed

- Authorized FAPAR file `2004-02-19` was accessed successfully from LSA SAF via
  PyDAP 3.5.11 + NETRC on Windows.
- Both `xr.open_dataset(..., engine="pydap")` and the explicit
  `PydapDataStore` worked. The datastore is the **default** due to its tested
  performance and control; manual PyDAP remains a benchmark/fallback.
- Regional bbox `[-17.3,12.2,-11.2,16.8]` returned lat=92, lon=122.
- Actual authenticated testing of the *entire consolidated pipeline*, dashboard
  API, Zarr publication and hosted OPeNDAP is **still pending**.

## Choose the correct entry point

| Goal | Entry point |
|---|---|
| Authenticated lazy remote access and analyses | `lsasaf_unified/query.py` |
| Compare manual/native/datastore readers | `lsasaf_unified/benchmark.py` |
| Read source on-demand for dashboard | `lsasaf_unified/dashboard_api.py` |
| Create browser data catalogue | `lsasaf_unified/catalog.py` |
| Export publication NetCDF from local Zarr | `lsasaf_unified/publish.py` |
| VirtualiZarr on existing local NetCDF4 | `lsasaf_unified/virtual_refs.py` |
| Previous HTTP/Wget/CDO/Icechunk experiments | `pilot.py`, root `benchmark.py`, `compare.py` |
| Archived exploratory tests | `test_*.py`, `hsaf_test.py`, `probe_lsasaf.py` |
| Scientific notes and manuscripts | `paper.md`, `scientific_paper.md` |

Older files are retained to preserve the research history; don't mix their
outputs or configuration with the new production-style pipeline.

## Quick start (PowerShell or Linux)

```bash
cd lsasaf_unified
uv venv --python 3.12
uv pip install --link-mode copy -r requirements.txt
# Copy .env.example to .env and supply authorised LSA SAF credentials.
uv run --no-project python benchmark.py --date 2004-02-19 --out first.jsonl
uv run --no-project python query.py --start 2004-02-19 --end 2004-02-21 \
  --mode remote --method datastore --operation statistics --format none
```

For **Windows PowerShell** use a single line for the last command, or PowerShell
backtick continuation instead of Bash `\`. Do not commit `.env`/`NETRC`.

```powershell
uv run --no-project python query.py --start 2004-02-19 --end 2004-02-21 --mode remote --method datastore --operation statistics --format none
```

Outputs are optional: `--format none|nc|zarr`. The library processes month-bounded
batches and keeps no raw/interim raster copies. Zarr v3 output is currently
unsharded; VirtualiZarr is a *separate* reference-only path.

## Documentation

- [Unified implementation README](lsasaf_unified/README.md)
- [Dashboard / Zarr-VIZ integration](lsasaf_unified/docs/DASHBOARD.md)
- [OPeNDAP publication on DestinE](lsasaf_unified/docs/PUBLISHING.md)
- [Research benchmarks and results](lsasaf_unified/docs/EXPERIMENTS.md)

## Safety and scope

Credentials stay on the backend, outside public Git repos and browsers. The
prototype API serializes access, but is **not** production-hardened; add user
authentication, process-isolated jobs, request quotas and public ingress control
before deployment. DAP4 constraint expressions select source data; analytical
operations on the lazy Xarray subset are performed on the client.

LSA SAF official helper (relative file naming and time slots only):
https://gitlab.com/helpdesk.landsaf/lsasaf_data_access/-/blob/main/examples/thredds/thredds_lsasaf_utils.py

Separate Zarr-VIZ frontend:
https://github.com/khizerzakir/Zarr-VIZ
