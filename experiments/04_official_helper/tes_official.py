import os
import datetime as dt
import xarray as xr

from dotenv import load_dotenv
from thredds_lsasaf_utils import lsa_product

load_dotenv()

product = lsa_product(
    product_path="MSG/MDFAPAR/NETCDF/",
    product_fname="NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk"
)

product.user = os.environ["LSASAF_USERNAME"]
product.passwd = os.environ["LSASAF_PASSWORD"]

slot = dt.datetime(2004, 1, 19)

url = product.full_url(
    product.file_url(slot)
)

try:
    with xr.open_dataset(url, engine="netcdf4") as ds:
        print(ds)
        print("Variables:", list(ds.data_vars))

        subset = ds.sel(
            lat=slice(16.8, 12.2),
            lon=slice(-17.3, -11.2)
        )

        subset.load()
        print(subset)

except Exception as exc:
    # Avoid exposing the password in an error URL
    print("Access failed:", type(exc).__name__)