import sys,json,csv
from pathlib import Path
import xarray as xr,numpy as np

def open_group(p,g):
    if (p/'cube.zarr').exists(): return xr.open_zarr(str(p/'cube.zarr'),group=g,consolidated=False)
    import icechunk
    repo=icechunk.Repository.open(icechunk.local_filesystem_storage(str(p/'repo')))
    return xr.open_zarr(repo.readonly_session('main').store,group=g,consolidated=False)
if __name__=='__main__':
    paths=sorted(Path('runs').glob('*/metrics.json')); rows=[json.loads(p.read_text())|{'run':p.parent.name} for p in paths]
    if rows:
        with open('runs/summary.csv','w') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    if len(sys.argv)==4:
        a,b,g=sys.argv[1:]; x,y=xr.align(open_group(Path(a),g),open_group(Path(b),g),join='exact'); np.testing.assert_allclose(x.data.values,y.data.values,rtol=1e-6,atol=1e-6,equal_nan=True); print('Values and coordinates match')
