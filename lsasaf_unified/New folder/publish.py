"""Export ONE publication-ready NetCDF4 from a registered local Zarr cube.

This produces an optional physical publication asset for Hyrax/THREDDS.
It does NOT convert a DAP4 response into a VirtualiZarr reference, and it
never downloads or stores extra raw/intermediate files.

Example:
  python publish.py data/fapar.zarr public/fapar_200402.nc --variable FAPAR \
      --start 2004-02-01 --end 2004-02-29 --bbox -17.3 12.2 -11.2 16.8
"""
from __future__ import annotations

import argparse
from pathlib import Path
import uuid

import xarray as xr
from access import crop, bbox_check


def export_netcdf(source, destination, variables, start=None, end=None, bbox=None):
    src, dst = Path(source), Path(destination)
    if dst.suffix.lower() != '.nc':
        raise ValueError('Publication output must end with .nc')
    if dst.exists():
        raise FileExistsError(f'Publication already exists: {dst}')
    if not src.exists():
        raise FileNotFoundError(f'Local Zarr source not found: {src}')
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.' + uuid.uuid4().hex + '.tmp.nc')
    try:
        with xr.open_zarr(src, consolidated=None) as ds:
            missing = set(variables) - set(ds.data_vars)
            if missing:
                raise KeyError(f'Variable(s) absent from Zarr: {sorted(missing)}')
            selected = ds[list(variables)]
            if start or end:
                if 'time' not in selected.coords:
                    raise ValueError('Selected variables do not contain a time coordinate')
                selected = selected.sel(time=slice(start or None, end or None))
                if selected.sizes.get('time', 0) == 0:
                    raise ValueError('No observations within requested date window')
            if bbox:
                selected = crop(selected, bbox_check(bbox))
            selected.attrs['publication_source'] = 'Zarr climate cube'
            selected.attrs['publication_note'] = (
                'This NetCDF4 is a publication asset; the primary analysis-ready cube remains Zarr.'
            )
            # Write once; no raw or intermediate rasters. The short-lived staged file
            # avoids exposing a partially written .nc to the OPeNDAP server.
            selected.drop_encoding().to_netcdf(tmp, engine='h5netcdf')
        if dst.exists():
            raise FileExistsError(dst)
        tmp.rename(dst)
        return dst
    finally:
        if tmp.exists():
            tmp.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', help='Existing local Zarr cube (.zarr)')
    p.add_argument('destination', help='Final publishable NetCDF (.nc)')
    p.add_argument('--variable', action='append', required=True,
                   help='Repeat for more than one variable')
    p.add_argument('--start')
    p.add_argument('--end')
    p.add_argument('--bbox', type=float, nargs=4, metavar=('WEST','SOUTH','EAST','NORTH'))
    a = p.parse_args()
    result = export_netcdf(a.source, a.destination, a.variable, a.start, a.end, a.bbox)
    print('Publication asset:', result)
    print('Mount this directory read-only in Hyrax and verify the resulting DMR endpoint.')


if __name__ == '__main__':
    main()
