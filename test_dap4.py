import os
import requests
import xarray as xr
from dotenv import load_dotenv

load_dotenv()

url = (
    "https://thredds.lsasvcs.ipma.pt/thredds/dap4/"
    "MSG/MDFAPAR/NETCDF/2004/01/19/"
    "NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc"
)

with requests.Session() as session:

    session.auth = (
        os.environ["LSASAF_USERNAME"],
        os.environ["LSASAF_PASSWORD"]
    )

    # Check metadata
    response = session.get(url + ".dmr", timeout=60)

    print("HTTP status:", response.status_code)
    response.raise_for_status()
    print(response.text[:1000])

    # Explicitly use DAP4
    dap4_url = url.replace("https://", "dap4://", 1)

    with xr.open_dataset(
        dap4_url,
        engine="pydap",
        backend_kwargs={"session": session, "timeout": 120}
    ) as ds:

        print(ds)
        print("Variables:", list(ds.data_vars))
        print("Coordinates:", list(ds.coords))