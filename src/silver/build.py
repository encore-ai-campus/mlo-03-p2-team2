"""Dictionary-driven shared Silver and row-aligned quality flags."""

from datetime import date
from importlib import import_module
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .shared_dictionary import load_shared_columns, verify_schema
from .quality import normalize_values, report


ROOT=Path(__file__).resolve().parents[2]


def transform_table(raw, specs, dataset):
    normal=import_module('src.domains.04_license.normalization')
    columns,flags={},{}
    for spec in specs:
        target,mode=spec['target_column'],spec['transform']
        values=raw[spec['source_column']]
        if dataset=='food_inspections':
            # Existing inspection conversion retains its established parse flags.
            continue
        if mode=='area_integer':
            result=pc.cast(values,pa.int64())
        elif mode=='preserve':
            result=values
        elif mode=='trim_whitespace':
            result=pc.utf8_trim_whitespace(values)
        else:
            result=normal.transform(values,mode)
        result,issues=normalize_values(dataset,target,result)
        columns[target]=result
        flags.update({f'{target}__{name}':value for name,value in issues.items()})
    columns['source_row_num']=raw['source_row_num']
    flags['source_row_num']=raw['source_row_num']
    return pa.table(columns),pa.table(flags)


def build(root):
    fields=load_shared_columns(ROOT)
    folder=root/'data/02_silver'
    folder.mkdir(parents=True,exist_ok=True)
    for dataset,specs in fields.items():
        raw=pq.read_table(root/'data/01_bronze'/f'{dataset}.parquet')
        if dataset=='food_inspections':
            inspection=import_module('src.domains.01_inspection.silver')
            clean,issues=inspection.standardize(raw.to_pandas())
            clean=pa.Table.from_pandas(clean.drop(columns=['_SRC_FILE','_LOAD_DTM']),preserve_index=False)
            normal_flags={}
            for spec in specs:
                name=spec['target_column']
                values,extra=normalize_values(dataset,name,clean[name])
                clean=clean.set_column(clean.schema.get_field_index(name),name,values)
                normal_flags.update({f'{name}__{rule}':v for rule,v in extra.items()})
            flags=pa.table({**normal_flags,'source_row_num':raw['source_row_num']})
            issue_table=pa.Table.from_pandas(__import__('pandas').DataFrame(issues).assign(source_row_num=raw['source_row_num'].to_pylist()),preserve_index=False)
            pq.write_table(issue_table,folder/'inspection_rule_flags.parquet',compression='zstd')
        else:
            clean,flags=transform_table(raw,specs,dataset)
            if dataset=='business_licenses':
                flags=flags.append_column('period_inversion',pc.fill_null(pc.less(clean['term_end_dtm'],clean['term_start_dtm']),False))
        if len(raw)!=len(clean) or not raw['source_row_num'].equals(clean['source_row_num']):
            raise ValueError(f'{dataset}: Silver lost source rows')
        key={'food_inspections':'inspection_key','business_licenses':'license_event_key','community_areas':'community_area_num'}[dataset]
        if clean[key].null_count or pc.count_distinct(clean[key]).as_py()!=len(clean):
            raise ValueError(f'{dataset}: missing or duplicate primary key')
        pq.write_table(clean,folder/f'{dataset}.parquet',compression='zstd')
        verify_schema(folder/f'{dataset}.parquet',specs)
        pq.write_table(flags,folder/f'{dataset}_quality_flags.parquet',compression='zstd')
        print(f'Silver {dataset}: {len(clean):,} rows and row-level quality flags',flush=True)
    return report(root,fields)
