"""Create a browser-friendly dataset catalogue entry for Zarr-VIZ.

URLs are supplied by the deployer: no endpoint is invented or tested here.
Only hand out public URLs or signed access handled by your backend.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--id', required=True)
    p.add_argument('--title', required=True)
    p.add_argument('--variable', required=True)
    p.add_argument('--zarr-url', required=True)
    p.add_argument('--opendap-url', default=None)
    p.add_argument('--api-url', default=None)
    p.add_argument('--units', default='')
    p.add_argument('--vmin', type=float, default=None)
    p.add_argument('--vmax', type=float, default=None)
    p.add_argument('--out', default='catalog.json')
    a = p.parse_args()
    out = Path(a.out)
    if out.exists():
        raise FileExistsError(out)
    entry = {
        'id': a.id, 'title': a.title, 'variable': a.variable,
        'zarrUrl': a.zarr_url, 'opendapUrl': a.opendap_url,
        'apiUrl': a.api_url, 'units': a.units,
        'display': {'min': a.vmin, 'max': a.vmax, 'colormap': 'viridis'},
        'access': {'zarr': 'browser', 'opendap': 'scientific-client'},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'datasets': [entry]}, indent=2) + '\n', encoding='utf-8')
    print(out)


if __name__ == '__main__':
    main()
