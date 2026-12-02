"""Remote readers; keep the context open until compute/write completes."""
from contextlib import contextmanager
import time
import numpy as np
import xarray as xr
import pandas as pd
import requests
from authentication import credentials

METHODS=('datastore','native','manual')

def bbox_check(bbox):
    w,s,e,n=map(float,bbox)
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError('Expected west south east north, no antimeridian crossing')
    return w,s,e,n

def indices(coord,low,high):
    a=np.asarray(coord)
    if a.ndim != 1 or not (np.all(np.diff(a)>0) or np.all(np.diff(a)<0)):
        raise ValueError('Expected monotonic geographic 1D grid')
    idx=np.flatnonzero((a>=low)&(a<=high))
    if not idx.size: raise ValueError('Empty spatial selection')
    return slice(int(idx[0]),int(idx[-1])+1)

def crop(ds,bbox):
    w,s,e,n=bbox_check(bbox)
    return ds.isel(lat=indices(ds.lat.values,s,n),lon=indices(ds.lon.values,w,e))

def select(ds,variables,date,bbox):
    if 'time' not in ds.coords or pd.Timestamp(date).to_datetime64() not in ds.time.values:
        raise ValueError('Requested observation missing from dataset')
    out=crop(ds[list(variables)].sel(time=[pd.Timestamp(date).to_datetime64()]),bbox)
    for name in variables:
        if set(out[name].dims) != {'time','lat','lon'}: raise ValueError(f'Unsupported dimensions: {name}')
    return out

@contextmanager
def remote(url,variables,date,bbox,method='datastore',timeout=30,metrics=None):
    from pydap.client import open_url
    from pydap.net import create_session
    from xarray.backends import PydapDataStore
    if method not in METHODS: raise ValueError(method)
    metrics={} if metrics is None else metrics
    t=time.perf_counter()
    if method=='manual':
        auth=credentials()
        with requests.Session() as session:
            session.auth=auth
            r=open_url(url,protocol='dap4',session=session,get_kwargs={'auth':auth},timeout=timeout)
            metrics['metadata_s']=time.perf_counter()-t
            coords=xr.Dataset(coords={k:(k,np.asarray(r[k][:].data),dict(r[k].attributes)) for k in ('lat','lon','time')})
            decoded=xr.decode_cf(coords); w,s,e,n=bbox_check(bbox)
            ys=indices(decoded.lat.values,s,n); xs=indices(decoded.lon.values,w,e)
            data={}
            for k in variables:
                v=r[k]; attrs=dict(v.attributes); attrs.pop('grid_mapping',None)
                if tuple(v.shape)!=(coords.sizes['time'],coords.sizes['lat'],coords.sizes['lon']): raise ValueError('Unsupported grid')
                data[k]=(('time','lat','lon'),np.asarray(v[:,ys,xs].data),attrs)
            ds=xr.decode_cf(xr.Dataset(data,coords=coords.isel(lat=ys,lon=xs).coords))
            metrics['open_subset_s']=time.perf_counter()-t
            yield select(ds,variables,date,bbox)
        return
    with create_session() as session:
        kwargs=dict(decode_coords='all',cache=False)
        if method=='datastore':
            r=open_url(url,protocol='dap4',session=session,timeout=timeout)
            metrics['metadata_s']=time.perf_counter()-t
            store=PydapDataStore(r,protocol='dap4')
            ds=xr.open_dataset(store,engine='store',**kwargs)
        else:
            ds=xr.open_dataset(url.replace('https://','dap4://',1),engine='pydap',backend_kwargs={'session':session,'timeout':timeout},**kwargs)
        with ds:
            sub=select(ds,variables,date,bbox)
            metrics['open_subset_s']=time.perf_counter()-t
            yield sub.chunk({'time':1,'lat':-1,'lon':-1})
