# Measurements

Taken in October 2026. One test used a real full-size file. The rest used a small test file on Linux. Nothing was measured on Fargate.

## Full size

One real ODIAC month (June 2000), read from S3, inside the deployed Airflow worker image, with memory capped at 4 GB.

| | Old | Streaming |
|---|---|---|
| Peak memory | about 19 GB | 1.29 GB |
| Pixels, at full resolution and all 7 overviews | | identical |
| Min, max, mean | | identical |
| Standard deviation | 1068.9502 (float32) | 1068.9976 (float64, correct) |

Settings: 512-row chunks, 512 MB GDAL cache, 4 threads.

The old code could not run under the 4 GB cap, so its 19 GB is the small-scale result below multiplied up.

This file was read from a laptop at about 2 MB/s, so the time it took says nothing about speed inside AWS.

## Small scale

A made-up 10800 by 5400 file, stored the same way as ODIAC, in a Linux container capped at 6 GB. Loaded whole, the file is 233 MB. That is 1/16 of an ODIAC month.

### Memory for one file

| Code | Peak memory, as a multiple of the file |
|---|---|
| Old | 5.09, 5.09, 5.10 (three runs) |
| Old, inside the deployed worker image | 5.02 |
| Old, with only the write and statistics fixed | 2.87 to 2.94 |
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

GDAL made 94 range requests for the one file, about 9 per chunk. It never downloaded the file whole.

## Library versions

| Library | Version |
|---|---|
| rasterio | 1.3.11 |
| GDAL | 3.9.2 |
| rioxarray | 0.18.2 |
| xarray | 2025.6.1 |
| numpy | 1.26.4 |
| Python | 3.11 |

Two behaviors this code depends on may change between versions: `to_raster` needing `lock` to stream, and `GDAL_CACHEMAX` being read as bytes. Check both after an upgrade.

## Not measured

- Anything on Fargate, including how fast S3 reads are inside AWS.
- Ten full-size files at once.
- A full-size file with the 256 MB cache. The 1.1 GB figure is worked out from the 512 MB result.
- Any dataset other than ODIAC.
- NetCDF files, files with several bands, and transforms that need the whole file at once, such as reprojection.
