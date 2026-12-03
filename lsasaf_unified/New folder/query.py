"""Unified query, analysis and exclusive optional output; no intermediate raster files."""
import argparse
from contextlib import ExitStack, contextmanager, nullcontext
import hashlib
import json
from pathlib import Path
import shutil
import time
import uuid
import numpy as np
import pandas as pd
import xarray as xr
import yaml
from authentication import auth_scope
from products import slots,url,helper
from access import remote,select,bbox_check,METHODS
from analytics import analyse

OPS=('identity','mean','std','temporal_mean','temporal_std','threshold_fraction','statistics')

def contains(a,b):
    return a[0]<=b[0] and a[1]<=b[1] and a[2]>=b[2] and a[3]>=b[3]

class Client:
    def __init__(self,config='config.yaml'):
        self.path=Path(config).resolve(); self.cfg=yaml.safe_load(self.path.read_text()); self.official=helper()
    def dates(self,product,start,end):
        return slots(start,end,self.cfg['products'][product]['frequency'],self.official)
    def output(self): return self.path.parent/self.cfg.get('output_dir','output')
    def local_candidates(self,product,spec):
        if spec.get('local'):
            yield self.path.parent/spec['local'],spec.get('local_bbox')
        for p in sorted((self.output()/product).glob('*_identity_*')):
            if p.suffix in ('.nc','.zarr'): yield p,None
    @contextmanager
    def open_day(self,product,date,bbox,mode='auto',method=None,metrics=None):
        if mode not in ('local','remote','auto'): raise ValueError(mode)
        spec=self.cfg['products'][product]; variables=spec['variables']; bbox=bbox_check(bbox)
        if mode!='remote':
            for p,coverage in self.local_candidates(product,spec):
                if not p.exists(): continue
                opener=xr.open_zarr(p,chunks=None) if p.suffix=='.zarr' else xr.open_dataset(p)
                with opener as ds:
                    box=coverage if coverage is not None else ds.attrs.get('requested_bbox')
                    if box is None or not contains(bbox_check(box),bbox): continue
                    if not set(variables)<=set(ds.data_vars) or 'time' not in ds.coords or pd.Timestamp(date).to_datetime64() not in ds.time.values: continue
                    yield select(ds,variables,date,bbox).chunk({'time':1,'lat':-1,'lon':-1}),'local'
                    return
        if mode=='local': raise FileNotFoundError(f'No covering local subset for {product} {date}')
        with remote(url(spec,date,self.official),variables,date,bbox,method or self.cfg['method'],metrics=metrics) as ds:
            yield ds,'remote'
    @contextmanager
    def open_batch(self,product,dates,bbox,mode='auto',method=None):
        if not len(dates) or len(dates)>int(self.cfg.get('batch_size',31)): raise ValueError('Invalid batch size')
        with ExitStack() as stack:
            parts=[]; sources=[]
            for date in dates:
                ds,source=stack.enter_context(self.open_day(product,date,bbox,mode,method))
                parts.append(ds); sources.append(source)
                if source=='remote': time.sleep(float(self.cfg.get('request_pause',.5)))
            result=xr.concat(parts,dim='time',data_vars='minimal',coords='minimal',compat='equals',join='exact',combine_attrs='drop_conflicts')
            result.attrs.update(requested_bbox=list(bbox),product=product,access_sources=','.join(sorted(set(sources))))
            # Original footprint attributes describe source, not subset: drop stale extents.
            for k in list(result.attrs):
                if k in ('northernmost_latitude','southernmost_latitude','westernmost_longitude','easternmost_longitude','time_coverage_start','time_coverage_end') or k.startswith(('geospatial_lat_min','geospatial_lat_max','geospatial_lon_min','geospatial_lon_max')): result.attrs.pop(k)
            yield result

def transform(ds,operation='identity',threshold=None,baseline=None):
    if operation=='identity': return ds
    name=next(iter(ds.data_vars))
    if operation=='statistics':
        a=ds[name]; w=np.cos(np.deg2rad(a.lat)); dims=('lat','lon')
        out=xr.Dataset({'mean':a.weighted(w).mean(dims),'std':a.weighted(w).std(dims),'minimum':a.min(dims),'maximum':a.max(dims)})
    else: out=analyse(ds,name,operation,threshold,baseline).to_dataset(name=name)
    out.attrs.update(ds.attrs); out.attrs['operation']=operation
    return out

def write(ds,path,fmt):
    import dask
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists(): raise FileExistsError(p)
    tmp=p.with_name(p.name+'.'+uuid.uuid4().hex+'.tmp')
    # Do not reuse source compression / chunk encodings for new output.
    ds=ds.drop_encoding()
    try:
        with dask.config.set(scheduler='single-threaded'):
            if fmt=='nc': ds.to_netcdf(tmp,engine='h5netcdf')
            elif fmt=='zarr': ds.to_zarr(tmp,mode='w-',zarr_format=3,consolidated=False)
            else: raise ValueError(fmt)
        if p.exists(): raise FileExistsError(p)
        tmp.rename(p)
    finally:
        if tmp.is_dir(): shutil.rmtree(tmp)
        elif tmp.exists(): tmp.unlink()

def batches(dates,n,whole_month=False):
    for month in dates.to_period('M').unique():
        b=dates[dates.to_period('M')==month]
        if whole_month and len(b)>n: raise ValueError('Temporal reductions require entire requested month in one batch; increase batch_size or use a streaming reducer')
        for i in range(0,len(b),n): yield b[i:i+n]

def run(c,product,start,end,bbox,mode='auto',method=None,operation='identity',fmt='none',threshold=None):
    import dask
    dates=c.dates(product,start,end)
    if not len(dates): raise ValueError('No observation slots')
    for batch in batches(dates,int(c.cfg.get('batch_size',31)),operation.startswith('temporal_')):
        t=time.perf_counter()
        with c.open_batch(product,batch,bbox,mode,method) as ds:
            result=transform(ds,operation,threshold)
            result.attrs.update(window_start=str(batch[0]),window_end=str(batch[-1]),operation=operation)
            if fmt=='none':
                with dask.config.set(scheduler='single-threaded'): result=result.compute()
                print(result,flush=True)
            else:
                key=hashlib.sha256(json.dumps([list(bbox),c.cfg['products'][product]['variables'],threshold]).encode()).hexdigest()[:10]
                p=c.output()/product/f'{product}_{operation}_{batch[0]:%Y%m%dT%H%M%S}_{batch[-1]:%Y%m%dT%H%M%S}_{key}.{fmt}'
                write(result,p,fmt); print(p,flush=True)
        print(f'{len(batch)} slots: {time.perf_counter()-t:.2f}s',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--config',default='config.yaml'); p.add_argument('--product',default='FAPAR'); p.add_argument('--start',required=True); p.add_argument('--end',required=True); p.add_argument('--bbox',nargs=4,type=float); p.add_argument('--mode',choices=['auto','local','remote'],default='auto'); p.add_argument('--method',choices=METHODS); p.add_argument('--operation',choices=OPS,default='identity'); p.add_argument('--format',choices=['none','nc','zarr'],default='none'); p.add_argument('--threshold',type=float)
    a=p.parse_args(); c=Client(a.config); bbox=bbox_check(a.bbox or c.cfg['bbox'])
    if a.operation=='threshold_fraction' and a.threshold is None: p.error('--threshold required')
    with (nullcontext() if a.mode=='local' else auth_scope(c.path.parent/'.env')):
        for name in (c.cfg['products'] if a.product=='all' else [a.product]): run(c,name,a.start,a.end,bbox,a.mode,a.method,a.operation,a.format,a.threshold)
if __name__=='__main__': main()
