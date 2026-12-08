# How many files to run at once

Budget 2 GB per task. A 32 GB container fits ten with room to spare.

## Where 2 GB comes from

One file needs about 1.1 GB:

```
GDAL cache  +  threads x 2.5 x chunk size
256 MB      +  4       x 2.5 x 88 MB        =  1.1 GB
```

Each thread holds about 2.5 chunks: the chunk as read, the `!= 0` comparison, and the result.

Measured on a full-size file, reading from local disk:

| Threads | Peak memory | Time for one file |
|---|---|---|
| 1 | 0.50 GB | 35.5 s |
| 2 | 0.68 GB | 34.6 s |
| 4 (default) | 1.03 GB | 33.7 s |
| 8 | 1.74 GB | 34.8 s |

From local disk, more threads cost memory and saved no time. Reading from S3 may be different: that was not measured. If memory is tight, try `threads=2` first.

A task that converts several files in a row peaks about 40% higher than a task that converts one. So 1.1 GB becomes about 1.5 GB, and 2 GB leaves a margin.

Memory adds up directly: four tasks at once used four times as much as one.

## Set the limit on the container, not the DAG

Airflow's `max_active_tis_per_dag` counts tasks across every worker container. It was set to 10 on the old DAG, and all 10 landed in one container.

The setting that limits one container is `AIRFLOW__CELERY__WORKER_CONCURRENCY`. It was never set and defaulted to 16.

We did not confirm on the deployed worker that this variable takes effect.

## CPU runs out before memory does

Four tasks on four CPUs each took almost twice as long as one task alone. The four still finished in under half the time of running them in a row.

Running more tasks than there are CPUs does not finish the batch sooner.

## Disk

Each running task holds one intermediate file and one COG on local disk. For ODIAC that is about 130 MB each. Data that compresses less well needs more.

## The memory graph will look too high

Linux counts recently written file contents as part of the container's memory. In the four-at-once test that was a third of the total.

Linux gives that memory back when a process needs it. It is not a leak.
