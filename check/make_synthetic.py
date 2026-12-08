"""Write a test raster laid out like an ODIAC month: float32, uncompressed, one row per strip.

usage: make_synthetic.py OUT.tif [WIDTH HEIGHT]
Default 10800 x 5400 is 1/16 of ODIAC's pixel count (233 MB in memory). 3% of pixels are nonzero.
"""
import sys

import numpy as np
import rasterio
from rasterio.transform import from_origin

out = sys.argv[1]
width = int(sys.argv[2]) if len(sys.argv) > 2 else 10800
height = int(sys.argv[3]) if len(sys.argv) > 3 else 5400

rng = np.random.default_rng(0)
data = np.zeros((height, width), np.float32)
nonzero = rng.random((height, width)) < 0.03
data[nonzero] = rng.random(nonzero.sum()).astype(np.float32) * 1000

with rasterio.open(
    out, "w", driver="GTiff", width=width, height=height, count=1, dtype="float32",
    crs="EPSG:4326", transform=from_origin(-180, 90, 360 / width, 180 / height),
    blockysize=1,
) as dst:
    dst.write(data, 1)
print(f"wrote {out}: {width} x {height}, {width * height * 4 / 1e6:.0f} MB in memory")
