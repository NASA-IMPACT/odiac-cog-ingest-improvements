# The old code, step by step

One file is 3.7 GB when loaded whole. The old code peaked at 5.1 times that, about 19 GB.

| Step | Code | Copies of the file in memory |
|---|---|---|
| 1. Open | S3 object opened as an s3fs file object | 0 |
| 2. Transform | `xr.open_dataarray(file)`<br>`ds.where(ds != 0, -9999)` | up to 2.9, then 1.5 |
| 3. Statistics | `min`, `max`, `std`, `mean` on the array | 1.5 |
| 4. Write COG | `ds.rio.to_raster(path, driver="COG")` | 1.6 more |
| 5. Upload | COG uploaded to S3 | 1.5 |
| 6. Statistics again | `rasterio.open(cog).read()` | 1 more |

[`pipeline/old.py`](../pipeline/old.py) runs the same steps.

## Why three of the steps loaded the whole file

- **Transform.** The file was opened without `chunks=`. `ds != 0` read all of it to build the comparison, and `where` read all of it again to build the result.
- **Write COG.** GDAL cannot write a COG piece by piece. rasterio builds the whole output in memory, then hands it to GDAL.
- **Statistics again.** The finished COG was read back into a new array to compute four numbers.

## The run where it failed

On 2026-08-18 the DAG was given 12 files and allowed 10 tasks at once. All 10 landed in one 32 GB container and asked for about 190 GB between them.

| | |
|---|---|
| Task attempts, with retries | 23 |
| Attempts killed | 20 |
| COGs produced | 3 of 12 |
| Peak container memory | 98% |
| Peak container CPU | 49% |

The container had already been raised from 16 GB to 32 GB. That could not have helped: one file needs 19 GB.

## Fixing only part of it was not enough

Fixing the write and the second statistics pass, but leaving the transform alone, brought one file from 19 GB down to 9 to 11 GB. That is still one file at a time on 16 GB.

As long as the transform loads the whole file, memory cannot go lower. The read has to be chunked as well.
