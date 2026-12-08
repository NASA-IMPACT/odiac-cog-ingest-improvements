# ODIAC COG ingest improvements

The `automate-cog-transformation` Airflow DAG in [veda-data-airflow](https://github.com/NASA-IMPACT/veda-data-airflow) converted global ODIAC GeoTIFFs to COGs.

Although an ODIAC month is only 3.7 GB, the ingest process needed 19 GB of memory, forcing us to use expensive containers and breaking the original parallelization.

This repo holds a rewrite that streams each file from S3 in pieces and optimizes the ingest code. It now needs only 1.3 GB instead of 19, allowing us to run 10 in parallel, for a potential huge time savings.

The rewrite was never deployed. The DAG was removed from veda-data-airflow in October 2026, before the change went in. However, these techniques may be useful for future raster conversions.

## Why it needed 19 GB

The old code loaded the whole 3.7 GB file, and three steps each made copies of it:

- **Transform:** loaded the file twice, then built a third array for the result.
- **COG write:** built the whole output in memory before writing it.
- **Statistics:** read the finished COG back in whole.

At the peak, five copies were in memory at once.

## The fix

Read 512 rows from S3, transform them, write them, and move on. The whole file is never in memory.

| | Old | Streaming |
|---|---|---|
| Memory per file | 19 GB | 1.3 GB |
| Files at once in 32 GB | 1 | 10 |
| Output | | identical |

One file converts no faster than before. The time savings come from running ten at once instead of one.

Never tested: ten full-size files at once, or anything on Fargate.

## How to do it in a new ingest

1. **[Open the file with chunks](docs/implementation.md#read).** Without them, the first operation loads the whole file.
2. **[Keep the transform lazy](docs/implementation.md#transform).** One `.values` call loads the whole file.
3. **[Write a tiled GeoTIFF, then copy it to a COG](docs/implementation.md#write).** A COG cannot be written in pieces.
4. **[Compute statistics one tile at a time](docs/implementation.md#statistics).** Reading the output back whole costs another copy.
5. **[Set the GDAL cache size](docs/implementation.md#settings).** The default is 1.6 GB per process on a 32 GB container.

The code for all five is [`pipeline/streaming.py`](pipeline/streaming.py), about 90 lines.

## Try it

```bash
./check/run.sh
```

Converts a test raster with the old code and the new code, prints the peak memory of each, and checks that the two outputs match. Needs Docker.

## More detail

| File | What is in it |
|---|---|
| [docs/old-pipeline.md](docs/old-pipeline.md) | The old code, step by step, and the run where it failed |
| [docs/implementation.md](docs/implementation.md) | The five steps, with code and the mistakes that are easy to make |
| [docs/running-many-files.md](docs/running-many-files.md) | How many files to run at once |
| [docs/measurements.md](docs/measurements.md) | Every number here, and how it was measured |
| [pipeline/](pipeline/) | The new code, and the old code for comparison |
| [check/](check/) | Scripts to measure memory and compare outputs |
