# Measurements

Taken in October 2026. One test used a real full-size file. The rest used a small test file on Linux. Nothing was measured on Fargate.

## Full size

One real ODIAC month (June 2000), read from S3, inside the deployed Airflow worker image, with memory capped at 4 GB.

| | Old | Streaming |
|---|---|---|
| Peak memory | about 19 GB, estimated | 1.29 GB, measured |
| Pixels, at full resolution and all 7 overviews | | identical |
| Min, max, mean | | identical |
| Standard deviation | 1068.9502 (float32) | 1068.9976 (float64, correct) |

Settings: 512-row chunks, 512 MB GDAL cache, 4 threads.

The old code could not run under the 4 GB cap. Its figure is the small-scale result below multiplied by 16.

The streaming figure is from the October prototype, which [`pipeline/streaming.py`](../pipeline/streaming.py) is a tidied copy of.

This file was read from a laptop at about 2 MB/s, so the time it took says nothing about speed inside AWS.

## The code in this repo, full size

Run on 2026-12-08. The same ODIAC month (June 2000), downloaded from the public ODIAC archive (`odiac2025_1km_excl_intl_0006.tif.gz` at db.cger.nies.go.jp) and read from local disk. Docker on an Apple-silicon Mac with x86 emulated, 8 CPUs, memory capped at 4 GB.

| Setting | Peak memory | Write | COG copy | Statistics | Total |
|---|---|---|---|---|---|
| **As published** (512 rows, 4 threads, 256 MB cache) | 1.03 GB | 13.6 s | 15.3 s | 4.8 s | 33.7 s |
| No `num_threads` | 1.03 GB | 13.6 s | 39.3 s | 4.9 s | 57.8 s |
| 1 thread | 0.50 GB | 14.5 s | 16.0 s | 5.0 s | 35.5 s |
| 2 threads | 0.68 GB | 13.7 s | 15.9 s | 5.0 s | 34.6 s |
| 8 threads | 1.74 GB | 13.7 s | 16.2 s | 5.0 s | 34.8 s |
| 256-row chunks | 0.67 GB | 32.1 s | 15.6 s | 4.8 s | 52.5 s |
| 1024-row chunks | 1.76 GB | 13.4 s | 15.6 s | 4.8 s | 33.8 s |
| 128 MB cache | 0.90 GB | 13.4 s | 15.7 s | 4.9 s | 34.0 s |
| 512 MB cache | 1.30 GB | 13.4 s | 12.3 s | 4.9 s | 30.5 s |
| Uncompressed intermediate file | 1.03 GB | 14.3 s | 9.5 s | 4.9 s | 28.6 s |

Every variant wrote a COG of 133,420,104 bytes, the same size as the old pipeline's COG for this month.

What the table says:

- **The published settings are a reasonable default.** Nothing here is much faster without costing memory or disk.
- **`num_threads` is the one setting that matters for speed.** Without it the COG copy takes 2.6 times as long.
- **256-row chunks are slow.** They do not line up with the 512-row output tiles.
- **An uncompressed intermediate file saves 5 seconds and costs 3.8 GB of disk**, against 100 MB compressed.
- **More read threads did not help from local disk.** From S3 they may.

Times are from an emulated CPU and local disk. Use them to compare settings with each other, not to predict Fargate.

`./check/run.sh`, run the same day on the small test file: old code 5.40 copies of the file, streaming 0.62, outputs identical.

## Small scale

A made-up 10800 by 5400 file, stored the same way as ODIAC, in a Linux container capped at 6 GB. Loaded whole, the file is 233 MB. That is 1/16 of an ODIAC month.

### Memory for one file

| Code | Peak memory, as a multiple of the file |
|---|---|
| Old | 5.09, 5.09, 5.10 (three runs) |
| Old, GDAL cache held to 100 MB | 4.54, 4.54 |
| Old, inside the deployed worker image | 5.02, 5.09, 5.09 |
| Old, with only the write and statistics fixed, 100 MB cache | 2.87 to 2.94 |
| Streaming | 0.46, 0.46 |
| Streaming, without the `MALLOC_` variables | 0.62 |

For the streaming rows, the GDAL cache and chunk rows were also cut to 1/16 (32 MB and 128 rows). Streaming memory does not grow with the file, so without that the comparison would be unfair to it.

### Time to write the COG

| Code | One thread | All CPUs |
|---|---|---|
| Old | 2.1 to 2.6 s | 0.6 to 0.8 s |
| Streaming | 2.2 to 2.6 s | 0.8 to 0.9 s |

The output was identical in every case. With four tasks running on four CPUs, the setting made no difference.

### GDAL cache size

| `GDAL_CACHEMAX` | Time for one file | Peak memory |
|---|---|---|
| 8 MB | 2.8 to 3.0 s | 210 MB |
| 32 MB | 2.3 to 2.4 s | 237 MB |
| 128 MB | 2.2 s | 400 MB |
| 512 MB | 2.2 s | 613 MB |

Past 32 MB, a bigger cache costs memory and saves no time. 32 MB is about one row of tiles at this width. At ODIAC's full width, one row of tiles is about 85 MB.

### More than one file

| Test | Result |
|---|---|
| One task, eight files in a row | Peak 40% above a single file by the third file, then flat |
| Four tasks at once | Four times the memory of one. 9 seconds, against 5 for one alone |

### Reading from S3

GDAL made 94 range requests for the one file, about 9 per chunk. It read the file in pieces, not as one download.

## Library versions

| Library | Version |
|---|---|
| rasterio | 1.3.11 |
| GDAL | 3.9.2 |
| rioxarray | 0.18.2 |
| xarray | 2025.6.1 |
| numpy | 1.26.4 |
| Python | 3.11 |

These are the versions in the small-scale test container. The deployed worker image, used for the full-size test, had the same rasterio, GDAL, xarray and numpy, with rioxarray 0.19.0.

Two behaviors this code depends on may change between versions: `to_raster` needing `lock` to stream, and `GDAL_CACHEMAX` being read as bytes. Check both after an upgrade.

## Not measured

- Anything on Fargate, including how fast S3 reads are inside AWS.
- Ten full-size files at once.
- The code in this repo reading from S3. It was run on a full-size file from local disk; the October prototype was run from S3.
- Any dataset other than ODIAC.
- NetCDF files, files with several bands, and transforms that need the whole file at once, such as reprojection.
