"""Batch Parquet IO for the current license model."""

import pyarrow.parquet as pq

ROW="source_row_num"
BATCH_SIZE=65_536

def parquet_batches(path, columns=None):
    with pq.ParquetFile(path) as file:
        yield from file.iter_batches(batch_size=BATCH_SIZE, columns=columns)


def write_parquet(path, schema, batches):
    path.parent.mkdir(parents=True, exist_ok=True)
    with pq.ParquetWriter(path, schema, compression="zstd", version="2.6") as writer:
        for batch in batches:
            writer.write_batch(batch, row_group_size=BATCH_SIZE)

