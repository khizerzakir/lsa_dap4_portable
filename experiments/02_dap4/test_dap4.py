import os
import time
import requests
import numpy as np
import xarray as xr

from dotenv import load_dotenv
from pydap.client import open_url

load_dotenv()

AUTH = (
    os.environ["LSASAF_USERNAME"],
    os.environ["LSASAF_PASSWORD"]
)

URL = (
    "https://thredds.lsasvcs.ipma.pt/thredds/dap4/"
    "MSG/MDFAPAR/NETCDF/2004/02/19/"
    "NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200402190000.nc"
)

# West, South, East, North
BBOX = [-17.3, 12.2, -11.2, 16.8]

start = time.perf_counter()

with requests.Session() as session:

    session.auth = AUTH

    # Open remote dataset
    remote = open_url(
        URL,
        protocol="dap4",
        session=session,
        get_kwargs={"auth": AUTH},
        timeout=120
    )

    print("Metadata time:", round(time.perf_counter() - start, 2), "s")

    # Retrieve coordinate arrays
    coords = xr.Dataset(
        coords={
            name: (
                name,
                np.asarray(remote[name][:].data),
                dict(remote[name].attributes)
            )
            for name in ["lat", "lon", "time"]
        }
    )

    coords = xr.decode_cf(coords)

    lat = coords.lat.values
    lon = coords.lon.values

    # Identify spatial indices
    west, south, east, north = BBOX

    yi = np.where((lat >= south) & (lat <= north))[0]
    xi = np.where((lon >= west) & (lon <= east))[0]

    if not len(yi) or not len(xi):
        raise ValueError("AOI outside dataset extent")

    ys = slice(yi.min(), yi.max() + 1)
    xs = slice(xi.min(), xi.max() + 1)

    print("Latitude slice:", ys)
    print("Longitude slice:", xs)

    # Retrieve only the required spatial subset
    start_subset = time.perf_counter()

    values = np.asarray(
        remote["FAPAR"][:, ys, xs].data
    )

    print("Retrieval time:",
          round(time.perf_counter() - start_subset, 2), "s")

    # Preserve source variable attributes
    attrs = dict(remote["FAPAR"].attributes)

    # CRS variable is not retrieved in this minimal test
    attrs.pop("grid_mapping", None)

    # Construct Xarray dataset
    ds = xr.Dataset(
        data_vars={
            "FAPAR": (
                ("time", "lat", "lon"),
                values,
                attrs
            )
        },
        coords=coords.isel(lat=ys, lon=xs).coords
    )

    # Apply scale factor, offset and fill-value masking
    ds = xr.decode_cf(ds)

print("\nRegional dataset:")
print(ds)

print("\nMinimum:", float(ds.FAPAR.min()))
print("Maximum:", float(ds.FAPAR.max()))
print("Memory:", round(ds.nbytes / 1024**2, 3), "MiB")
print("Total time:", round(time.perf_counter() - start, 2), "s")

ds.FAPAR.isel(time=0).plot()

import matplotlib.pyplot as plt
plt.show()