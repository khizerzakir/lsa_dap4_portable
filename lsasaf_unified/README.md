# LSA SAF unified DAP4 query and experimentation project

Production default: DAP4 protocol, PyDAP 3.5.11, native Xarray PydapDataStore,
NETRC authentication. The manual and direct native readers remain selectable.
Only the provider naming/scheduling parts of the upstream helper are reused.

## Setup (Windows PowerShell or Linux)

```sh
uv venv
uv pip install -r requirements.txt
```

Activate the virtual environment if necessary. Copy `.env.example` to `.env`
and fill the two existing LSA SAF credentials. For an existing uv-managed project,
use its environment instead and save the exact working dependency versions (`uv pip freeze`).
The dependency list is a starting point, not a fully tested lock file. PyDAP is pinned
because that is the user's tested release. Run `uv pip install --link-mode copy -r requirements.txt`
if Windows hardlink errors occur.

### Optional official helper

Linux:
```sh
curl -fL 'https://gitlab.com/helpdesk.landsaf/lsasaf_data_access/-/raw/main/examples/thredds/thredds_lsasaf_utils.py' -o vendor/thredds_lsasaf_utils.py
```
PowerShell:
```powershell
curl.exe -fL "https://gitlab.com/helpdesk.landsaf/lsasaf_data_access/-/raw/main/examples/thredds/thredds_lsasaf_utils.py" -o vendor/thredds_lsasaf_utils.py
```
The helper is optional, loaded automatically if present. Review and retain the upstream
revision for reproducibility. `lsa_product.file_url()` provides relative paths;
`gen_slot_list()` provides standard slot intervals. The adapter handles day15 itself
for inclusive intervals and modern pandas. No use of full_url() (credentials in URL)
or load_product_slots_domain() (eager loading, default DAP2 workflow).

## First experiment

```sh
uv run python benchmark.py --date 2004-02-19 --out first.jsonl
```

The benchmark starts one process per method with a 90-second timeout and fails closed
on errors. Only metrics are persisted, not rasters. Compare identical date, bbox,
variables and operation; repeat after provider permission. `metadata_s` applies only
to manual/datastore; `open_subset_s` includes coordinate access and selection (and
manual raster loading); `compute_s` is the deferred work; `total_s` is the comparable
end-to-end measure. Peak RSS includes process baseline; decoded bytes are NOT network
bytes. Data hashes are exact checks for data variables only, not a tolerance-based
scientific equivalence test or coordinate comparison. For reductions, floating-point
order may differ. The JSONL records are not a benchmark of actual HTTP transfer.

## Queries and scale-up

```sh
uv run python query.py --start 2004-02-19 --end 2004-02-19 --mode remote
uv run python query.py --start 2004-02-19 --end 2004-02-21 --operation statistics --format none
uv run python query.py --start 2004-02-01 --end 2004-02-29 --operation temporal_mean --format nc
uv run python query.py --start 2004-01-01 --end 2004-12-31 --format zarr
uv run python query.py --product all --start 2004-01-01 --end 2004-12-31 --format zarr
```
Only FAPAR is enabled. Add verified product path, prefix, frequency and variables
to config.yaml; day ranges are inclusive UTC observation slots (for subdaily products
specify final hour explicitly). Only regular 1D lat/lon products supported; exact time
and grid compatibility are checked. Batch size limits the open file count, not total
memory. Start with one day, three days, then a month. Month-bounded batches are
sequential, Dask scheduler is single-threaded, one AOI chunk per date. `request_pause`
is a pause after opening a remote observation; it is not a request-wide rate limiter.
No automatic retries, missing-file skips or fallback on provider authentication errors.
A stalled native batch can still hang the CLI/API; use an external job timeout or
isolated worker in production. Benchmark itself has an external timeout.
For temporal aggregation, each requested month must fit a single batch (partial
months are labelled with actual window). A long date range produces separate monthly
or submonthly outputs, not one monolithic cube. No raw or interim raster storage;
only selected final format. Writes are staged transiently for failure cleanup.
Zarr v3 is unsharded for initial validation; decoded types preserved; no forced packing.
Existing output is not overwritten in normal serial use. `--format none` computes and
prints each batch without a raster file. Analytics operate on the first selected variable;
identity preserves all selected variables. Thresholds require scientific interpretation.

## Local versus remote

`--mode local` never accesses provider; `remote` always uses provider; `auto` checks
registered local data and earlier identity output stores before remote. Auto currently
expects credentials even if the request can be served locally; use local mode for
credential-free offline use. Local data must cover the requested date, variables and
bounding box. `local` config path can point to an existing .nc or .zarr and requires
`local_bbox`. Results from derived operations are not used as identity cache. Keep
source product identifiers/config consistent if reusing saved outputs. Global attrs
from sources may include original footprint information; known stale extent/time
attributes are removed, but review remaining provider-specific metadata before publication.

## Python / dashboard interface

```python
import dask
from query import Client, transform, write
from authentication import auth_scope
c = Client()
dates = c.dates('FAPAR','2004-02-19','2004-02-21')
with auth_scope(c.path.parent / '.env'):
    with c.open_batch('FAPAR', dates, c.cfg['bbox'], 'auto') as ds:
        lazy = transform(ds, 'statistics')
        with dask.config.set(scheduler='single-threaded'):
            result = lazy.compute()
        # OR write(lazy, 'stats.nc', 'nc') instead of compute above
```
Compute/write INSIDE context: remote sessions and authentication must remain alive.
The netrc context is process-global; do not enter it concurrently. The dashboard demo
serializes requests and restricts them to configured AOI; for production mount a
protected persistent NETRC secret, isolate remote workers with hard time limits, and
add authentication/quotas at the API boundary. Do not query DAP4 per map tile.

```sh
uv run uvicorn api_example:app --workers 1 --port 8000
```
Example: `/lsasaf/subset?product=FAPAR&date=2004-02-19&bbox=-17.3,12.2,-11.2,16.8&mode=auto&operation=statistics`
This is a JSON backend prototype, not an actual change to the existing dashboard frontend.

## VirtualiZarr

`virtual_refs.py` is retained from the previous project as a separate optional experiment:
`uv pip install 'virtualizarr[hdf]>=2.8'` then
`uv run python virtual_refs.py existing/day1.nc existing/day2.nc --out refs.json`.
It depends on existing compatible HDF5 NetCDF source files and produces references,
not a transformed DAP4 subset. Remote authenticated byte-range access is not established.
The helper is not tested here and API compatibility depends on installed VirtualiZarr.

## Verification

`uv run pytest -q` runs synthetic tests of date intervals, path generation, subsetting,
statistics, batch boundaries and netrc handling. Original portable pilot retained in
experiments/legacy_portable.zip for historical HTTP/CDO/Icechunk experiments only.
The production reader and benchmark require an authenticated live test; the local
build environment lacks PyDAP, Dask, Zarr and h5netcdf, so those paths were not run.


## Dashboard, publication and updated architecture (Dec 2026)

The independent `Zarr-VIZ` frontend is *not* modified by this repository.
Use `dashboard_api.py` for small JSON point/time-series/statistics responses;
use HTTP(S) Zarr directly in CarbonPlan/MapLibre for raster map layers.

```bash
# From lsasaf_unified/ with a configured .env in this folder or its parent
uv run --no-project uvicorn dashboard_api:app --workers 1 --port 8000
uv run --no-project python catalog.py --id sahel-fapar --title 'Sahel FAPAR' \
  --variable FAPAR --zarr-url 'https://YOUR-SERVER/zarr/fapar.zarr' \
  --out catalog.json
```

For OPeNDAP, first export *one* publication dataset from an existing local
Zarr cube, then publish that `.nc` through Hyrax on an authorised VM:

```bash
uv run --no-project python publish.py data/fapar.zarr public/fapar_200402.nc \
  --variable FAPAR --start 2004-02-01 --end 2004-02-29 \
  --bbox -17.3 12.2 -11.2 16.8
```

Read [docs/DASHBOARD.md](docs/DASHBOARD.md),
[docs/PUBLISHING.md](docs/PUBLISHING.md), and
[docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).
Zarr and DAP4 are independent access protocols; exposing DAP4 from Zarr
requires a compatible server/adapter or a small NetCDF publication copy.
There is no established provider-independent direct DAP4-to-VirtualiZarr
transformation in this prototype.
