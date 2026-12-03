# Publish climate cube data as OPeNDAP DAP4 on DestinE

## Architecture

```text
              Authoritative Sahel Zarr v3 cube
                           |
             +-------------+----------------+
             |                              |
       Zarr-VIZ browser                   publish.py
       MapLibre/CarbonPlan                selected time/AOI
             |                              |
       HTTP(S) Zarr store               NetCDF4 (.nc)
                                            |
                                    Hyrax or THREDDS
                                            |
                                        DAP4 / DMR
                                            |
                                      PyDAP / Xarray
```

Zarr itself is not automatically an OPeNDAP endpoint. Publishing the same data
through DAP4 requires a server that can read the stored scientific format.
Start with ONE NetCDF4 publication asset; do not duplicate the whole cube before
validating a direct Zarr adapter or a virtual publication approach.

## 1. Export a small public dataset

From `lsasaf_unified`:

```bash
uv run --no-project python publish.py data/fapar.zarr \
  public/fapar_200402.nc --variable FAPAR \
  --start 2004-02-01 --end 2004-02-29 \
  --bbox -17.3 12.2 -11.2 16.8
```

The input must be an **existing local Zarr store**. The exporter performs only
selected date/variable/AOI publication and writes a single final `.nc`; the
short-lived staged output `.tmp.nc` is removed on success/failure. Verify CF
attributes, CRS, units, grid mapping, fill values, intended public licence and
source provenance before publishing. The publishing tool does not invent these.

## 2. Run Hyrax locally / on an authorised VM

Official documentation: https://github.com/OPENDAP/hyrax-docker and
https://opendap.github.io/hyrax_guide/Master_Hyrax_Guide.html

```bash
docker pull opendap/hyrax:latest
docker run -d --name sahel-hyrax \
  -p 127.0.0.1:8080:8080 \
  --mount type=bind,src="$(pwd)/public",dst=/usr/share/hyrax,readonly \
  opendap/hyrax:latest
```

Use a pinned/approved image tag for deployments; `latest` is a prototype.
The documented container data mount is `/usr/share/hyrax`. Check that the
container starts and displays `fapar_200402.nc` in its listing. The endpoint
prefix depends on server configuration; do not assume paths until listed.

Typical public-facing routes (examples, not deployed):

```text
https://data.example.org/opendap/fapar_200402.nc.dmr.html
https://data.example.org/opendap/fapar_200402.nc.dmr
https://data.example.org/opendap/fapar_200402.nc.dap
```

Check actual endpoint responses, not just HTTP 200 on an HTML page:

```bash
curl -fsS 'http://127.0.0.1:8080/opendap/fapar_200402.nc.dmr' | head -c 200
```

Then use a PyDAP DAP4 client to read a small constrained window; check the
NetCDF dimensions, coordinates and numerical values against original Zarr.

## 3. DestinE Islet deployment decisions

DestinE Islet offers VM, network and storage capabilities, but public exposure
is not automatic. Before deployment confirm with your Islet project admins:

- sufficient quota and permission for a long-running container;
- an approved public IP/ingress/proxy, DNS and HTTPS certificate;
- security-group/firewall policy; private access if open publication is not allowed;
- volume/object store mount, data redistribution rights and egress limits;
- operational backups, rate limits, logging and access authentication.

Never expose the underlying source provider credentials, NETRC or the FastAPI
prototype directly to the internet. Prefer a VM-local Hyrax service behind a
TLS reverse proxy with limits. Restrict its file mount to the publication
assets, not your complete research drive.

DestinE Islet documentation:
https://destine-data-lake-docs.data.destination-earth.eu/en/latest/dedl-big-data-processing-services/Islet-service/Islet-service.html

## 4. Future: true single-copy publication

A fully single-copy solution depends on whether the selected OPeNDAP server
and handler can directly read the **actual Zarr v3 codecs, chunking and shards**
used by your cube, or whether a tested proxy can translate DAP4 constraint
expressions into Xarray/Zarr reads without duplicating data. This is a separate
prototype. VirtualiZarr references are NOT equivalent to publishing a computed
subset through DAP4, and should remain a separate experiment.

## Validate

Compare full and subset values, fill/mask treatment, coordinate order, CF
scale/offset, time values, metadata, network bytes, latency and concurrent users.
Do not claim DAP4 performance benefits merely from a metadata page working.
