"""Adapter for official LSA SAF naming helper (optional external dependency)."""
from pathlib import Path
import importlib.util
import pandas as pd

BASE = 'https://thredds.lsasvcs.ipma.pt/thredds/dap4/'

def helper():
    p = Path(__file__).parent / 'vendor/thredds_lsasaf_utils.py'
    if not p.exists():
        return None
    spec = importlib.util.spec_from_file_location('official_lsasaf', p)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def slots(start, end, frequency, official=None):
    a,b = pd.Timestamp(start),pd.Timestamp(end)
    if a > b or a.tz is not None or b.tz is not None:
        raise ValueError('Use ordered UTC timestamps without timezone suffix')
    if frequency == 'day15':
        result = pd.DatetimeIndex([p.start_time + pd.Timedelta(days=14) for p in pd.period_range(a,b,freq='M')])
    elif official is not None:
        result = pd.DatetimeIndex(official.gen_slot_list(a,b,frequency))
    else:
        result = pd.date_range(a,b,freq=frequency)
    return result[(result >= a) & (result <= b)]

def url(spec, date, official=None):
    path = spec['path'].strip('/') + '/'
    prefix=spec['prefix']
    if official is not None:
        product=official.lsa_product(path,prefix,server_url=None)
        rel=product.file_url(date)
    else:
        rel=f'{path}{date:%Y/%m/%d}/{prefix}_{date:%Y%m%d%H%M}.nc'
    return BASE + rel
