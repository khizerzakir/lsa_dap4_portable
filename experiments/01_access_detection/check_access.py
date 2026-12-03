import os
import requests
from dotenv import load_dotenv

load_dotenv()

path = (
    "MSG/MDFAPAR/NETCDF/2004/01/19/"
    "NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200401190000.nc"
)

base = "https://thredds.lsasvcs.ipma.pt/thredds"

endpoints = {
    "DAP2": f"{base}/dodsC/{path}.dds",
    "DAP4": f"{base}/dap4/{path}.dmr",
}

with requests.Session() as session:

    session.auth = (
        os.environ["LSASAF_USERNAME"],
        os.environ["LSASAF_PASSWORD"]
    )

    for protocol, url in endpoints.items():

        try:
            response = session.get(url, timeout=30)

            print(f"\n{protocol}")
            print("Status:", response.status_code)
            print("Content-Type:",
                  response.headers.get("Content-Type"))

            if "crowdsec" in response.text.lower():
                print("Blocked by CrowdSec. Stopping.")
                break

            if response.status_code == 403:
                print("Access forbidden. Stopping.")
                break

            if response.status_code == 401:
                print("Authentication unsuccessful. Stopping.")
                break

            response.raise_for_status()

            print(response.text[:500])

        except requests.RequestException as exc:
            print(type(exc).__name__)
            break