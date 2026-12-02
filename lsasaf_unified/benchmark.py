"""One observation per isolated process; timeout protects against PyDAP batch hangs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import hashlib


def worker(a):
    import numpy as np
    import dask
    import psutil
    import threading
    from query import Client,transform
    from authentication import auth_scope
    from access import bbox_check
    c=Client(a.config); bbox=bbox_check(a.bbox or c.cfg['bbox']); date=c.dates(a.product,a.date,a.date)[0]
    proc=psutil.Process(); peak=[proc.memory_info().rss]; stop=threading.Event()
    def monitor():
        while not stop.wait(.02): peak[0]=max(peak[0],proc.memory_info().rss)
    thread=threading.Thread(target=monitor,daemon=True); thread.start()
    metrics={}; t=time.perf_counter()
    try:
        with auth_scope(c.path.parent/'.env'):
            with c.open_day(a.product,date,bbox,'remote',a.method,metrics) as (ds,_):
                observed=transform(ds,a.operation); before=time.perf_counter()
                with dask.config.set(scheduler='single-threaded'): result=observed.compute()
                metrics['compute_s']=time.perf_counter()-before
        metrics.update(total_s=time.perf_counter()-t,decoded_bytes=result.nbytes,shape=dict(result.sizes))
        digest=hashlib.sha256()
        for name in sorted(result.data_vars):
            v=np.asarray(result[name].values,dtype='<f8'); v=np.where(np.isnan(v),np.nan,v); digest.update(name.encode()); digest.update(v.tobytes())
        metrics['data_sha256']=digest.hexdigest()
    finally:
        stop.set(); thread.join(); metrics['peak_rss_bytes']=peak[0]
    print(json.dumps(metrics),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--config',default='config.yaml'); p.add_argument('--product',default='FAPAR'); p.add_argument('--date',default='2004-02-19'); p.add_argument('--bbox',nargs=4,type=float); p.add_argument('--operation',choices=['identity','statistics','mean','std'],default='identity'); p.add_argument('--methods',nargs='+',choices=['manual','native','datastore'],default=['manual','native','datastore']); p.add_argument('--repeats',type=int,default=1); p.add_argument('--timeout',type=int,default=90); p.add_argument('--out',default='benchmark.jsonl'); p.add_argument('--method',choices=['manual','native','datastore']); p.add_argument('--worker',action='store_true'); a=p.parse_args()
    if a.worker: worker(a); return
    if a.repeats<1: p.error('Positive repeats required')
    from authentication import auth_scope
    from query import Client
    c=Client(a.config)
    with auth_scope(c.path.parent/'.env'), open(a.out,'x',encoding='utf-8') as f:
        for i in range(a.repeats):
            for method in a.methods:
                cmd=[sys.executable,str(Path(__file__).resolve()),'--worker','--method',method,'--config',a.config,'--product',a.product,'--date',a.date,'--operation',a.operation]
                if a.bbox: cmd+=['--bbox',*map(str,a.bbox)]
                row={'repeat':i+1,'method':method,'date':a.date,'operation':a.operation}
                try:
                    r=subprocess.run(cmd,capture_output=True,text=True,timeout=a.timeout)
                    if r.returncode: row.update(status='failed',error=r.stderr[-2000:])
                    else: row.update(status='ok',**json.loads(r.stdout.splitlines()[-1]))
                except subprocess.TimeoutExpired: row.update(status='timeout')
                f.write(json.dumps(row)+'\n'); f.flush(); print(row,flush=True)
                # Stop rather than continuing to hammer an unhealthy provider.
                if row['status']!='ok': return
                time.sleep(2)
if __name__=='__main__': main()
