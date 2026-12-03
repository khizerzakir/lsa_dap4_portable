# Applying this update to `khizerzakir/lsa_dap4_portable`

This is an **overlay** of changed/new files, not a replacement copy of the
entire repository. No existing experiments, paper drafts or source code files
are deleted. The GitHub integration was able to READ the live repository,
but CREATE BRANCH returned `403 Resource not accessible by integration`.
Nothing was pushed or merged on GitHub.

## Windows PowerShell

```powershell
cd C:\Users\b1113715\Downloads\lsa_dap4_portable
git status --short
git switch -c feature/unified-cube-dashboard-opendap
Expand-Archive -LiteralPath "C:\PATH\TO\lsa_dap4_update_overlay.zip" -DestinationPath . -Force
git status --short
git diff --check
git diff --stat
cd lsasaf_unified
uv run --no-project python -m pytest -q
cd ..
git add README.md .gitignore APPLY_UPDATE.md lsasaf_unified
# Review `git diff --cached` before committing.
git diff --cached --stat
git commit -m "Unify DAP4 access with dashboard API and OPeNDAP publication"
git push -u origin feature/unified-cube-dashboard-opendap
```

If you have uncommitted work, commit or stash it BEFORE applying the overlay.
Do not overwrite a newer local version of the same files without reviewing
changes. Prefer to open a PR from this branch into `master` and review it.

## Linux

```bash
cd ~/scientific_contributions/lsa_dap4_portable
git status --short
git switch -c feature/unified-cube-dashboard-opendap
unzip -o /path/to/lsa_dap4_update_overlay.zip -d .
git diff --check
cd lsasaf_unified
uv run --no-project python -m pytest -q
cd ..
git add README.md .gitignore APPLY_UPDATE.md lsasaf_unified
git diff --cached --stat
git commit -m "Unify DAP4 access with dashboard API and OPeNDAP publication"
git push -u origin feature/unified-cube-dashboard-opendap
```

## Contents of the overlay

- Root `README.md`: canonical entry point, experimental vs production files.
- Root `.gitignore`: ignore secrets, Python caches, generated raster/output.
- `lsasaf_unified/authentication.py`: accept `.env` at package or repo root.
- `lsasaf_unified/README.md`: dashboard/publication commands.
- `lsasaf_unified/dashboard_api.py`: bounded JSON backend for Zarr-VIZ.
- `lsasaf_unified/catalog.py`: produce browser catalogue entries.
- `lsasaf_unified/publish.py`: export a selected single NetCDF4 publication asset.
- `lsasaf_unified/docs/*.md`: dashboard integration, Hyrax/DestinE, experiments.
- `lsasaf_unified/tests/test_new_tools.py`: offline catalogue and optional
  Zarr-to-NetCDF round-trip test.

## Status

Offline: `6 passed, 1 skipped` in the available test environment. The skipped
round-trip requires local `zarr` and `h5netcdf` installations. There was no
live provider fetch, no deployment, no direct CarbonPlan Zarr rendering test,
and no GitHub write. The original verified Windows/Linux remote retrieval
results remain the source of confidence for datastore authentication.
