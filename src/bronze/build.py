"""Read the immutable Origin snapshot and preserve every source value."""

from contextlib import contextmanager
from itertools import batched, zip_longest
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pyarrow as pa
import pyarrow.parquet as pq

from src.bronze.load_bronze import BATCH_SIZE, sha256, source_rows
from src.ingestion import restore_origin


ROOT = Path(__file__).resolve().parents[2]
BRONZE, SILVER = Path('data/01_bronze'), Path('data/02_silver')
SOURCES = {'food_inspections':('csv',318627,'Inspection ID'),
           'business_licenses':('csv',1212132,'LICENSE ID'),
           'community_areas':('geojson',77,'area_numbe')}
CATALOG = ROOT/'metadata/source_catalog/verification/download_manifest.csv'


def build_bronze(source, output, load_time, expected_rows, key):
    digest = sha256(source.path)
    columns,_ = next(source_rows(source))
    schema = pa.schema([(name,pa.string()) for name in [*columns,'_SRC_FILE','_LOAD_DTM']]
                       + [('source_row_num',pa.int64())], metadata={b'source_sha256':digest.encode('ascii')})
    output.parent.mkdir(parents=True,exist_ok=True)
    with pq.ParquetWriter(output,schema,compression='zstd') as writer:
        for start,items in enumerate(batched(source_rows(source), BATCH_SIZE)):
            # The first stream item declares headers rather than a data record.
            rows=[row for _,row in items if row is not None]
            offset=start*BATCH_SIZE - (1 if start else 0)
            records=[dict(row,_SRC_FILE=source.path.name,_LOAD_DTM=load_time,source_row_num=offset+i)
                     for i,row in enumerate(rows,1)]
            writer.write_table(pa.Table.from_pylist(records,schema=schema))
    verify_bronze(source,output,load_time,expected_rows,key,digest)
    return digest


def verify_bronze(source, output, load_time, expected_rows, key, source_hash):
    columns,_ = next(source_rows(source))
    expected_schema=pa.schema([(name,pa.string()) for name in [*columns,'_SRC_FILE','_LOAD_DTM']]+[('source_row_num',pa.int64())])
    with pq.ParquetFile(output) as parquet:
        if not parquet.schema_arrow.equals(expected_schema) or parquet.metadata.num_rows != expected_rows:
            raise ValueError(f'{source.path.name}: Bronze schema or row count differs')
        stored=(row for batch in parquet.iter_batches() for row in batch.to_pylist())
        original=(row for _,row in source_rows(source) if row is not None)
        keys=set()
        for i,(raw,row) in enumerate(zip_longest(original,stored),1):
            expected=dict(raw or {},_SRC_FILE=source.path.name,_LOAD_DTM=load_time,source_row_num=i)
            if not raw or row!=expected or not row[key] or row[key] in keys:
                raise ValueError(f'{source.path.name}: Bronze source/lineage mismatch at row {i}')
            keys.add(row[key])
    if sha256(source.path).lower()!=source_hash.lower() or len(keys)!=expected_rows:
        raise ValueError(f'{source.path.name}: source changed or key/row count differs')


@contextmanager
def verified_origin(origin,parent):
    with TemporaryDirectory(dir=parent) as directory:
        verified=Path(directory)
        for name in [*restore_origin.SMALL_FILES,'SHA256SUMS',*(part for name in restore_origin.LARGE_FILES for part in restore_origin.parts(name))]:
            shutil.copyfile(origin/name,verified/name)
        restore_origin.run(verified,CATALOG,True)
        yield verified


def build(origin,root,snapshot):
    parent=root/'reports/runs'
    parent.mkdir(parents=True,exist_ok=True)
    with verified_origin(origin,parent) as verified:
        for name,(extension,_,key) in SOURCES.items():
            source=SimpleNamespace(path=verified/f'{name}.{extension}',format=extension)
            spec=snapshot['origin'][name]
            if sha256(source.path).lower()!=spec['sha256'].lower():
                raise ValueError(f'{name}: source is not the requested snapshot')
            build_bronze(source,root/BRONZE/f'{name}.parquet',snapshot['loaded_at'],spec['rows'],key)
            print(f'Bronze {name}: {spec["rows"]:,} source rows preserved',flush=True)
