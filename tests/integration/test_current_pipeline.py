from importlib import import_module
import json
import hashlib
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest


def test_verifier_rejects_source_or_output_change_and_escapes(tmp_path):
    snapshot=import_module('src.ingestion.snapshot')
    p=tmp_path/'data/02_silver/example.parquet'
    p.parent.mkdir(parents=True)
    pq.write_table(pa.table({'key':['a']}),p)
    snapshot.record(tmp_path, {'loaded_at':'2026-11-23T00:29:09Z','origin':{}}, paths=[p])
    snapshot.verify(tmp_path)
    p.write_bytes(p.read_bytes()+b'changed')
    with pytest.raises(ValueError,match='changed'):
        snapshot.verify(tmp_path)
    receipt=json.loads((tmp_path/snapshot.MANIFEST).read_text(encoding='utf-8'))
    receipt['artifacts']={'../escape':{'sha256':'a'*64,'bytes':1}}
    (tmp_path/snapshot.MANIFEST).write_text(json.dumps(receipt),encoding='utf-8')
    with pytest.raises(ValueError,match='path'):
        snapshot.verify(tmp_path)


def test_text_artifacts_are_canonical_before_snapshot_and_training_hashes(tmp_path):
    snapshot=import_module('src.ingestion.snapshot')
    path=tmp_path/'reports/quality/example.json'
    path.parent.mkdir(parents=True)
    path.write_bytes(b'{\r\n  "a": 1\r\n}\r\n')
    snapshot.canonicalize_text(tmp_path)
    receipt=snapshot.record(tmp_path,{'loaded_at':'2026-11-23T00:29:09Z','origin':{}},paths=[path])
    assert path.read_bytes()==b'{\n  "a": 1\n}\n'
    assert receipt['artifacts']['reports/quality/example.json']['sha256']==snapshot.sha256(path)


def test_ordered_value_digest_is_independent_of_parquet_storage(tmp_path):
    snapshot=import_module('src.ingestion.snapshot')
    p=tmp_path/'values.parquet'
    pq.write_table(pa.table({'key':['a','b'],'label':[True,False],'extra':[9,8]}),p,row_group_size=1)
    expected=hashlib.sha256(b'["a",true]\n["b",false]\n').hexdigest()
    assert snapshot.ordered_values_sha256(p,['key','label'])==expected


def test_baseline_comparison_uses_portable_receipt_without_local_old_run(tmp_path):
    pipeline=import_module('src.pipeline')
    release=tmp_path/'release';release.mkdir()
    pq.write_table(pa.table({'key':['a','b'],'label':[True,False],'extra':[9,8]}),release/'task.parquet')
    spec=tmp_path/pipeline.training.CONTRACT;spec.parent.mkdir(parents=True)
    spec.write_text(json.dumps({'datasets':{'task':{'file':'task.parquet'}}}),encoding='utf-8')
    reference=tmp_path/'metadata/lineage/baseline_3dda023.json';reference.parent.mkdir(parents=True)
    reference.write_text(json.dumps({'baseline_commit':'3dda023','training':{'task.parquet':{
        'columns':['key','label'],'types':['string','bool'],'rows':2,
        'ordered_values_sha256':hashlib.sha256(b'["a",true]\n["b",false]\n').hexdigest()}}}),encoding='utf-8')
    result=pipeline.baseline_comparison(tmp_path,tmp_path,release)
    assert result['status']=='PASS'
    assert result['training']['task.parquet']['existing_columns_values_equal'] is True
