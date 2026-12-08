"""Convert one raster to a COG without ever holding the whole raster in memory.

Read, transform and write happen one band of rows at a time.
See docs/implementation.md for the reason behind each setting.
"""
import os
import tempfile
import threading

import dask
import numpy as np
import rasterio
import rasterio.shutil
import rioxarray  # noqa: F401  (adds .rio to xarray objects)

NODATA = -9999


class RunningStats:
    """Count, min, max, mean and std, updated one batch of values at a time."""

    def __init__(self):
        self.n, self.mean, self.m2 = 0, 0.0, 0.0
        self.min, self.max = np.inf, -np.inf

    def add(self, values):
        if values.size == 0:
            return
        values = values.astype(np.float64)
        n_b, mean_b = values.size, values.mean()
        m2_b = ((values - mean_b) ** 2).sum()
        delta = mean_b - self.mean
        n = self.n + n_b
        self.mean += delta * n_b / n
        self.m2 += m2_b + delta * delta * self.n * n_b / n
        self.n = n
        self.min = min(self.min, float(values.min()))
        self.max = max(self.max, float(values.max()))

    @property
    def std(self):
        return float(np.sqrt(self.m2 / self.n)) if self.n else float("nan")


def odiac_transform(da):
    """The dataset-specific step. Receives a chunked array, returns a chunked array."""
    da = da.where(da != 0, NODATA)
    da.rio.write_nodata(NODATA, inplace=True)
    da.rio.write_crs("epsg:4326", inplace=True)
    return da


def convert(src, out_cog_path, transform=odiac_transform,
            chunk_rows=512, threads=4, cache_mb=256):
    """src is a local path or an s3:// URL. Returns RunningStats over the valid pixels."""
    gdal_settings = rasterio.Env(
        GDAL_CACHEMAX=cache_mb * 1024 * 1024,  # a plain integer is read as bytes
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        GDAL_HTTP_MAX_RETRY=5,
        GDAL_HTTP_RETRY_DELAY=2,
    )
    with gdal_settings, dask.config.set(scheduler="threads", num_workers=threads):
        # 1. Open lazily. Nothing is read until a chunk is needed.
        da = rioxarray.open_rasterio(
            src, chunks={"band": 1, "x": -1, "y": chunk_rows}, lock=False
        )
        da.name = "band_data"  # same band description the old pipeline wrote
        try:
            # 2. Transform lazily. Runs per chunk during the write below.
            out = transform(da)

            with tempfile.TemporaryDirectory() as tmp:
                # 3. Write a tiled GeoTIFF chunk by chunk. lock= is what makes
                #    rioxarray stream; without it the whole array is loaded.
                tiled = os.path.join(tmp, "intermediate.tif")
                out.rio.to_raster(
                    tiled, driver="GTiff", tiled=True, blockxsize=512, blockysize=512,
                    compress="DEFLATE", BIGTIFF="IF_SAFER", num_threads="ALL_CPUS",
                    lock=threading.Lock(),
                )
                # 4. Copy to a COG. GDAL reads the tiled file from disk and adds overviews.
                rasterio.shutil.copy(
                    tiled, out_cog_path, driver="COG", compress="DEFLATE",
                    num_threads="ALL_CPUS",
                )
        finally:
            da.close()

        # 5. Statistics from the finished COG, one 512x512 tile at a time.
        stats = RunningStats()
        with rasterio.open(out_cog_path) as cog:
            for _, window in cog.block_windows(1):
                tile = cog.read(1, window=window).ravel()
                stats.add(tile[(tile != NODATA) & ~np.isnan(tile)])
    return stats
