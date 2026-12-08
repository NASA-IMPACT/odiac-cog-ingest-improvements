# How to write a conversion that streams

The goal: memory depends on the size of one chunk, not the size of the file. If a file twice as big needs twice the memory, something is loading it whole.

The complete code is [`pipeline/streaming.py`](../pipeline/streaming.py).

## Read

```python
da = rioxarray.open_rasterio(
    "s3://bucket/key.tif",
    chunks={"band": 1, "x": -1, "y": 512},
    lock=False,
)
```

- **`chunks=`** is what stops the file being loaded. Nothing is read until a chunk is needed, and then only that chunk.
- **The `s3://` URL**, not an s3fs file object, lets GDAL fetch only the bytes for that chunk.
- **`lock=False`** lets several threads read different chunks at once.

Pick the chunk shape from how the file is stored:

```python
rasterio.open(url).block_shapes   # ODIAC: [(1, 43200)]
```

ODIAC is stored one full-width row at a time, so a chunk is 512 full-width rows, 88 MB. Square 4096 by 4096 chunks would read every row about 11 times. If the file is stored in tiles, use a multiple of the tile size.

> ⚠️ Gotcha: keep the chunk height a multiple of the output tile height (512). With 256-row chunks the write took 32 seconds, against 14 with 512, because the chunks do not line up with the output tiles.

GDAL picks up the container's AWS role on its own (read from the GDAL 3.9.2 source, not tested on Fargate). A requester-pays bucket also needs `AWS_REQUEST_PAYER=requester`.

## Transform

```python
def odiac_transform(da):
    da = da.where(da != 0, -9999)
    da.rio.write_nodata(-9999, inplace=True)
    da.rio.write_crs("epsg:4326", inplace=True)
    return da
```

This is the same `where` that cost three copies in the old code. On a chunked array it runs on one chunk at a time.

The pipeline opens the file and passes the chunked array in. The transform must not open the file itself.

> ⚠️ Gotcha: `.values`, `.load()`, `.compute()` and `np.asarray()` each load the whole file. One of them anywhere in a transform undoes everything.

## Write

```python
da.rio.to_raster(
    "intermediate.tif", driver="GTiff", tiled=True,
    blockxsize=512, blockysize=512, compress="DEFLATE",
    BIGTIFF="IF_SAFER", num_threads="ALL_CPUS",
    lock=threading.Lock(),
)
rasterio.shutil.copy(
    "intermediate.tif", "final.tif",
    driver="COG", compress="DEFLATE", num_threads="ALL_CPUS",
)
```

A COG cannot be written in pieces, so writing one directly builds the whole output in memory. A plain tiled GeoTIFF can be written a chunk at a time. Write that to local disk first, then let GDAL copy it into a COG.

- **Compress the intermediate file.** Uncompressed it is 3.7 GB per file, and a Fargate container has 20 GB of disk by default.
- **`num_threads="ALL_CPUS"`** cut the COG copy from 39 seconds to 15 on a full-size file, at no cost in memory. GDAL compresses on one thread unless told otherwise. It does nothing when every CPU is already busy.

> ⚠️ Gotcha: for an output over 4 GB, add `BIGTIFF="IF_SAFER"` to the COG copy as well. GDAL's documentation says a compressed file is otherwise written as a classic TIFF, which cannot exceed 4 GB. ODIAC's output is 133 MB, so this was not tested here.

> ⚠️ Gotcha: `lock=threading.Lock()` is required. Without it, rioxarray calls `.values` on the whole array before writing and gives no warning.

## Statistics

```python
stats = RunningStats()
with rasterio.open("final.tif") as cog:
    for _, window in cog.block_windows(1):
        tile = cog.read(1, window=window).ravel()
        stats.add(tile[tile != -9999])
```

The old code read the whole COG back to compute four numbers. This reads one 512 by 512 tile at a time, about 1 MB, and keeps running totals.

- **Read by tile, not by row.** Reading 256 full-width rows at a time added about 90 MB of temporary arrays in the small-scale test.
- **Add up in float64.** The old float32 standard deviation was 1068.9502. The correct value is 1068.9976.

## Settings

In the code:

```python
rasterio.Env(
    GDAL_CACHEMAX=256 * 1024 * 1024,
    GDAL_HTTP_MAX_RETRY=5,
    GDAL_HTTP_RETRY_DELAY=2,
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
)
```

In the container's environment:

```
MALLOC_TRIM_THRESHOLD_=65536
MALLOC_MMAP_THRESHOLD_=131072
```

| Setting | Without it |
|---|---|
| `GDAL_CACHEMAX` | GDAL takes 5% of the machine's memory per process: 1.6 GB on a 32 GB container, more than the rest of the conversion uses |
| `MALLOC_` variables | Linux keeps freed memory, and the peak is about 30% higher |
| `GDAL_HTTP_MAX_RETRY` | One failed S3 request fails the file |
| `GDAL_DISABLE_READDIR_ON_OPEN` | GDAL lists the whole S3 prefix every time it opens a file |

> ⚠️ Gotcha: `rasterio.Env` reads a plain integer `GDAL_CACHEMAX` as bytes. `512` means 512 bytes, not 512 MB.

> ⚠️ Gotcha: GDAL does not retry a response that arrives short. The file fails with a read error. It does not write bad pixels. We saw this only from a laptop on a slow link.

## Check it

These two checks caught the mistakes made while writing this code.

- **Run one full-size file under `docker run --memory 4g`.** If anything loads the whole file, the run is killed. [`check/measure_memory.py`](../check/measure_memory.py) prints the peak.
- **Compare the output with the old output.** [`check/compare.py`](../check/compare.py) checks the header, every pixel, and every overview.

[`check/make_synthetic.py`](../check/make_synthetic.py) writes a small file stored the same way as ODIAC, so both checks take seconds.

> ⚠️ Gotcha: measure memory on Linux. macOS reports higher numbers for the same code, up to twice as high in our runs.

## What this code does not do

It stops at a COG on local disk. A real ingest still has to:

- upload the COG and its statistics to S3
- delete a half-written COG when a file fails
- record which files failed
