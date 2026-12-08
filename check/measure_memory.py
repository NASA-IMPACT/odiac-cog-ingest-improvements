"""Run one conversion and report its peak memory.

usage: measure_memory.py {old|streaming} SRC.tif OUT.tif [CACHE_MB CHUNK_ROWS]

Peak is the process's resident memory above its starting point, sampled every 5 ms.
Run it on Linux. macOS reports about twice the Linux figure for the same code.
"""
import os
import sys
import threading
import time

import psutil
import rasterio

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pipeline import old, streaming  # noqa: E402

method, src, out = sys.argv[1], sys.argv[2], sys.argv[3]
cache_mb = int(sys.argv[4]) if len(sys.argv) > 4 else 256
chunk_rows = int(sys.argv[5]) if len(sys.argv) > 5 else 512

with rasterio.open(src) as s:
    one_copy = s.width * s.height * 4  # bytes of one float32 copy of the raster

proc = psutil.Process()
peak = [0]
done = [False]


def sampler():
    while not done[0]:
        peak[0] = max(peak[0], proc.memory_info().rss)
        time.sleep(0.005)


baseline = proc.memory_info().rss
threading.Thread(target=sampler, daemon=True).start()
start = time.time()
if method == "old":
    old.convert(src, out)
else:
    streaming.convert(src, out, cache_mb=cache_mb, chunk_rows=chunk_rows)
seconds = time.time() - start
done[0] = True
time.sleep(0.05)

above = peak[0] - baseline
print(f"{method}: peak {above / 1e6:.0f} MB above baseline "
      f"= {above / one_copy:.2f} copies of the raster ({one_copy / 1e6:.0f} MB each), {seconds:.1f} s")
