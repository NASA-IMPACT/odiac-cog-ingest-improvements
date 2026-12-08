#!/bin/bash
# Build a test raster, convert it both ways under a 6 GB limit, and compare the outputs.
# Takes about a minute after the image is built. Needs Docker.
set -euo pipefail
cd "$(dirname "$0")/.."

docker build --quiet --platform linux/amd64 -t cog-check check/ >/dev/null
run() {
  docker run --rm --platform linux/amd64 --memory 6g \
    -e MALLOC_TRIM_THRESHOLD_=65536 -e MALLOC_MMAP_THRESHOLD_=131072 \
    -v "$PWD":/repo -w /repo cog-check python "$@"
}

mkdir -p check/out
run check/make_synthetic.py check/out/synthetic.tif
run check/measure_memory.py old       check/out/synthetic.tif check/out/old.tif
# The test raster is 1/16 of ODIAC, so the cache and chunk rows are scaled to 1/16 too (32 MB, 128 rows).
run check/measure_memory.py streaming check/out/synthetic.tif check/out/streaming.tif 32 128
run check/compare.py check/out/old.tif check/out/streaming.tif
