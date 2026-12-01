import os
import time
import requests
import numpy as np
import pydap

from dotenv import load_dotenv
from pydap.client import open_url

load_dotenv()

AUTH = (
    os.environ["LSASAF_USERNAME"],
    os.environ["LSASAF_PASSWORD"]
)

URL = (
    "https://thredds.lsasvcs.ipma.pt/thredds/dap4/"
    "MSG/MDFAPAR/NETCDF/2004/01/19/"
    "NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc"
)

print("PyDAP version:", pydap.__version__)

with requests.Session() as session:

    session.auth = AUTH

    start = time.perf_counter()

    ds = open_url(
        URL,
        protocol="dap4",
        session=session,
        get_kwargs={"auth": AUTH},
        timeout=120
    )

    print("Metadata time:", round(time.perf_counter() - start, 2))
    print("Variables:", list(ds.keys()))
    print("FAPAR shape:", ds["FAPAR"].shape)

    # Retrieve only 100 x 100 pixels
    start = time.perf_counter()

    data = np.asarray(
        ds["FAPAR"][0:1, 1500:1600, 1500:1600].data
    )

    print("Retrieved shape:", data.shape)
    print("Data type:", data.dtype)
    print("Data size:", data.nbytes, "bytes")
    print("Retrieval time:", round(time.perf_counter() - start, 2))

print("DAP4 retrieval successful")