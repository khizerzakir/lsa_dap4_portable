"""Probe LSA SAF DAP endpoints; run from the project directory containing .env."""
import argparse
import csv
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

import requests
from dotenv import load_dotenv

HOST = 'https://datalsasaf.lsasvcs.ipma.pt'
PATH = 'PRODUCTS/MSG/MDFAPAR/NETCDF/2004/01/19/NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--http-url', default=f'{HOST}/{PATH}')
    p.add_argument('--endpoint', action='append', default=[], help='Additional exact dataset URL without metadata suffix')
    p.add_argument('--env', default='.env')
    p.add_argument('--out', default='assets_smoke.csv')
    a = p.parse_args()
    load_dotenv(a.env)
    user, password = os.getenv('LSASAF_USERNAME'), os.getenv('LSASAF_PASSWORD')
    if not user or not password:
        p.error('Set LSASAF_USERNAME and LSASAF_PASSWORD in .env')
    u = urlsplit(a.http_url)
    origin = f'{u.scheme}://{u.netloc}'
    path = u.path.lstrip('/')
    bases = [f'{origin}/thredds/{service}/{root}' for service in ('dap4', 'dodsC') for root in (path, path.removeprefix('PRODUCTS/'))]
    bases += a.endpoint
    hits = []
    with requests.Session() as s:
        s.auth = (user, password)
        for base in dict.fromkeys(bases):
            if urlsplit(base).scheme != 'https':
                print('Skipping non-HTTPS endpoint'); continue
            for suffix in ('.dmr', '.dmr.xml', '.dds'):
                url = base + suffix
                try:
                    with s.get(url, timeout=(10, 30), stream=True) as r:
                        # Read at most 2 MiB of metadata, never a full raster.
                        data = bytearray()
                        if r.ok:
                            for block in r.iter_content(16384):
                                data.extend(block)
                                if len(data) > 2 * 1024 * 1024: break
                        kind = ''
                        if r.ok and suffix == '.dds' and re.match(rb'\s*Dataset\s*\{', data):
                            kind = 'DAP2'
                        elif r.ok and suffix != '.dds':
                            try:
                                root = ET.fromstring(data)
                                if root.tag.endswith('}Dataset') and 'dap4' in root.tag.lower(): kind = 'DAP4'
                            except ET.ParseError: pass
                        print(f'{r.status_code} {kind or "not verified"} {url}')
                        if kind: hits.append((kind, base))
                except requests.RequestException as e:
                    print(f'{type(e).__name__}: {url}')
    dap4 = next((base for kind, base in hits if kind == 'DAP4'), None)
    if dap4:
        # Do not overwrite an existing manifest.
        with Path(a.out).open('x', newline='', encoding='utf-8') as f:
            w = csv.writer(f); w.writerow(['product','date','dap4_url','http_url'])
            w.writerow(['FAPAR','2004-01-19',dap4,a.http_url])
        print(f'DAP4 metadata verified; manifest saved to {a.out}. Confirm data retrieval with pilot.py probe.')
    else:
        print('No DAP4 metadata verified. This does not prove that the service is absent.')
        if hits: print('DAP2 metadata verified:', [b for k,b in hits if k == 'DAP2'])

if __name__ == '__main__':
    main()
