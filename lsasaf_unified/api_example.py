"""RegionCube backend example. Use one process and a protected NETRC secret in deployment."""
import os
import threading
from contextlib import nullcontext
import numpy as np
from fastapi import FastAPI,HTTPException
from authentication import auth_scope
from access import bbox_check
from query import Client,transform,contains

app=FastAPI(title='LSA SAF query prototype')
client=Client(os.getenv('LSASAF_CONFIG','config.yaml'))
lock=threading.Lock()

@app.get('/lsasaf/subset')
def subset(product:str,date:str,bbox:str,mode:str='auto',operation:str='identity'):
    if not lock.acquire(blocking=False): raise HTTPException(503,'Query already running')
    try:
        import dask
        box=bbox_check(bbox.split(','))
        if not contains(bbox_check(client.cfg['bbox']),box): raise ValueError('Outside configured region')
        if operation not in ('identity','statistics','mean','std'): raise ValueError('Invalid operation')
        dates=client.dates(product,date,date)
        with (nullcontext() if mode=='local' else auth_scope(client.path.parent/'.env')):
            with client.open_batch(product,dates,box,mode) as ds:
                with dask.config.set(scheduler='single-threaded'): result=transform(ds,operation).compute()
        def clean(a):
            if np.issubdtype(a.dtype,np.datetime64): return a.astype(str).tolist()
            return np.where(np.isfinite(a),a,None).tolist()
        return {'source':result.attrs['access_sources'],'operation':operation,'coords':{k:clean(v.values) for k,v in result.coords.items()},'variables':{k:{'dims':list(v.dims),'values':clean(v.values)} for k,v in result.data_vars.items()}}
    except FileNotFoundError: raise HTTPException(404,'Local coverage unavailable')
    except (ValueError,KeyError): raise HTTPException(400,'Invalid query or missing configuration')
    except Exception: raise HTTPException(502,'Provider or processing error; inspect server logs')
    finally: lock.release()
