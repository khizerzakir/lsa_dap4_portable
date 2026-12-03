"""Portable benchmark launcher; run from project root."""
import argparse, subprocess, sys, random
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--methods',nargs='+',choices=['http','dap4','wget','http-cdo'],default=['http','dap4'])
    p.add_argument('--workers',nargs='+',type=int,default=[1,4,8])
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--storage',choices=['zarr','icechunk'],default='zarr')
    p.add_argument('--config',default='config.yaml'); p.add_argument('--assets',default='assets.csv')
    p.add_argument('--prefix',default='portable')
    a=p.parse_args()
    if min(a.workers)<1 or a.repeats<1: p.error('Positive workers/repeats required')
    jobs=[(m,w,r) for r in range(1,a.repeats+1) for w in a.workers for m in a.methods]
    random.Random(42).shuffle(jobs)
    for m,w,r in jobs:
        out=Path('runs')/f'{a.prefix}_{m}_{w}_{r}'
        subprocess.run([sys.executable,'pilot.py','run','--method',m,'--workers',str(w),'--out',str(out),'--storage',a.storage,'--config',a.config,'--assets',a.assets],check=True)
    subprocess.run([sys.executable,'compare.py'],check=True)
if __name__=='__main__': main()
