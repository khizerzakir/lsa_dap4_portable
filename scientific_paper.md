# Open Cloud-Native Climate Data Cube For Interdiscplinary Research

## Abstract

How satellite climate data are accessed is a methodological choice, not a technical footnote, and it shapes what interdisciplinary teams can reproduce, share and connect to social data. This paper documents three successive access designs used to build regional climate data cubes for Senegal within the CLIMB (Climate-Induced Migration in Africa and Beyond) project: (1) bulk download with wget, processing with CDO and GDAL, and storage of raw, interim and final products; (2) streamed download to temporary files that are clipped and discarded, so that only the regional subset is kept; and (3) protocol-level access through OPeNDAP/DAP4, where the server returns only the requested spatial subset, which is read lazily into xarray and written to a sharded Zarr v3 cube with a GeoParquet index.

Using LSA SAF vegetation and evapotranspiration products (FAPAR, LAI, METREF) over a Senegal bounding box (17.3°W–11.2°W, 12.2°N–16.8°N), we describe a portable, containerised benchmark that holds the source files, grid, area of interest, storage backend and worker counts constant, so that differences can be attributed to the access method alone. We define an evaluation framework covering transferred volume, temporary storage, memory, wall time, output equivalence, provenance and FAIR alignment. We position OPeNDAP against cloud-native alternatives (Zarr, Cloud-Optimized GeoTIFF, STAC, Kerchunk/VirtualiZarr) and platform approaches (Google Earth Engine, Open Data Cube). We argue that OPeNDAP is most valuable where providers keep data as archival NetCDF behind authenticated servers, users need small regions of large grids, and social scientists must be able to rerun the climate side of a climate–mobility analysis without running a data centre. We close with a design for re-publishing the derived cube through STAC and OPeNDAP so that the mobility application can consume it directly.

**Keywords:** data cubes; OPeNDAP; DAP4; server-side subsetting; Zarr; STAC; reproducibility; climate mobility; Senegal; interdisciplinary research

## 1. Introduction

The data-access layer decides who can reproduce an interdisciplinary climate study. Research on climate and human mobility now routinely combines gridded Earth observation products with household surveys, census flows, mobile-phone records or displacement registers (Fussell, Hunter and Gray 2014; Hoffmann, Šedová and Vinke 2021). The social side of such studies is usually small in bytes but rich in meaning. The climate side is the opposite: large, regularly gridded, frequently updated and held by specialised providers in formats designed for geoscientists. Social scientists on these teams often inherit a climate pipeline they cannot rerun, check or extend.

Earth system data cubes were proposed partly to close this gap. A cube organises observations along shared spatial, temporal and variable axes so that analysts can query them without handling individual files (Mahecha et al. 2020; Lewis et al. 2017). Most cube literature, however, concentrates on what happens once the data are in the cube: analysis interfaces, chunking, scalable computation. Much less attention goes to how the data get there, and to what that path costs in storage, time, transparency and reproducibility. For a regional study, the path is often the dominant cost.

This paper treats that path as a methodological object. It reports how one regional climate cube for Senegal was built three times, each time with a different access design. The first design followed the common practice of downloading complete files with wget, processing them with the Climate Data Operators (CDO) and GDAL, and keeping raw, interim and final copies. The second streamed each file to a temporary location, clipped it to the area of interest and discarded the original. The third used the Open-source Project for a Network Data Access Protocol (OPeNDAP), specifically its DAP4 protocol, to ask the server for the regional subset only, and to read it lazily into xarray before writing an analysis-ready Zarr cube. A fourth step, now in progress, re-publishes the derived cube through a SpatioTemporal Asset Catalog (STAC) and an OPeNDAP endpoint so that downstream users, including the mobility analysis, can query it directly.

The empirical setting is the CLIMB project (Climate-Induced Migration in Africa and Beyond), which links climate indicators to mobility patterns in Senegal. Senegal is a useful test case. Its livelihoods depend heavily on rain-fed agriculture and pastoralism, its population is highly mobile both internally and internationally, and the relevant climate signals — vegetation stress, evapotranspiration demand, rainfall variability — are available from geostationary satellites at daily resolution. Agriculture-dependent, middle-income settings are where meta-analytic evidence finds the clearest environmental effects on migration (Hoffmann et al. 2020). The study region is small relative to the full Meteosat disk, which makes the gap between what is downloaded and what is used unusually large.

The paper makes four contributions:

1.  It reconstructs three generations of a climate-cube workflow and makes explicit the design assumptions behind each, including a common misconception about "on-the-fly" processing.
2.  It situates OPeNDAP among the main alternative access paradigms — bulk download, server-side subsetting, cloud-native object storage, catalogue-driven access and hosted platforms — through a short targeted review.
3.  It presents a portable, containerised benchmark that isolates the access method by holding sources, grid, region, storage format and concurrency constant, and an evaluation framework with eight criteria.
4.  It shows how the resulting cube connects to a climate–mobility application, and what that connection requires of the data layer.

The argument is not that OPeNDAP is faster in every case. It is that, for providers who keep authoritative data as NetCDF behind authenticated servers and for users who need small regions of large grids, protocol-level subsetting changes the unit of work from "files" to "questions". That change has consequences for storage, provenance and interdisciplinary collaboration that matter as much as speed.

Section 2 reviews access paradigms and the climate–mobility data context. Section 3 describes the three workflow generations. Section 4 details the current pipeline. Section 5 sets out the evaluation framework and the benchmark protocol. Section 6 presents the Senegal application. Section 7 discusses when OPeNDAP is and is not the right choice, and Section 8 concludes.

## 2. Background and literature review

Five access paradigms dominate current practice, and each places the subsetting step, the storage burden and the provenance record in a different place. This section reviews them briefly, then sets out what climate–mobility research needs from the data layer.

### 2.1 Data cubes as an organising idea

Earth observation data cubes emerged to hide file-level complexity from analysts. The Australian Geoscience Data Cube, later generalised as the Open Data Cube, combined analysis-ready preparation, a metadata index and high-performance computing to let users query decades of Landsat by space and time (Lewis et al. 2017). The Earth System Data Lab extended the idea to multivariate climate and ecosystem variables on a common grid, arguing that cubes support data-intensive research across disciplinary boundaries (Mahecha et al. 2020). Appel and Pebesma (2019) questioned whether cubes must be built in advance at all. Their gdalcubes library constructs "on-demand" cubes when the user processes the data, on the grounds that cube design involves analysis-specific choices of extent, resolution and projection.

That last point is central here. A regional climate–mobility study needs a cube shaped by its own question: a small bounding box, the variables that plausibly affect livelihoods, and a time axis that matches the social data. Pre-built global cubes rarely fit such needs exactly. Building a bespoke cube therefore remains common, and the access method used to build it determines much of the cost.

### 2.2 Bulk download and local processing

The most widespread pattern is to download complete files over HTTP or FTP, often with wget or curl, and then process them locally with tools such as CDO (Schulzweida 2023), NCO or GDAL. Its strengths are simplicity, independence from any server capability beyond file serving, and full control over processing. Its weaknesses scale with the mismatch between the file and the question. When the area of interest is a small fraction of each file, most transferred bytes are discarded. Teams also tend to keep raw, interim and final copies for safety, multiplying storage. Abernathey et al. (2021) note that the download-to-local-computer model suffers as datasets grow, and that it fragments provenance across personal machines.

### 2.3 Server-side subsetting: OPeNDAP and DAP4

OPeNDAP began in 1993 as the Distributed Oceanographic Data System, with the aim of letting scientists import remote data directly into their analysis software regardless of storage format (Cornillon, Gallagher and Sgouros 2003). The Data Access Protocol separates a dataset's structure and attributes from its values. A client first requests metadata, then requests only the variables and index ranges it needs; the server reads and returns that hyperslab. DAP2 was standardised as a NASA Earth Science recommended standard (Gallagher et al. 2007). DAP4 adds a richer data model aligned with netCDF-4/HDF5, an XML Dataset Metadata Response (DMR), groups and checksums.

The protocol is served by THREDDS (Unidata) and Hyrax (OPeNDAP Inc.), and is read natively by netCDF-C, xarray (via the netCDF4 and pydap backends), R, MATLAB and Panoply. OPeNDAP has long been central to ocean and atmosphere data systems, and its community of providers outlived the programme that funded it (Cornillon et al. 2009). More recently the protocol has moved into cloud object storage. NASA's Hyrax uses DMR++ sidecar files that record the byte locations of chunks inside HDF5 and netCDF-4 granules, so the server can subset archival files on S3 in place without reformatting them (OPeNDAP 2024; NASA PO.DAAC n.d.).

The key property for this paper is that subsetting happens before transfer. Only the requested region crosses the network, and the client receives an in-memory array rather than a file. The costs are dependence on a working server, per-request latency, server-side limits on response size, and authentication schemes that vary by provider.

### 2.4 Cloud-native object storage: Zarr, COG, Kerchunk and VirtualiZarr

Cloud-native approaches move the intelligence from the server to the data layout. Zarr stores arrays as independently addressable compressed chunks plus small JSON metadata, so any HTTP client that can issue range requests can read a subset. Cloud-Optimized GeoTIFF does the same for 2-D rasters through internal tiling and overviews. Abernathey et al. (2021) frame these as analysis-ready, cloud-optimised (ARCO) formats and argue for loose coupling between storage and data-proximate computing, as in the Pangeo ecosystem.

Virtual references bridge archival and cloud-native worlds. Kerchunk and its successor VirtualiZarr scan netCDF-4 or HDF5 files, record the byte range of every chunk, and expose the archive as a virtual Zarr store without copying data (VirtualiZarr developers 2025). Icechunk adds transactional, versioned commits on top of Zarr. The virtualisation route has known fragilities: references go stale when source files move, and combining files with different scale factors can be decoded incorrectly. Its own developers recommend native Zarr where providers can produce it.

The cloud-native route excels when data already sit in public object storage. It helps less when the authoritative archive is a provider's on-premise NetCDF collection behind a login, which is the situation of many operational satellite services, including the one used here.

### 2.5 Catalogue-driven access: STAC

The SpatioTemporal Asset Catalog (STAC) specification standardises how assets are described and found, not how bytes move. A STAC item records geometry, time, properties and links to assets, which may be COGs, Zarr stores, NetCDF files or OPeNDAP URLs. STAC therefore complements rather than competes with the other paradigms. Its value for a derived cube is discoverability and machine-readable provenance: an item can state which source granules, which code version and which region produced a given array.

### 2.6 Hosted analysis platforms

Google Earth Engine combines a petabyte catalogue with server-side computation, so users never handle files (Gorelick et al. 2017). Open Data Cube deployments, Copernicus platforms and Microsoft Planetary Computer offer similar convenience. These platforms lower the entry barrier considerably. Their limits for this use case are that the needed product must already be in the catalogue, the processing logic is tied to a platform API, and long-term reproducibility depends on a provider's continued service. Abernathey et al. (2021) describe such proprietary platforms as powerful one-stop solutions that bundle data and compute.

### 2.7 Comparison of paradigms

The paradigms differ mainly in where subsetting happens and what the user must store.

| Paradigm | Where subsetting happens | What the user stores | Provider requirement | Typical tools | Main weakness for regional cubes |
|------------|------------|------------|------------|------------|------------|
| Bulk download | Client, after full transfer | Raw + interim + final copies | File server only | wget, curl, CDO, NCO, GDAL | Transfers and stores mostly unused data |
| Stream-and-clip | Client, in temporary space | Final subset only | File server only | requests, xarray, CDO | Still transfers full files; peak disk and memory per file |
| OPeNDAP / DAP4 | Server, before transfer | Final subset only | THREDDS or Hyrax | pydap, netCDF-C, xarray | Server dependence, latency, response limits |
| Cloud-native (Zarr, COG, virtual Zarr) | Client, via byte-range reads | Nothing, or references | Object storage with optimised layout | zarr, fsspec, VirtualiZarr, Icechunk | Requires provider to publish ARCO or byte-accessible files |
| Hosted platform | Platform | Nothing locally | Product in platform catalogue | Earth Engine, ODC, Planetary Computer | Catalogue coverage, lock-in, long-term reproducibility |

STAC is omitted from the table because it is a catalogue layer that can sit on top of any of these.

### 2.8 What climate–mobility research needs from the data layer

Climate–mobility studies typically link georeferenced social observations to climate anomalies at the unit where people live and decide. Fussell, Hunter and Gray (2014) describe this as a demographer's toolkit problem: linking environmental measures to migration data across mismatched scales. Studies in Senegal and the wider Sahel have linked household or census migration records to gridded rainfall, temperature and drought measures at district or administrative level (Nawrotzki and Bakhtsiyarava 2017; Gray and Wise 2016). A methodological review identifies the measurement of climatic events, alongside migration measurement, as one of five key challenges in the quantitative literature (Hoffmann, Šedová and Vinke 2021).

Three requirements follow for the climate side. First, transparency: social scientists, reviewers and policy partners must be able to see exactly which variables, regions and dates were used. Second, re-runnability: when a mobility dataset is updated or a new district boundary is introduced, the climate extraction must be repeatable without rebuilding a data centre. Third, alignment: the cube must be indexable by the same spatial and temporal units as the social data. The access method affects all three, which is why it deserves explicit methodological treatment.

## 3. Three generations of the workflow

Each generation moved the point at which unwanted data are discarded closer to the source. The first discarded nothing; the second discarded data after transfer; the third never transfers them. A fourth generation, now being built, turns the derived cube itself into a queryable service.

\[embedded content: Four generations of the Senegal climate-cube workflow\]

Only Generation 3 cuts the area of interest on the provider's server; Generations 1 and 2 transfer the whole Meteosat disk first. Dashed boxes are planned.

### 3.1 Generation 1: download, process, keep everything

The first workflow followed a staged-storage model familiar from many climate projects. Complete daily NetCDF files were retrieved with wget from the provider's HTTP archive. CDO clipped them to the Senegal bounding box (`sellonlatbox`) and performed temporal operations; GDAL handled format conversion and reprojection where needed. Three tiers were kept on disk:

- **raw**: the original provider files, unchanged;
- **interim**: clipped, cleaned or aggregated intermediates;
- **final**: analysis-ready outputs, eventually written to Zarr.

The design had real merits. Keeping raw files guaranteed that any step could be redone without re-downloading, and CDO is fast, well documented and widely trusted in climate science. The approach was also transparent to colleagues used to file-based workflows.

Its costs grew with the archive. Each daily file covers the full Meteosat disk, while the study area is a small window over Senegal, so the raw tier held mostly irrelevant pixels. Storage roughly tripled because each date existed in three forms. Provenance lived partly in shell history and directory names, which made it hard for collaborators to reconstruct exactly which files and commands produced a given final array.

### 3.2 Generation 2: stream to a temporary file, keep only the clip

The second workflow aimed to stop accumulating raw data. Each file was streamed over HTTPS (with wget or Python `requests`) into a temporary directory, clipped immediately, and the full file deleted. Only the regional subset was retained and appended to the cube. In the current code this survives as two baselines: `http-cdo`, which clips with CDO, and `http`, which opens the temporary file with xarray and selects the bounding box directly.

This generation reflected a partial understanding of "on-the-fly" processing that is worth stating plainly, because it is common. Deleting the raw file after clipping reduces persistent storage, but it does not reduce what crosses the network: every byte of every full-disk file is still transferred. It also does not remove the per-file peak in temporary disk and memory, because the whole file must exist locally, at least briefly, before it can be clipped. With parallel workers, several full files can exist at once. The workflow is therefore leaner in what it keeps but not in what it moves or touches. In practice it can feel heavier than Generation 1 during runs, because the cost of each file is concentrated into a short burst rather than spread across a separate download phase.

The lesson was that "processing on the fly" only pays off if subsetting happens before the data leave the server.

### 3.3 Generation 3: OPeNDAP/DAP4 server-side subsetting

The third workflow addresses the source of waste. The LSA SAF also publishes its products through a THREDDS Data Server, which offers OPeNDAP access alongside plain HTTP file serving. Using DAP4, the client asks the server for the dataset's metadata (the DMR), reads the latitude and longitude coordinate arrays, works out the index ranges that fall inside the bounding box, and then requests only that hyperslab of the scientific variable. The server reads the file locally and returns the subset.

On the client side, `pydap` handles the protocol and `xarray` presents the result as a labelled dataset. Opening a remote dataset is lazy: nothing beyond metadata is transferred until values are actually requested. From there, the regional array can go straight into an analysis, a sharded Zarr v3 store, an Icechunk repository, or a chunked NetCDF file. There is no raw tier, no temporary file and no clipping step on the client.

Three features distinguish this generation beyond reduced transfer. The request URL fully specifies the data used: dataset, variable and index range. The code path is identical whether one day or ten years are processed. And because the client receives arrays rather than files, the same access call can feed a dashboard or an API directly, which matters for the interactive climate explorer and mobility board used in CLIMB.

### 3.4 Generation 4 (in progress): re-publishing the derived cube

The final step reverses the direction of flow. Once the regional, harmonised cube exists, it can itself be published so that others do not repeat the extraction. Two complementary routes are planned. A STAC collection will describe each product and date as an item with its footprint, time, source granules and code version, pointing at the Zarr arrays. An OPeNDAP endpoint (THREDDS or Hyrax) over the same cube will let users in R, MATLAB, Python or GIS tools request their own sub-regions and periods by URL, without needing to know Zarr. The GeoParquet index already produced by the pipeline (Section 4.5) is the seed of the STAC catalogue.

The workflow then becomes symmetric: OPeNDAP in, to extract only what the study needs from the provider; STAC and OPeNDAP out, so that the derived product is findable and subsettable for collaborators in other disciplines.

## 4. Methods: the portable pipeline

The current pipeline is a small, open Python package (`lsa_dap4_portable`) that runs identically on Windows, Linux and Docker and implements all four access methods behind one interface. It has five stages: discovery, verification, retrieval and subsetting, cube writing, and indexing.

### 4.1 Data sources

The pilot uses three products from the EUMETSAT Satellite Application Facility on Land Surface Analysis (LSA SAF), derived from SEVIRI on Meteosat Second Generation (Trigo et al. 2011). They were chosen because each captures a pathway through which climate can affect rural livelihoods in Senegal.

| Product | LSA SAF code | Variable meaning | Relevance to mobility | Native coverage |
|---------------|---------------|---------------|---------------|---------------|
| FAPAR | MDFAPAR | Fraction of absorbed photosynthetically active radiation | Vegetation productivity, crop and pasture condition | MSG full disk, daily |
| LAI | MDLAI | Leaf area index | Canopy density, agricultural season progress | MSG full disk, daily |
| METREF | METREF | Reference evapotranspiration | Atmospheric water demand, drought stress | MSG full disk, daily |

Each product is available both as NetCDF-4 files on an authenticated HTTPS archive and through a THREDDS Data Server offering DAP2 and DAP4 endpoints. The same physical file can thus be retrieved whole or subset remotely, which is what makes a controlled comparison possible.

The study region is a bounding box covering Senegal: 17.3°W to 11.2°W and 12.2°N to 16.8°N (configured as `bbox: [-17.3, 12.2, -11.2, 16.8]`). The default benchmark month is June 2015, the onset of the rainy season, with an earlier smoke test on 19 January 2004.

### 4.2 Discovery and verification

A manifest (`assets.csv`) lists, for each product and date, the matched HTTP and DAP4 URLs of the same source file. It can be filled by hand or generated by the `discover` command, which parses a monthly THREDDS XML catalogue, checks that it advertises both `DAP4` and `HTTPServer` services, and pairs the two URLs for every matching file. The pipeline deliberately refuses to guess endpoints or to relabel DAP2 as DAP4.

Before any benchmark, the `probe` command requests each dataset's `.dmr` document, confirms that the response is a genuine DAP4 Dataset Metadata Response, opens the dataset through pydap and reads sample values. A separate script (`probe_lsasaf.py`) tests candidate DAP2 and DAP4 paths while reading at most 2 MiB of metadata, never a full raster. Access errors are reported rather than silently retried through another method: 401/403 indicate authentication or access restrictions, 404 a wrong path or unsupported protocol.

### 4.3 Retrieval and subsetting

All four methods end in the same function, which selects the scientific variable, slices it to the bounding box using the actual coordinate order (MSG products store latitude descending), drops singleton dimensions, renames axes to `latitude` and `longitude`, and loads the result into memory as float32. What differs is how the data reach that function:

1.  **wget**: GNU wget writes the full file to a private temporary directory; CDO clips it with `sellonlatbox`; xarray reads the clip. Credentials are passed through a temporary, permission-restricted wgetrc file rather than command-line arguments.
2.  **http-cdo**: Python `requests` streams the full file to temporary disk in 1 MiB blocks; CDO clips it; xarray reads the clip.
3.  **http**: as above, but xarray opens the full temporary file with the h5netcdf engine and selects the bounding box itself, removing CDO.
4.  **dap4**: xarray opens a `dap4://` URL with the pydap engine using an authenticated session. Coordinates are read first; the selection is translated into index ranges; only the subset is requested from the server. No temporary file is created.

Methods 3 and 4 form the cleanest comparison, because they share the same Python stack and differ only in whether subsetting happens before or after transfer. Methods 1 and 2 reproduce the legacy pipelines for context. For the DAP4 path, the expected reduction in transferred array data is set by the ratio of the regional window to the full grid:

``` latex
R = 1 - \frac{n_{lat}^{AOI} \cdot n_{lon}^{AOI}}{N_{lat} \cdot N_{lon}}
```

where n are the numbers of grid cells inside the bounding box and N those of the full product grid. Metadata, coordinate arrays and protocol overhead are added on top, and compression on both sides means the ratio is an upper bound on byte savings rather than an exact figure. Measured transfer should be reported alongside it (Section 5).

| Metric | Manual PyDAP + Xarray | Native Xarray | Native datastore |
|----|----|----|----|
| Metadata/opening time | 0.25–0.45 s | 5.69 s | 0.23 s for metadata |
| Regional retrieval | 0.37–0.55 s | 0.82 s | 0.59 s |
| Total execution | 1.34–1.74 s | 6.53 s | **1.62 s** |
| Lazy raster access | No | Yes | Yes |
| Automatic CF decoding | Manual invocation | Yes | Yes |
| Source metadata preservation | Partial | Yes | Yes |
| Dask integration | After retrieval | Native | Native |
| Control over PyDAP | High | Moderate | High |

The output is a Zarr v3 store (`cube.zarr`) with one group per product, each holding native-resolution coordinates and a three-dimensional `data` array with dimensions `(time, latitude, longitude)`. Default encoding settings are float32, Zstandard compression at level 5, inner chunks of (1, 128, 128) and shards of (8, 256, 256), with NaN as fill value. Time is stored as days since 1970-01-01 on the proleptic Gregorian calendar, and source units, long names and standard names are copied into array attributes.

Sharding groups many small chunks into one storage object, which keeps file counts manageable on ordinary file systems while preserving fine-grained reads. The (1, 128, 128) inner chunk favours daily maps; long time-series extraction at single points would favour a time-heavy chunking, and the choice should follow the dominant query in the application. These settings are starting values, not tuned optima.

As an option, the same arrays can be written to an Icechunk repository. Icechunk adds transactional commits and snapshot identifiers, so a specific version of the cube can be cited and reopened exactly. Benchmarks keep the storage backend fixed across methods so that storage effects are not confused with access effects.

The writer verifies that every incoming slice has exactly the same latitude and longitude vectors as the first. A changed grid stops the run. Dates are fetched in batches equal to the shard's time length (eight), in parallel threads, and written by a single coordinating writer to avoid concurrent writes into one shard.

### 4.5 Spatial–temporal index

Alongside the cube, the pipeline writes `index.parquet`, a GeoParquet table with one row per product and date. Each row records the footprint polygon (the pixel-edge bounding box in EPSG:4326), date, product, access method, array path, time index within the array, storage type, relative store path and, for Icechunk, the snapshot identifier.

The index serves three purposes. It lets a user find slices by place and time with ordinary GIS or dataframe tools, without opening the cube. It links each logical slice to an immutable snapshot for reproducibility. And it maps almost one-to-one onto STAC items, which is the route to Generation 4. The index describes logical daily slices, not physical chunk byte offsets; it complements, rather than replaces, Zarr's own metadata.

### 4.6 Portability and reproducibility

The environment is defined with `uv` and a lock file, and a Dockerfile builds a Linux image that includes wget, CDO and Icechunk so that legacy baselines run on Windows hosts too. Configuration lives in a short YAML file (month, bounding box, product variables, chunk and shard shapes). Credentials are read from a local `.env` file excluded from version control and from the Docker build context. Output directories must not already exist, so runs cannot silently overwrite each other.

Two current constraints are worth stating. The subsetting function assumes regular one-dimensional latitude–longitude coordinates and only singleton extra dimensions; projected or curvilinear products need a separate adapter. And the CDO baselines clip but do not regrid, so all methods preserve the native grid.

## 5. Evaluation framework and benchmark design

A fair comparison changes one thing at a time: here, only the access method. The benchmark holds constant the source observations, native grid, bounding box, output format, compression, chunking and worker counts, and validates that every method produces the same numbers before any timing is interpreted.

### 5.1 Criteria

Eight criteria cover the technical and the interdisciplinary sides of the choice. The first five are measured; the last three are assessed against documented properties of each workflow.

| \# | Criterion | Measure | How obtained |
|------------------|------------------|------------------|------------------|
| C1 | Wall time | Seconds per run; read and write time separately | `time.perf_counter` around read and write batches |
| C2 | Transferred volume | Bytes received from the provider | Network counters or proxy logs (to be added; see 5.4) |
| C3 | Temporary storage | Peak MiB in the run's temporary directory | Sampled every 50 ms |
| C4 | Memory | Peak resident set size of the process tree, MiB | `psutil`, sampled every 50 ms |
| C5 | Persistent storage | Final store size in bytes | Recursive size of `cube.zarr` or Icechunk repo |
| C6 | Output equivalence | Coordinates and values identical within tolerance | `xr.align(join='exact')` and `assert_allclose(rtol=1e-6, atol=1e-6)` |
| C7 | Provenance | Can a third party identify the exact inputs and operations? | Inspection of manifests, URLs, index and snapshots |
| C8 | FAIR alignment and reuse | Findable, accessible, interoperable, reusable outputs (Wilkinson et al. 2016) | Assessment against FAIR principles |

C6 is a gate, not a score. A method that is fast but returns different values is not a valid alternative, so timings are only compared after equivalence is confirmed.

### 5.2 Benchmark protocol

The `benchmark.py` launcher builds every combination of method, worker count and repeat, shuffles the order with a fixed seed (42) and runs each combination as a fresh Python process. The default design compares `http` and `dap4` at 1, 4 and 8 workers with three repeats, giving 18 runs; the legacy design adds `wget` and `http-cdo` for 36. Shuffling spreads server load, network conditions and caching effects across methods instead of letting them accumulate on whichever runs last.

Each run writes `metrics.json`; a summary script collates all runs into `summary.csv`. Medians across repeats are reported, with the range, because network-bound timings are skewed. Results must be labelled with operating system, machine, network, provider and package versions, and Docker runs must not be pooled with native runs.

### 5.3 Expected pattern across generations

The table below summarises how the three generations should compare on each criterion, based on their design. It states directions, not measured magnitudes, and the benchmark exists to test it.

| Criterion | Gen 1: download + keep all | Gen 2: stream + clip | Gen 3: DAP4 subset |
|------------------|------------------|------------------|------------------|
| C1 Wall time | Long; full transfers plus CDO steps | Long; full transfers, fewer stored steps | Expected shorter for small AOIs; latency-bound per request |
| C2 Transferred volume | Full files | Full files | Regional subset plus metadata |
| C3 Temporary storage | None separate; raw tier is permanent | One full file per worker at peak | Near zero |
| C4 Memory | Moderate; tool-dependent | Higher bursts while full files are open | Subset-sized arrays only |
| C5 Persistent storage | Raw + interim + final | Final only | Final only |
| C6 Equivalence | Reference | Must match | Must match |
| C7 Provenance | Spread across directories and shell history | Code-based, but source bytes not retained | Request URL specifies dataset, variable and index range; manifest + index + snapshot |
| C8 FAIR / reuse | Hard to share; large | Shareable final cube | Shareable cube; ready for STAC/OPeNDAP re-hosting |

Two conditions could reverse the timing advantage. When the area of interest approaches the full grid, DAP4 transfers nearly as much as a download but adds protocol overhead. And when a server is slow to decode and subset compressed files, or throttles parallel requests, its response time can exceed a fast bulk transfer. The benchmark at several worker counts is designed to show where those effects appear.

### 5.4 Current status and measurement gaps

The HTTP path has been verified end to end on a known FAPAR file, and a direct pydap DAP4 test against the LSA SAF THREDDS server retrieves a regional FAPAR subset and decodes scale factors and fill values. Full multi-product monthly benchmarks remain to be run; their results will populate Section 5.3 with measured values. Questions still open:

- Exact transferred bytes (C2) are not yet recorded. Adding OS-level network counters or a logging proxy would turn the expected reduction R (Section 4.3) into a measured one.
- Memory and disk are sampled at 50 ms, so short peaks can be missed, and process RSS can double-count shared pages.
- Provider rate limits and security filters (the probe scripts already detect CrowdSec blocks) can affect parallel DAP4 runs and must be reported if encountered.
- Variable names for LAI and METREF must be confirmed against each product's metadata before monthly runs.

## 6. Application: climate and mobility in Senegal

The cube's purpose in CLIMB is to supply climate indicators that can be joined to mobility observations at matching places and times. This section describes that link and what it demands of the data layer; substantive findings on climate–mobility associations are reported separately.

### 6.1 From pixels to the units where people move

Mobility data are rarely gridded. They arrive as counts or flows between administrative units, as survey records geocoded to villages or districts, or as aggregated indicators from mobile networks. The climate cube must therefore be summarised to those units. The pipeline supports this in three steps:

1.  **Spatial aggregation.** Administrative boundaries for Senegal are intersected with the cube grid, and each unit receives zonal statistics (mean, and where meaningful, percentiles or the share of pixels under a threshold) for FAPAR, LAI and METREF. Because the GeoParquet index stores footprints in EPSG:4326, the same spatial join logic applies to the index and to the boundaries.
2.  **Temporal alignment.** Daily values are aggregated to the time step of the mobility data, such as weeks, months or agricultural seasons. In Senegal the rainy season, roughly June to October, structures both crop outcomes and seasonal labour migration (Lalou and Delaunay 2017), so seasonal windows and lags are more informative than calendar years.
3.  **Anomalies.** Indicators are expressed as departures from a reference climatology for the same unit and calendar period, for example standardised anomalies of FAPAR during the growing season. This separates unusual conditions from the normal geography of the Sahel–Sudanian gradient.

The resulting table has one row per unit and period, with climate indicators as columns. It can be joined directly to the mobility table on the same keys.

### 6.2 Analysis enabled

With both sides on shared keys, CLIMB can compute co-occurrence statistics between climate anomalies and mobility changes, test lagged associations, and stratify by livelihood zone. These are standard designs in the climate–migration literature, which has repeatedly linked household or census migration data in Senegal to gridded climate measures at district level (Gray and Wise 2016; Nawrotzki and Bakhtsiyarava 2017). What the data layer adds is the ability to change the question cheaply. If a reviewer asks for a different season definition, an additional variable, a finer boundary set or a longer reference period, the climate extraction can be rerun from the manifest rather than rebuilt from downloaded archives.

### 6.3 Interactive access for non-specialists

Two browser-based tools sit on top of the outputs: a climate explorer that reads the Zarr cube directly in the browser and a mobility dashboard. Because Zarr exposes chunks over plain HTTP, the explorer can display any date or region without a dedicated map server. Making climate and mobility layers viewable side by side is often what lets partners from public administration, NGOs or the social sciences engage with the analysis rather than receive its conclusions.

### 6.4 What the application requires of the data layer

The Senegal case makes four requirements concrete:

- **Small region, long record.** The study needs years of daily data for a window that is a small part of each source file. This is the regime in which server-side subsetting gives the largest relative benefit.
- **Repeatability under changing questions.** Social-science collaborators revise units, periods and variables during the project. Extraction must be cheap to redo and exactly specified.
- **Asymmetric openness.** Climate inputs are openly licensed after registration; mobility data are often restricted for privacy reasons. A publishable climate cube with a STAC catalogue lets the open half of the analysis be shared and checked in full, while the restricted half remains under its own governance.
- **Versioned links.** When a published result depends on a particular cube version, the snapshot identifier in the index lets readers retrieve that exact version, even if the cube is later extended.

## 7. Discussion

OPeNDAP is the right tool when the authoritative data stay on a provider's server as NetCDF or HDF5, the user needs a small part of each file, and the result must be reproducible by people who do not run storage infrastructure. Outside that regime, other paradigms can be better.

### 7.1 Why OPeNDAP fits this case

Four properties make protocol-level access a good match for regional climate–mobility cubes.

**It works with the archive as it is.** Operational providers such as the LSA SAF keep NetCDF files on their own servers and are unlikely to republish decades of data as Zarr soon. OPeNDAP needs no reformatting by the provider and no copy by the user. Virtual-Zarr tools could in principle index the same files, but they require byte-range access to the original objects, which authenticated file servers do not always offer, and they inherit the fragilities noted in Section 2.4.

**It moves the question, not the file.** The client sends coordinates of interest and receives the corresponding array. The cost of the request scales with the size of the answer rather than the size of the archive. For a Senegal window on a full-disk product, this is the difference between transferring a region and transferring a hemisphere.

**It makes provenance explicit.** A DAP request names the dataset, the variable and the index range. Together with the manifest and the GeoParquet index, this yields a precise, machine-readable record of what entered the cube. In Generations 1 and 2 the equivalent information was implicit in files that were later deleted or in commands that were not logged.

**It lowers the barrier for collaborators.** A social scientist with R or Python can open the same URL and get the same array, without installing CDO or managing terabytes. The protocol has been read natively by mainstream scientific software for two decades, so this is not a niche dependency.

### 7.2 When OPeNDAP is not the best choice

The benefits shrink or reverse under several conditions:

- **Large or global regions.** As the area of interest approaches the full grid, the transfer saving disappears and per-request overhead dominates. Bulk download, or reading cloud-native copies, becomes more efficient.
- **Many small requests.** Point extraction across thousands of locations and dates can generate request storms. Batching requests or building a local regional cube first, as done here, avoids this.
- **Server limits.** THREDDS and Hyrax impose maximum response sizes and may throttle concurrent clients. Security layers can block automated access. Server-side decompression and subsetting also consume provider resources, which raises questions about fair use at scale.
- **Data already in object storage.** Where providers publish Zarr or COG in public cloud buckets, direct byte-range access avoids a server altogether and parallelises well. Hyrax with DMR++ narrows this gap by serving archival files from object storage efficiently, but it requires provider adoption.
- **Server availability.** The workflow depends on a running endpoint. Downloaded archives remain readable if a service is retired; a protocol endpoint does not. Keeping the derived cube, with its manifest and index, mitigates this for the study's own needs.

### 7.3 OPeNDAP in, STAC and OPeNDAP out

These considerations suggest a hybrid pattern rather than a single winner. Server-side subsetting is used at the boundary with the provider, where it removes waste and records provenance. Inside the project, the regional cube is stored in an analysis-ready, cloud-optimised format (Zarr v3, optionally versioned with Icechunk), which suits repeated analysis and browser visualisation. At the boundary with collaborators, the cube is re-published through STAC for discovery and an OPeNDAP endpoint for subsetting by tools that do not speak Zarr.

This arrangement treats each paradigm as a solution to a different problem: OPeNDAP for selective access to someone else's archive, Zarr for efficient storage and analysis of one's own cube, and STAC for describing that cube so others can find and trust it. In an interdisciplinary project, the last of these may matter most, because it determines whether the climate side of a finding can be inspected by people outside climate science.

### 7.4 Limitations

This paper documents one provider, one region and three products. LSA SAF products on regular latitude–longitude grids are well suited to DAP subsetting; native satellite projections, curvilinear grids or very high-resolution imagery would need adaptation, and conclusions may not transfer to them. Measured benchmark results are pending, and network volume is not yet recorded directly. The comparison of generations is partly retrospective: Generations 1 and 2 are reproduced as baselines in the current code rather than re-run in their original form. Finally, the pipeline's reliance on authenticated provider services means reproducibility depends on others obtaining the same access, which is common for operational satellite data but should be stated in any published analysis.

## 8. Conclusion

The access method is part of the method. Building the same Senegal climate cube three times showed that where data are discarded — never, after transfer, or before transfer — shapes storage, run-time behaviour, provenance and the ability of non-specialists to rerun the work. Deleting raw files after download, the intuitive notion of "on-the-fly" processing, reduces what a project keeps but not what it moves. Protocol-level subsetting through OPeNDAP/DAP4 changes the unit of work from files to questions, and records those questions in a form others can repeat.

For interdisciplinary climate–mobility research, that change matters as much as speed. It lets climate inputs be specified exactly, re-extracted cheaply when social-science collaborators revise units and periods, and published openly even when the mobility data cannot be. The portable benchmark presented here provides a controlled way to test the efficiency side of this claim; the planned STAC and OPeNDAP re-hosting of the derived cube addresses the reuse side.

Three next steps follow. First, complete the multi-product monthly benchmark with direct network measurement. Second, publish the Senegal cube with a STAC catalogue built from the GeoParquet index and an OPeNDAP endpoint over the same arrays. Third, extend the adapter to projected and curvilinear grids so the approach can serve other providers and regions in the CLIMB network.

## References

Abernathey, R. P., Augspurger, T., Banihirwe, A., Blackmon-Luca, C. C., Crone, T. J., Gentemann, C. L., Hamman, J. J., Henderson, N., Lepore, C., McCaie, T. A., Robinson, N. H. and Signell, R. P. (2021). Cloud-native repositories for big scientific data. *Computing in Science & Engineering*, 23(2), 26–35. [doi:10.1109/MCSE.2021.3059437](https://doi.org/10.1109/MCSE.2021.3059437)

Appel, M. and Pebesma, E. (2019). On-demand processing of data cubes from satellite image collections with the gdalcubes library. *Data*, 4(3), 92. [doi:10.3390/data4030092](https://doi.org/10.3390/data4030092)

Cornillon, P., Gallagher, J. and Sgouros, T. (2003). OPeNDAP: Accessing data in a distributed, heterogeneous environment. *Data Science Journal*, 2, 164–174. [doi:10.2481/dsj.2.164](https://doi.org/10.2481/dsj.2.164)

Cornillon, P., Adams, J., Blumenthal, M. B., Chassignet, E., Davis, E., Hankin, S., Kinter, J., Mendelssohn, R., Potemra, J. T., Srinivasan, A. and Sirott, J. (2009). NVODS and the development of OPeNDAP. *Oceanography*, 22(2), 116–127. [doi:10.5670/oceanog.2009.43](https://doi.org/10.5670/oceanog.2009.43)

Fussell, E., Hunter, L. M. and Gray, C. L. (2014). Measuring the environmental dimensions of human migration: The demographer's toolkit. *Global Environmental Change*, 28, 182–191. doi:10.1016/j.gloenvcha.2014.07.001

Gallagher, J., Potter, N., Sgouros, T., Hankin, S. and Flierl, G. (2007). *The Data Access Protocol — DAP 2.0*. NASA ESE-RFC-004.1.1. [Earthdata](https://www.earthdata.nasa.gov/sites/default/files/imported/ESE-RFC-004v1.1.pdf)

Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D. and Moore, R. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, 202, 18–27. doi:10.1016/j.rse.2017.06.031

Gray, C. and Wise, E. (2016). Country-specific effects of climate variability on human migration. *Climatic Change*, 135, 555–568. [PMC4832924](https://pmc.ncbi.nlm.nih.gov/articles/PMC4832924)

Hoffmann, R., Dimitrova, A., Muttarak, R., Crespo Cuaresma, J. and Peisker, J. (2020). A meta-analysis of country-level studies on environmental change and migration. *Nature Climate Change*, 10, 904–912. doi:10.1038/s41558-020-0898-6

Hoffmann, R., Šedová, B. and Vinke, K. (2021). Improving the evidence base: A methodological review of the quantitative climate migration literature. *Global Environmental Change*, 71, 102367. [IIASA PURE](https://pure.iiasa.ac.at/id/eprint/17445/1/1-s2.0-S0959378021001461-main.pdf)

Lalou, R. and Delaunay, V. (2017). Seasonal migration and climate change in rural Senegal: A form of adaptation or failure to adapt? In B. Sultan et al. (eds.), *Rural Societies in the Face of Climatic and Environmental Changes in West Africa*. IRD Éditions. [OpenEdition](https://books.openedition.org/irdeditions/12370)

Lewis, A., Oliver, S., Lymburner, L., Evans, B., Wyborn, L., Mueller, N. et al. (2017). The Australian Geoscience Data Cube — Foundations and lessons learned. *Remote Sensing of Environment*, 202, 276–292. doi:10.1016/j.rse.2017.03.015

Mahecha, M. D., Gans, F., Brandt, G., Christiansen, R., Cornell, S. E., Fomferra, N. et al. (2020). Earth system data cubes unravel global multivariate dynamics. *Earth System Dynamics*, 11, 201–234. [doi:10.5194/esd-11-201-2020](https://doi.org/10.5194/esd-11-201-2020)

NASA PO.DAAC (n.d.). OPeNDAP in the cloud. [podaac.jpl.nasa.gov](https://podaac.jpl.nasa.gov/opendap-in-the-cloud)

Nawrotzki, R. J. and Bakhtsiyarava, M. (2017). International climate migration: Evidence for the climate inhibitor mechanism and the agricultural pathway. *Population, Space and Place*, 23(4), e2033. [PMC5608457](https://pmc.ncbi.nlm.nih.gov/articles/PMC5608457)

OPeNDAP (2024). DMR++: How to build and deploy. [DMR++ documentation](https://opendap.github.io/DMRpp-wiki/DMRpp.html); Hyrax data server guide, [Master Hyrax Guide](https://opendap.github.io/hyrax_guide/Master_Hyrax_Guide.html)

Schulzweida, U. (2023). *CDO User Guide* (version 2.3.0). Zenodo. doi:10.5281/zenodo.10020800

STAC contributors (2024). SpatioTemporal Asset Catalog specification. https://stacspec.org

Trigo, I. F., DaCamara, C. C., Viterbo, P., Roujean, J.-L., Olesen, F., Barroso, C. et al. (2011). The Satellite Application Facility for Land Surface Analysis. *International Journal of Remote Sensing*, 32(10), 2725–2744. [doi:10.1080/01431161003743199](https://doi.org/10.1080/01431161003743199)

VirtualiZarr developers (2025). VirtualiZarr documentation. [virtualizarr.readthedocs.io](https://virtualizarr.readthedocs.io/)

Wilkinson, M. D., Dumontier, M., Aalbersberg, I. J. et al. (2016). The FAIR Guiding Principles for scientific data management and stewardship. *Scientific Data*, 3, 160018. doi:10.1038/sdata.2016.18

Software: xarray (Hoyer and Hamman 2017, *Journal of Open Research Software*, 5(1), 10), pydap, zarr-python v3, Icechunk, GeoPandas, uv. Code: [github.com/khizerzakir/lsa_dap4_portable](https://github.com/khizerzakir/lsa_dap4_portable)

*Check before submission:* Schulzweida (2023) DOI and version, STAC citation form, and the full author lists marked "et al." should be verified against the target journal's style.