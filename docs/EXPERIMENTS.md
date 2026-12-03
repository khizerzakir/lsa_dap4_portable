# Reproducible experiments

The repository intentionally retains the older `pilot.py`, `compare.py`,
`benchmark.py` and `lsasaf_unified/experiments/legacy_portable.zip` as *legacy*
baselines. They are NOT production entrypoints. The new primary query is
`lsasaf_unified/query.py`; three readers are implemented in `access.py`.

## Confirmed user observations (not a controlled benchmark)

| Method | Observed total | Observation |
|---|---:|---|
| Manual PyDAP -> Xarray | 1.34–1.74 s | Linux, successful one-day AOI |
| Native Xarray backend | 6.53 s | Windows, successful lazy AOI |
| PyDAP + PydapDataStore | 1.62 s | Windows, successful one-day AOI |

These measurements came from different runs and operating systems; opening/
metadata timings are not directly comparable. Xarray's reported 246 MB is the
**logical decoded size**, not the bytes transferred from the provider. The
regional subset (time=1, lat=92, lon=122) was about 91 KB decoded float64.

## Current experiment

```bash
cd lsasaf_unified
uv run --no-project python benchmark.py --date 2004-02-19 \
  --methods manual native datastore --repeats 3 --out bench.jsonl
```

The benchmark isolates workers in individual processes with a hard timeout and
stops on failures. Keep one worker until the provider's acceptable concurrency
policy is confirmed; past tests encountered `401`, CrowdSec and incomplete DMR
responses. Never retry auth/access blocks or increase concurrency to bypass them.

Record: OS, Python/version lock, provider endpoint/date, AOI, product, variable,
network, time, peak RSS, decoded size, disk bytes and error rate. Existing
benchmark records do NOT provide actual HTTP transfer bytes: measure them
separately before claiming network savings. Numerical hashes are useful but do
not replace tolerance-based checks including coordinates and masks.

## Next controlled matrix

| Study | Access | Processing | Storage |
|---|---|---|---|
| A | HTTP full file + Xarray | AOI subset | NetCDF |
| B | DAP4 manual | AOI subset | NetCDF |
| C | DAP4 datastore | AOI subset | NetCDF |
| D | DAP4 datastore | temporal mean / spatial statistics | None |
| E | DAP4 datastore | AOI subset | Zarr v3 |
| F | Local Zarr | point and AOI time series | None |
| G | Published NetCDF via Hyrax | DAP4 AOI | None |
| H | Direct Zarr browser | MapLibre/CarbonPlan | None |
| I | Existing NetCDF4 | VirtualiZarr references | References only |

The client-side Xarray analytical graph can be defined lazily; arbitrary
statistics are **not executed at the remote LSA SAF DAP4 server**. Keep
CF-decoding, grid consistency, chronological completeness, provider policies
and batch boundaries explicit for research reproducibility.
