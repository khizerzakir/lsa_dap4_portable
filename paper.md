### Why DAP4 protocol

In the initial approach or approach that I have already been using first downloads the data. Keep both the datasets, processing the raw data make it interim and then save it to the Zarr. 

Next approach, a misconeptional or the limited uinderstanding of the on-fly process was slightly wrong. I tried downloading the data using http request using wget. I used temp file and then clip it before making it interim and then final zarr file. It is more memory expensive as you need to store more data in memory to process everything. 

Now, the openDAP approach is a smartest way by far. Since it allows server-side subsetting and load data as a dataset using the pydap and xarray. From there the user can perform analysis for the AOI and you can use the data to virtualizarr, Zarr and just smartly chunked nc file. The smart object storage with geoparquet file helps smart indexing as well. 

In fact, the direct integration with the dashboard and any direct endpoint is possible. 