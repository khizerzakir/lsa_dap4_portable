# Experiments
The root benchmark.py replaces individual test_dap4.py, test_pydap.py,
test_xarray_native.py and test_data_store.py for equivalent one-day comparisons.
legacy_portable.zip is the unchanged earlier pilot (HTTP / wget / CDO, asset catalogue,
Icechunk, comparison scripts and Docker examples). Its DAP4 reader predates the
working NETRC authentication and is NOT the production reader. Do not run its old
DAP4 or parallel benchmarks unchanged. For HTTP/CDO comparisons, confirm endpoints
and provider access independently. No raw baseline outputs are required in production.
