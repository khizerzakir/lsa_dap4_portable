import argparse, csv, os, re, subprocess, tempfile, time, threading, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit, urljoin
import xml.etree.ElementTree as ET
import numpy as np
import xarray as xr
import requests, yaml, psutil
from dotenv import load_dotenv
load_dotenv()

def session():
    s=requests.Session()
    if os.getenv('LSASAF_USERNAME'): s.auth=(os.environ['LSASAF_USERNAME'],os.environ['LSASAF_PASSWORD'])
    return s

def discover(a,c):
    # Explicit monthly catalogue URLs; do not crawl unrelated archives.
    rows=[]
    with session() as s:
        for product,url in (x.split('=',1) for x in a.catalog):
            r=s.get(url,timeout=60); r.raise_for_status(); root=ET.fromstring(r.content)
            services={e.get('serviceType','').lower(): e.get('base') for e in root.iter() if e.tag.endswith('}service')}
            dap=services.get('dap4'); http=services.get('httpserver')
            if not dap or not http: raise ValueError(f'{product}: catalogue lacks advertised DAP4/HTTPServer services')
            for e in root.iter():
                path=e.get('urlPath'); name=e.get('name','')
                if not path or not path.lower().endswith('.nc'): continue
                match=re.search(c['month'].replace('-','')+r'\d{2}',name+' '+path)
                if not match or c['products'][product]['match'].lower() not in path.lower(): continue
                d=match.group(); rows.append(dict(product=product,date=f'{d[:4]}-{d[4:6]}-{d[6:]}',dap4_url=urljoin(url,dap.rstrip('/')+'/'+path),http_url=urljoin(url,http.rstrip('/')+'/'+path)))
    if not rows: raise ValueError('No matching files; inspect monthly catalogue or fill assets.csv manually')
    with open(a.assets,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows),'assets')

def open_dap(url,s):
    return xr.open_dataset('dap4://'+urlsplit(url).netloc+urlsplit(url).path,engine='pydap',backend_kwargs={'session':s,'timeout':120})

def subset(ds,product,c):
    lat=next(k for k in ('lat','latitude') if k in ds.coords); lon=next(k for k in ('lon','longitude') if k in ds.coords)
    w,s,e,n=c['bbox']; x=ds[lon].values; y=ds[lat].values
    assert x.ndim==y.ndim==1, 'Regular lat/lon products only'
    var=c['products'][product]['variable']
    candidates=[k for k,v in ds.data_vars.items() if lat in v.dims and lon in v.dims]
    if not var: raise ValueError(f'Set variable for {product} in config.yaml; candidates: {candidates}')
    v=ds[var].sel({lat:slice(s,n) if y[0]<y[-1] else slice(n,s),lon:slice(w,e) if x[0]<x[-1] else slice(e,w)})
    for dim in set(v.dims)-{lat,lon}:
        if v.sizes[dim]!=1: raise ValueError(f'Unexpected non-singleton dimension {dim}')
        v=v.isel({dim:0},drop=True)
    v=v.transpose(lat,lon).rename({lat:'latitude',lon:'longitude'}).load()
    if not v.size: raise ValueError('Empty subset')
    return v

def fetch(row,method,c,tmp):
    with session() as s:
        if method=='dap4':
            with open_dap(row['dap4_url'],s) as ds: return subset(ds,row['product'],c)
        with tempfile.TemporaryDirectory(dir=tmp) as d:
            raw=Path(d)/'raw.nc'; clipped=Path(d)/'clip.nc'
            if method=='wget':
                # credentials in private temporary wget config, not process arguments
                cfg=Path(d)/'wgetrc'; cfg.touch(mode=0o600)
                if s.auth:
                    if any('\n' in x or '\r' in x for x in s.auth): raise ValueError('Invalid credentials')
                    cfg.write_text(f'http_user = {s.auth[0]}\nhttp_password = {s.auth[1]}\n')
                subprocess.run(['wget','-q','--timeout=120','--tries=2','-O',str(raw),row['http_url']],env={**os.environ,'WGETRC':str(cfg)},check=True)
            else:
                with s.get(row['http_url'],stream=True,timeout=120) as r:
                    r.raise_for_status()
                    with raw.open('wb') as f:
                        for b in r.iter_content(1024*1024): f.write(b)
            if method=='http':
                with xr.open_dataset(raw,engine='h5netcdf') as ds: return subset(ds,row['product'],c)
            w,so,e,n=c['bbox']; subprocess.run(['cdo','-s','-f','nc4',f'sellonlatbox,{w},{e},{so},{n}',str(raw),str(clipped)],check=True)
            with xr.open_dataset(clipped,engine='h5netcdf') as ds: return subset(ds,row['product'],c)

def size(p):
    total=0
    for f in p.rglob('*'):
        try:
            if f.is_file(): total+=f.stat().st_size
        except FileNotFoundError: pass
    return total

def run(a,c,rows):
    import zarr, geopandas as gpd
    from shapely.geometry import box
    out=Path(a.out); out.mkdir(parents=True,exist_ok=False); tmp=out/'temp'; tmp.mkdir()
    stop=threading.Event(); peaks=[0,0]; proc=psutil.Process()
    def monitor():
        while not stop.is_set():
            rss=0
            for p in [proc]+proc.children(recursive=True):
                try: rss+=p.memory_info().rss
                except psutil.Error: pass
            peaks[0]=max(peaks[0],rss); peaks[1]=max(peaks[1],size(tmp)); stop.wait(.05)
    t=time.perf_counter(); th=threading.Thread(target=monitor); th.start(); records=[]; read=write=0
    try:
        sess=None
        if a.storage=='icechunk':
            import icechunk
            repo=icechunk.Repository.create(icechunk.local_filesystem_storage(str(out/'repo'))); sess=repo.writable_session('main'); root=zarr.group(store=sess.store,zarr_format=3)
        else:
            root=zarr.open_group(str(out/'cube.zarr'),mode='w',zarr_format=3)
        for product in sorted(set(r['product'] for r in rows)):
            rr=sorted([r for r in rows if r['product']==product],key=lambda r:r['date']); dates=[r['date'] for r in rr]
            if len(set(dates))!=len(dates): raise ValueError('Expected one asset per product/day')
            group=root.create_group(product); arr=None
            with ThreadPoolExecutor(max_workers=a.workers) as pool:
                for i in range(0,len(rr),c['shard'][0]):
                    start=time.perf_counter(); batch=list(pool.map(lambda r:fetch(r,a.method,c,tmp),rr[i:i+c['shard'][0]])); read+=time.perf_counter()-start; start=time.perf_counter()
                    v=batch[0]
                    if arr is None:
                        lat=v.latitude.values; lon=v.longitude.values
                        for k,values in [('latitude',lat),('longitude',lon),('time',np.array(dates,dtype='datetime64[D]').astype('int64'))]:
                            ca=group.create_array(k,data=values,dimension_names=(k,));
                            if k=='time': ca.attrs.update({'units':'days since 1970-01-01','calendar':'proleptic_gregorian'})
                        arr=group.create_array('data',shape=(len(rr),*v.shape),dtype='float32',chunks=tuple(c['chunk']),shards=tuple(c['shard']),fill_value=np.nan,dimension_names=('time','latitude','longitude'),compressors=[zarr.codecs.ZstdCodec(level=5)])
                        arr.attrs.update({k:str(v.attrs[k]) for k in ('units','long_name','standard_name') if k in v.attrs})
                    for j,v in enumerate(batch):
                        if not np.array_equal(lat,v.latitude.values) or not np.array_equal(lon,v.longitude.values): raise ValueError('Grid changed')
                        dx=abs(float(np.diff(lon).mean())); dy=abs(float(np.diff(lat).mean()))
                        records.append(dict(product=product,date=dates[i+j],method=a.method,array_path=product+'/data',time_index=i+j,geometry=box(float(lon.min())-dx/2,float(lat.min())-dy/2,float(lon.max())+dx/2,float(lat.max())+dy/2)))
                    arr[i:i+len(batch)]=np.stack([v.values for v in batch]).astype('float32'); write+=time.perf_counter()-start
        snapshot=sess.commit('Monthly pilot '+a.method) if sess is not None else None
        for r in records: r['snapshot']=str(snapshot) if snapshot is not None else None; r['storage']=a.storage; r['store_path']='repo' if sess is not None else 'cube.zarr'
        gpd.GeoDataFrame(records,crs='EPSG:4326').to_parquet(out/'index.parquet')
    finally: stop.set(); th.join()
    metrics=dict(storage=a.storage,method=a.method,workers=a.workers,wall_s=time.perf_counter()-t,read_s=read,write_s=write,peak_rss_mib=peaks[0]/2**20,peak_temp_mib=peaks[1]/2**20,repo_bytes=size(out/('repo' if sess is not None else 'cube.zarr')))
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2)); print(metrics)

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['discover','probe','run']); p.add_argument('--config',default='config.yaml'); p.add_argument('--assets',default='assets.csv'); p.add_argument('--catalog',action='append',default=[]); p.add_argument('--method',choices=['dap4','wget','http','http-cdo'],default='dap4'); p.add_argument('--workers',type=int,default=4); p.add_argument('--out',default='runs/test'); p.add_argument('--storage',choices=['zarr','icechunk'],default='zarr'); a=p.parse_args(); c=yaml.safe_load(open(a.config))
    if a.workers<1: p.error('workers must be positive')
    if a.command=='run' and a.method in ('wget','http-cdo'):
        import shutil
        for exe in (['wget','cdo'] if a.method=='wget' else ['cdo']):
            if not shutil.which(exe): p.error(f'{exe} missing; use http or run legacy baseline in WSL/Docker')
    if a.command=='discover': return discover(a,c)
    rows=list(csv.DictReader(open(a.assets))); rows=[r for r in rows if r['date'].startswith(c['month'])]
    if not rows: p.error('Populate assets.csv with matching source URLs first')
    if a.command=='run':
        field='dap4_url' if a.method=='dap4' else 'http_url'
        if any(not r.get(field) for r in rows): p.error(f'Missing {field} in assets.csv')
    if a.command=='probe':
        for product in sorted(set(r['product'] for r in rows)):
            r=next(r for r in rows if r['product']==product)
            with session() as s:
                resp=s.get(r['dap4_url']+'.dmr',timeout=60); resp.raise_for_status(); dmr=ET.fromstring(resp.content)
                if not dmr.tag.endswith('}Dataset') or 'dap4' not in dmr.tag.lower(): raise ValueError('Response is not DAP4 DMR metadata')
                with open_dap(r['dap4_url'],s) as ds: print(product,ds); print('Sample:', {k:v.isel({d:0 for d in v.dims}).values.item() for k,v in ds.data_vars.items() if v.ndim>=2})
        return
    run(a,c,rows)
if __name__=='__main__': main()
