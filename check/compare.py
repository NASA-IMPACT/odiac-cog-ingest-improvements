"""Compare two COGs: header fields, the full-resolution band, and every overview.

usage: compare.py A.tif B.tif        exits 1 if anything differs
"""
import sys

import numpy as np
import rasterio


def header(path):
    with rasterio.open(path) as d:
        return {
            "width": d.width, "height": d.height, "dtype": d.dtypes[0], "crs": str(d.crs),
            "transform": tuple(d.transform)[:6], "nodata": d.nodata,
            "compression": d.compression.value if d.compression else None,
            "block": d.block_shapes[0], "overviews": d.overviews(1),
            "band description": d.descriptions, "structure": d.tags(ns="IMAGE_STRUCTURE"),
        }


def levels(path):
    with rasterio.open(path) as d:
        yield "full resolution", d.read(1)
        for factor in d.overviews(1):
            yield f"overview 1/{factor}", d.read(1, out_shape=(d.height // factor, d.width // factor))


a, b = sys.argv[1], sys.argv[2]
same = True
ha, hb = header(a), header(b)
for key in ha:
    ok = ha[key] == hb[key]
    same &= ok
    print(f"{'SAME' if ok else 'DIFF':5s} {key}: {ha[key]}" + ("" if ok else f"  vs  {hb[key]}"))
for (label, x), (_, y) in zip(levels(a), levels(b)):
    ok = np.array_equal(x, y)
    same &= ok
    print(f"{'SAME' if ok else 'DIFF':5s} {label}" + ("" if ok else f": {int(np.sum(x != y))} pixels differ"))
print("IDENTICAL" if same else "DIFFERENT")
sys.exit(0 if same else 1)
