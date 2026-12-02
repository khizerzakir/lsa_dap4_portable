"""Client-side operations on already-subset Xarray data; no writes by default."""
import numpy as np
import xarray as xr


def analyse(ds, variable, operation='mean', threshold=None, baseline=None):
    a = ds[variable]
    weights = np.cos(np.deg2rad(a.lat))
    if operation == 'identity':
        return a
    if operation == 'mean':
        return a.weighted(weights).mean(('lat','lon'), skipna=True)
    if operation == 'std':
        return a.weighted(weights).std(('lat','lon'), skipna=True)
    if operation == 'temporal_mean':
        return a.mean('time', skipna=True)
    if operation == 'temporal_std':
        return a.std('time', skipna=True, ddof=0)
    if operation == 'threshold_fraction':
        if threshold is None:
            raise ValueError('threshold required')
        valid = a.notnull()
        return (a < threshold).where(valid).weighted(weights).mean(('lat','lon'), skipna=True)
    if operation == 'anomaly':
        if baseline is None:
            raise ValueError('Supply a matching climatology DataArray')
        a, baseline = xr.align(a, baseline, join='exact')
        return a - baseline
    raise ValueError(f'Unknown operation: {operation}')
