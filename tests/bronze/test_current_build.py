from types import SimpleNamespace

import pyarrow.parquet as pq

from src.bronze.build import build_bronze


def test_bronze_preserves_values_and_accepts_source_digest_case(tmp_path):
    source=tmp_path/'source.csv'
    source.write_bytes(b'id,value\r\n1,  A  \r\n2,\r\n')
    target=tmp_path/'bronze.parquet'
    build_bronze(SimpleNamespace(path=source,format='csv'),target,'2026-11-23T00:29:09Z',2,'id')
    rows=pq.read_table(target).to_pylist()
    assert [r['value'] for r in rows]==['  A  ','']
    assert [r['source_row_num'] for r in rows]==[1,2]
