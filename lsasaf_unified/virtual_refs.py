"""Optional reference-only path for EXISTING local NetCDF4/HDF5 files.
Does not fetch DAP4, calculate derived arrays or create raster copies.
"""
import argparse
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sources',nargs='+'); p.add_argument('--out',required=True)
    a=p.parse_args(); out=Path(a.out)
    if out.exists(): raise FileExistsError(out)
    from virtualizarr import open_virtual_mfdataset
    from virtualizarr.parsers import HDFParser
    from obspec_utils.registry import ObjectStoreRegistry
    from obstore.store import LocalStore
    paths=[Path(s).resolve() for s in a.sources]
    if not all(s.is_file() for s in paths): raise FileNotFoundError('All source files must already exist')
    registry=ObjectStoreRegistry({'file:///':LocalStore()})
    ds=open_virtual_mfdataset([s.as_uri() for s in paths],registry=registry,parser=HDFParser(),combine='nested',concat_dim='time',data_vars='minimal',coords='minimal',compat='equals',join='exact',loadable_variables=['time','lat','lon'])
    out.parent.mkdir(parents=True,exist_ok=True)
    ds.vz.to_kerchunk(str(out),format='json')
    print(ds)
    print('References:',out)

if __name__=='__main__': main()
