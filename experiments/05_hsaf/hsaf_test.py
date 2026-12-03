import time
from datetime import datetime, timedelta
from pathlib import Path

import cartopy.crs as ccrs
import hvplot.pandas  # noqa
from ascat.download.interface import hsaf_download
from ascat.swath import SwathGridFiles
from dotenv import dotenv_values

# from envrs.ssm_cmap import SSM_CMAP


local_path = "h130"
remote_path = "h130/h130_cur_mon_data"
start_date = datetime.now() - timedelta(days=30)  # noqa: DTZ005
end_date = datetime.now()  # noqa: DTZ005

credentials = {
    "user": dotenv_values(".env")["USER_HSAF"],
    "password": dotenv_values(".env")["PASS_HSAF"],
}

# time it

time_start = time.perf_counter()    

if not Path(local_path).is_dir():
    Path(local_path).mkdir()

hsaf_download(credentials, remote_path, local_path, start_date, end_date, limit=10)

time_end = time.perf_counter()

print(f"Time taken to download: {time_end - time_start:.2f} seconds")

h130_nrt = SwathGridFiles.from_product_id(local_path, product_id="H130")
df_h130 = h130_nrt.read(date_range=(start_date, end_date)).to_dataframe()
print(df_h130.head())

# create a plot of the surface soil moisture data using hvplot
# creare a cmap for the surface soil moisture data

cmap = "viridis"  # or any other colormap you prefer
plot = df_h130.hvplot.points(
    x="longitude",
    y="latitude",
    c="surface_soil_moisture",
    x_sampling=0.16,
    y_sampling=0.16,
    rasterize=True,
    crs=ccrs.PlateCarree(),
    tiles=True,
    cmap=cmap,
    clim=(0, 100),
    frame_width=500,
    frame_height=400,
    clabel="Surface soil moisture (%)",
)
hvplot.show(plot)