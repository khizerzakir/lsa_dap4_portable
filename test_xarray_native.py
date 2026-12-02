import time
import numpy as np
import xarray as xr
import dask

from pydap.net import create_session
from authentication import lsasaf_auth

URL = (
    "dap4://thredds.lsasvcs.ipma.pt/thredds/dap4/"
    "MSG/MDFAPAR/NETCDF/2004/02/19/"
    "NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200402190000.nc"
)

BBOX = [-17.3, 12.2, -11.2, 16.8]

start = time.perf_counter()

with lsasaf_auth():

    with create_session() as session:

        # Open remote dataset
        t0 = time.perf_counter()

        with xr.open_dataset(
            URL,
            engine="pydap",
            backend_kwargs={
                "session": session,
                "timeout": 30
            },
            decode_coords="all",
            cache=False
        ) as ds:

            print("\nRemote dataset:")
            print(ds)

            print("Opening time:",
                  round(time.perf_counter() - t0, 2), "s")

            # Find AOI indices
            west, south, east, north = BBOX

            yi = np.where(
                (ds.lat.values >= south) &
                (ds.lat.values <= north)
            )[0]

            xi = np.where(
                (ds.lon.values >= west) &
                (ds.lon.values <= east)
            )[0]

            if not len(yi) or not len(xi):
                raise ValueError("Empty spatial subset")

            # Spatial subset before chunking
            subset = ds[["FAPAR"]].isel(
                lat=slice(int(yi.min()), int(yi.max()) + 1),
                lon=slice(int(xi.min()), int(xi.max()) + 1)
            )

            # Create lazy Dask array
            subset = subset.chunk({
                "time": 1,
                "lat": -1,
                "lon": -1
            })

            print("\nLazy regional dataset:")
            print(subset)

            print("Chunks:", subset.FAPAR.chunks)

            # Trigger actual raster retrieval
            t0 = time.perf_counter()

            with dask.config.set(scheduler="single-threaded"):
                subset = subset.compute()

            print("\nRetrieved dataset:")
            print(subset)

            print("Retrieval time:",
                  round(time.perf_counter() - t0, 2), "s")

            print("Minimum:", float(subset.FAPAR.min()))
            print("Maximum:", float(subset.FAPAR.max()))

print("Total time:", round(time.perf_counter() - start, 2), "s")