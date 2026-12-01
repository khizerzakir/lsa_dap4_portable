# LSA SAF DAP4 pilot — Windows, Linux and Docker

## 1. Goal and experimental design
Compare full-file HTTP retrieval with DAP4 server-side subsetting, using identical source observations, native grids, spatial bounds, output storage and worker counts. Optional Wget/CDO and HTTP/CDO baselines reproduce the legacy pipeline. The default output is sharded Zarr v3; Icechunk is an optional storage backend, with GeoParquet indexing for both. Do not compare different storage backends as if only the access protocol changed.

## 2. Install
Install uv (https://docs.astral.sh/uv/getting-started/installation/) and extract this ZIP. Open a terminal in the extracted project directory. The following commands are identical in PowerShell, CMD, Bash and WSL; no activation is required.

```text
uv venv --python 3.12
uv pip install -r requirements.txt
uv run --no-project python -c "import xarray,zarr,pydap,geopandas; print(zarr.__version__)"
uv pip freeze
```

Optional Icechunk: `uv pip install -r requirements-icechunk.txt`. If installation or local repository creation fails on native Windows, use WSL2 or Docker for Icechunk, or retain plain Zarr. Native Windows Icechunk compatibility has not been tested here. Use the same backend for all benchmark methods.

Create `.env` by copying `.env.example` using File Explorer or your editor. Set `LSASAF_USERNAME` and `LSASAF_PASSWORD`. Do not share or commit this file. Restrict its permissions to your account. The Python scripts load it automatically.

## 3. Inspect the known FAPAR observation

```text
uv run --no-project python inspect_sample.py
```

This downloads the known HTTP file to a temporary directory, prints its Xarray metadata and deletes it. Source:
https://datalsasaf.lsasvcs.ipma.pt/PRODUCTS/MSG/MDFAPAR/NETCDF/2004/01/19/NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc

Find the scientific variable name, latitude/longitude coordinates, units and scale factors. The pilot expects 1-D lat/lon coordinates and only singleton extra dimensions. Projected or curvilinear grids require a separate adapter.

## 4. One-day HTTP smoke test
Edit `config.yaml`: change month to `2004-01`, set FAPAR's `variable` to the actual name printed by inspection. Keep bbox [-17.3,12.2,-11.2,16.8]. Create `sample_assets.csv` with:

```csv
product,date,dap4_url,http_url
FAPAR,2004-01-19,,https://datalsasaf.lsasvcs.ipma.pt/PRODUCTS/MSG/MDFAPAR/NETCDF/2004/01/19/NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc
```

```text
uv run --no-project python pilot.py run --assets sample_assets.csv --method http --workers 1 --out runs/sample_http
```

This does not require Wget, CDO, Docker or Icechunk. It streams the full NetCDF to temporary disk, clips with Xarray, writes Zarr and removes the raw file. Output directories must not already exist.

## 5. Discover and verify DAP4
The HTTP archive is not a DAP4 endpoint. Follow https://gitlab.com/helpdesk.landsaf/lsasaf_data_access and locate the matching THREDDS catalogue. The catalogue must advertise DAP4 and HTTPServer for matched files. The discovery script expects an XML catalogue with direct dataset entries (not recursive catalogRefs); manually populate CSV for other catalogue structures. Do not guess DAP4 URLs or relabel DAP2.

```text
uv run --no-project python pilot.py discover --catalog FAPAR=ACTUAL_XML_CATALOG_URL
```

Alternatively add the actual DAP4 URL (HTTPS, without .dmr) to the sample CSV. Probe:

```text
uv run --no-project python pilot.py probe --assets sample_assets.csv
uv run --no-project python pilot.py run --assets sample_assets.csv --method dap4 --workers 1 --out runs/sample_dap4
uv run --no-project python compare.py runs/sample_http runs/sample_dap4 FAPAR
```

Probe checks DMR XML and reads sample values. A 401/403 suggests access restrictions; 404 may mean a wrong endpoint or unsupported DAP4. Ask the provider for a DAP4 example if none is advertised. The pilot does not silently fall back. The known HTTP URL has previously been verified; live DAP4 remains unverified.

## 6. Monthly benchmark
Restore month `2015-06` or choose another verified month. Set the actual variable names for FAPAR, LAI, METREF in config.yaml. Fill assets.csv with matched HTTP and DAP4 URLs, one row per product and date. Verify the dates against the actual expected product cadence and check missing dates manually; the script rejects duplicate dates but does not guarantee complete coverage. Keep the same manifest for every run.

```text
uv run --no-project python benchmark.py --methods http dap4 --workers 1 4 8 --repeats 3 --prefix june_zarr
```

Each run is a fresh Python process, in a reproducibly shuffled order. Default = 18 runs. For a smaller smoke test use `--workers 1 --repeats 1`. For Icechunk add `--storage icechunk --prefix june_icechunk`. Use unique prefixes for new experiments. `runs/summary.csv` includes all completed runs in runs/, including previous experiments: filter by prefix and storage. Validate values and coordinates for each product before interpreting timings.

## 7. Legacy Wget/CDO baseline
On Ubuntu/WSL2 install `sudo apt install wget cdo`. Native Windows users can use Docker or WSL2; the optional commands require genuine GNU wget and CDO executables on PATH. The pure Python HTTP method does not require them.

```text
uv run --no-project python benchmark.py --methods wget http-cdo http dap4 --workers 1 4 8 --repeats 3 --prefix legacy_zarr
```

Methods: wget = Wget + CDO; http-cdo = requests streaming + CDO; http = requests streaming + Xarray; dap4 = PyDAP + Xarray. The CDO baseline clips but does not regrid. The HTTP vs DAP4 pair isolates access method more closely. Run comparisons within the same OS, machine, network and storage backend. Record versions and worker counts.

## 8. Docker (Windows or Linux)
Install Docker Desktop (Windows, Linux containers) or Docker Engine + Compose (Linux). Create .env before running. The container includes Wget, CDO and Icechunk.

```text
docker compose build
docker compose run --rm --entrypoint python pilot inspect_sample.py
docker compose run --rm pilot probe
docker compose run --rm --entrypoint python pilot benchmark.py --methods wget http-cdo http dap4 --workers 1 4 8 --repeats 3 --storage icechunk --prefix docker_icechunk
```

`runs/`, `assets.csv` and `config.yaml` are bind-mounted. Docker runs on Linux even on Windows; don't mix its timings with native Windows timings without labelling the environment. For a custom sample CSV, copy its contents into the mounted assets.csv or add a bind mount. Rebuild after code changes. Credentials are excluded from the build context.

## 9. Storage and parallelism
Each product has a separate group and native coordinates. Default float32, Zstd level 5, inner chunks (1,128,128), shards (8,256,256). Eight dates are fetched in parallel batches with a coordinated writer; workers above eight cannot increase concurrent dates in a batch. These are starting parameters, not measured optima. The final store is `cube.zarr` or `repo` (Icechunk). `index.parquet` contains footprint, date, product, array path, time index, storage type, relative store path and snapshot ID (null for plain Zarr).

Read a plain store:

```python
import xarray as xr
import geopandas as gpd
idx = gpd.read_parquet('runs/sample_http/index.parquet')
ds = xr.open_zarr('runs/sample_http/cube.zarr', group='FAPAR', consolidated=False)
print(ds)
```

Read Icechunk (replace path with your run):

```python
import icechunk
import xarray as xr
repo = icechunk.Repository.open(icechunk.local_filesystem_storage('runs/icechunk_run/repo'))
session = repo.readonly_session('main')
ds = xr.open_zarr(session.store, group='FAPAR', consolidated=False)
```

GeoParquet indexes logical daily slices, not physical chunk byte offsets. For historical reproducibility use the indexed snapshot rather than a mutable branch head when reopening a versioned repository.

## 10. Metrics and limitations
`metrics.json` contains wall time, read and write batch time, sampled process-tree RSS, sampled temporary disk usage and final store bytes (`repo_bytes` for either backend). Sampling can miss short peaks; process RSS can double-count shared pages. Exact network bytes are not measured. Record the OS, machine, network, provider and package versions. Use repeated trials and compare median runtime and memory only after validating output equality. Live ingestion, Docker builds and native Windows execution have not been tested in this environment. No performance gains are claimed. DAP4 availability is the main external blocker.
