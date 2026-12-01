"""Inspect the known HTTP sample, without Bash or CDO."""
from pathlib import Path
from tempfile import TemporaryDirectory
import xarray as xr
from pilot import session
URL='https://datalsasaf.lsasvcs.ipma.pt/PRODUCTS/MSG/MDFAPAR/NETCDF/2004/01/19/NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc'
if __name__=='__main__':
    with TemporaryDirectory() as d, session() as s:
        p=Path(d)/'sample.nc'
        with s.get(URL,stream=True,timeout=120) as r:
            r.raise_for_status()
            with p.open('wb') as f:
                for block in r.iter_content(1024*1024): f.write(block)
        with xr.open_dataset(p,engine='h5netcdf') as ds:
            print(ds)
            for k,v in ds.data_vars.items(): print(k,v.dims,v.shape,v.attrs)
