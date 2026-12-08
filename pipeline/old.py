"""The old method, kept only so the two can be compared.

Same steps, in the same order, as the per-file body of transform_cog() in
veda-data-airflow's automate-cog-transformation DAG plus the ODIAC plugin.
Peaks at about five copies of the raster. See docs/old-pipeline.md.
"""
import numpy as np
import rasterio
import rioxarray  # noqa: F401
import xarray as xr

NODATA = -9999


def convert(src_path, out_cog_path):
    with open(src_path, "rb") as file_obj:
        # Transform: opened without chunks, so `where` loads the raster twice.
        da = xr.open_dataarray(file_obj, engine="rasterio")
        da = da.where(da != 0, NODATA)
        da.rio.set_spatial_dims("x", "y", inplace=True)
        da.rio.write_nodata(NODATA, inplace=True)
        da.rio.write_crs("epsg:4326", inplace=True)

        # Statistics on the array.
        da.min().item(), da.max().item(), da.std().item(), da.mean().item()

        # COG write: rasterio builds the whole file in memory first.
        da.rio.to_raster(out_cog_path, driver="COG", compress="DEFLATE")

        # Statistics again: the whole COG is read back.
        raster = rasterio.open(out_cog_path).read()
        raster[raster == NODATA] = np.nan
        return {
            "min": float(np.nanmin(raster)), "max": float(np.nanmax(raster)),
            "mean": float(np.nanmean(raster)), "std": float(np.nanstd(raster)),
        }
