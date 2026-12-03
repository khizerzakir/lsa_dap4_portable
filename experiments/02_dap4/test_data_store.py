import time
import xarray as xr

from authentication import lsasaf_auth
from pydap.client import open_url
from pydap.net import create_session
from xarray.backends import PydapDataStore

URL = (
    "https://thredds.lsasvcs.ipma.pt/thredds/dap4/"
    "MSG/MDFAPAR/NETCDF/2004/02/19/"
    "NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200402190000.nc"
)

start = time.perf_counter()

with lsasaf_auth():

    with create_session() as session:

        remote = open_url(
            URL,
            protocol="dap4",
            session=session,
            timeout=30
        )

        print("Metadata time:",
              round(time.perf_counter() - start, 2), "s")

        store = PydapDataStore(
            remote,
            protocol="dap4"
        )

        with xr.open_dataset(
            store,
            engine="store",
            decode_coords="all",
            cache=False
        ) as ds:

            print(ds)

            subset = ds[["FAPAR"]].sel(
                lat=slice(16.8, 12.2),
                lon=slice(-17.3, -11.2)
            )

            t0 = time.perf_counter()

            subset.load()

            print(subset)

            print("Retrieval time:",
                  round(time.perf_counter() - t0, 2), "s")

print("Total time:", round(time.perf_counter() - start, 2), "s")