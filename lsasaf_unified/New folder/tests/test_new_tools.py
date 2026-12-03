"""Offline tests; no LSA SAF credentials or network needed."""
import json
from pathlib import Path
import subprocess
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_cli(tmp_path):
    out = tmp_path / 'catalog.json'
    subprocess.run([sys.executable, str(ROOT / 'catalog.py'),
        '--id', 'test-fapar', '--title', 'FAPAR', '--variable', 'FAPAR',
        '--zarr-url', 'https://example.org/fapar.zarr', '--out', str(out)],
        check=True, capture_output=True, text=True)
    obj = json.loads(out.read_text())
    assert obj['datasets'][0]['variable'] == 'FAPAR'
    assert obj['datasets'][0]['zarrUrl'].endswith('.zarr')
    with pytest.raises(subprocess.CalledProcessError):
        subprocess.run([sys.executable, str(ROOT / 'catalog.py'),
            '--id', 'test-fapar', '--title', 'FAPAR', '--variable', 'FAPAR',
            '--zarr-url', 'https://example.org/fapar.zarr', '--out', str(out)],
            check=True, capture_output=True, text=True)


def test_export_selective_netcdf(tmp_path):
    pytest.importorskip('zarr')
    pytest.importorskip('h5netcdf')
    import numpy as np
    import xarray as xr
    from publish import export_netcdf
    src = tmp_path / 'source.zarr'
    dst = tmp_path / 'public' / 'subset.nc'
    ds = xr.Dataset({'FAPAR': (('time', 'lat', 'lon'),
                             np.arange(2*4*5).reshape(2, 4, 5).astype('float32'))},
                    coords={'time': np.array(['2004-02-19', '2004-02-20'], dtype='datetime64[ns]'),
                            'lat': [16.8, 16.7, 16.6, 16.5],
                            'lon': [-17.3, -17.2, -17.1, -17.0, -16.9]})
    ds.to_zarr(src, mode='w', zarr_format=3)
    export_netcdf(src, dst, ['FAPAR'], '2004-02-19', '2004-02-19',
                  [-17.25, 16.55, -17.05, 16.75])
    with xr.open_dataset(dst) as actual:
        assert actual.FAPAR.shape == (1, 2, 2)
        assert float(actual.FAPAR.isel(time=0, lat=0, lon=0)) == 6.0
    with pytest.raises(FileExistsError):
        export_netcdf(src, dst, ['FAPAR'])
