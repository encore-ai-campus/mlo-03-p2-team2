"""Publish one Gold contract from the domain computations.

Detailed facts use canonical keys. Regional month/year totals are marts,
never mixed with the inspection-level regional fact.
"""

from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq


UNKNOWN = '__unknown__'
CHANGE = date(2018, 7, 1)
ERA_ALIASES = {'pre_2018_07_01':'pre_2018-07-01', 'pre_2018-07-01':'pre_2018-07-01',
               'from_2018_07_01':'2018-07-01', '2018-07-01':'2018-07-01'}
RENAMES = {'inspection_id':'inspection_key', 'matched_license_event_id':'matched_license_event_key',
           'same_day_inspection_count':'same_day_inspection_count_num',
           'inspection_year_num':'year_num','inspection_month_num':'month_num',
           'source_license_number':'source_license_number_text', 'violation_code':'violation_cd',
           'violation_description':'violation_description_text', 'violation_comments':'violation_comments_text',
           'source_violations_fragment':'source_violations_fragment_text',
           'community_area_match_status':'community_area_match_status_cd',
           'failed_count':'fail_count_num', 'failure_rate':'fail_rate'}


def rename(table, mapping):
    names = [mapping.get(name, name) for name in table.column_names]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate canonical Gold column')
    return table.rename_columns(names)


def set_column(table, name, values):
    if name in table.column_names:
        return table.set_column(table.schema.get_field_index(name), name, values)
    return table.append_column(name, values)


def inspection_license_keys(table, keys):
    raw = table['license_number_key']
    table = set_column(table, 'source_license_number_text', raw)
    return set_column(table, 'license_number_key', pc.if_else(pc.is_in(raw, value_set=pa.array(sorted(keys))), raw, UNKNOWN))


def violation_identity(version, code):
    if version not in ERA_ALIASES or not code:
        raise ValueError(f'Unknown code system or violation: {version!r}, {code!r}')
    return ERA_ALIASES[version], code


def era_array(values):
    encoded = pc.dictionary_encode(values).combine_chunks()
    mapped = pa.array([violation_identity(value, '1')[0] for value in encoded.dictionary.to_pylist()])
    return pc.take(mapped, encoded.indices)


def violation_keys(versions, codes):
    return pc.binary_join_element_wise(versions, codes, ':')


def regional_periods(table):
    mapping = dict(RENAMES)
    for name in table.column_names:
        if name.endswith('_count'):
            mapping.setdefault(name, name + '_num')
    table = rename(table, mapping)
    grains = pc.utf8_lower(table['period_grain_cd'])
    observed = set(grains.to_pylist())
    if observed - {'month', 'year'}:
        raise ValueError(f'Unexpected regional grain: {observed}')
    table = set_column(table, 'period_grain_cd', pc.utf8_upper(table['period_grain_cd']))
    return {grain:table.filter(pc.equal(grains, grain)) for grain in sorted(observed)}


def write(table, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path, compression='zstd', compression_level=9)


def date_keys(values):
    return pa.array([day.isoformat() if day is not None else UNKNOWN for day in values.to_pylist()], pa.string())


def build(work, root, regional_silver):
    source = work / 'data/03_gold'
    output = root / 'data/03_gold'
    facts, dims, marts = output/'facts', output/'dimensions', output/'marts'
    inspections = pq.read_table(root / 'data/02_silver/food_inspections.parquet')
    inspection_keys = inspections['inspection_key']
    license_keys = set(pq.read_table(source/'dimensions/dim_license.parquet')['license_number_key'].to_pylist())
    for path in sorted((source/'dimensions').glob('*.parquet')):
        if path.stem in ('dim_violation','dim_community_area'):
            continue
        table = pq.read_table(path)
        if path.stem == 'dim_date':
            table = rename(table, {'inspection_year_num':'year_num','inspection_month_num':'month_num'})
        write(table, dims/path.name)

    table = pq.read_table(source/'facts/01_fact_inspection.parquet')
    missing_license = sum(v is not None and v not in license_keys for v in table['license_number_key'].to_pylist())
    table = inspection_license_keys(table, license_keys)
    table = table.append_column('inspection_date_key', date_keys(table['inspection_dtm']))
    write(table, facts/'01_fact_inspection.parquet')

    old_dim = pq.read_table(source/'dimensions/dim_violation.parquet')
    table = pq.read_table(source/'facts/02_fact_inspection_violation.parquet')
    indices = pc.index_in(table['violation_key'], value_set=old_dim['violation_key'])
    row_indices = pc.index_in(table['inspection_id'], value_set=inspection_keys)
    if indices.null_count or row_indices.null_count:
        raise ValueError('Violation fact references missing inspection or description')
    codes = pc.take(old_dim['violation_code'], indices)
    descriptions = pc.take(old_dim['violation_description'], indices)
    days = pc.take(inspections['inspection_dtm'], row_indices)
    versions = pc.if_else(pc.less(days, pa.scalar(CHANGE)), 'pre_2018-07-01', '2018-07-01')
    table = rename(table, RENAMES)
    table = set_column(table, 'violation_key', violation_keys(versions,codes))
    for name, values in [('code_system_version',versions),('violation_cd',codes),('violation_description_text',descriptions),
                         ('violation_count_num',pa.repeat(1,len(table)))]:
        table = set_column(table,name,values)
    variants = table.select(['code_system_version','violation_cd','violation_description_text']).group_by(
        ['code_system_version','violation_cd','violation_description_text']).aggregate([('violation_cd','count')]).to_pylist()
    by_identity = defaultdict(list)
    for row in variants:
        by_identity[(row['code_system_version'],row['violation_cd'])].append(row)
    rows = []
    for (version,code), labels in sorted(by_identity.items()):
        preferred = sorted(labels,key=lambda r:(-r['violation_cd_count'],r['violation_description_text']))[0]
        rows.append({'violation_key':f'{version}:{code}', 'code_system_version':version,'violation_cd':code,
                     'violation_description_text':preferred['violation_description_text'],
                     'description_variant_count_num':len(labels)})
    write(pa.Table.from_pylist(rows), dims/'dim_violation.parquet')
    write(table, facts/'02_fact_inspection_violation.parquet')

    for name in ('03_fact_reinspection','03_fact_repeat_violation'):
        table = inspection_license_keys(pq.read_table(source/'facts'/f'{name}.parquet'),license_keys)
        for role in ('base','followup'):
            table = set_column(table, f'{role}_date_key', date_keys(table[f'{role}_inspection_dtm']))
        if name.endswith('repeat_violation'):
            versions = era_array(table['code_system_version'])
            table = set_column(table,'code_system_version',versions)
            table = set_column(table,'violation_key',violation_keys(versions,table['violation_cd']))
            comparable = pc.equal(table['comparison_status_cd'],'comparable')
            table = set_column(table,'comparison_count_num',pc.cast(comparable,pa.int64()))
            table = set_column(table,'repeat_count_num',pc.cast(pc.fill_null(table['repeat_flag'],False),pa.int64()))
        else:
            table = set_column(table,'base_fail_count_num',pa.repeat(1,len(table)))
            table = set_column(table,'reinspection_count_num',pc.cast(pc.is_valid(table['followup_inspection_key']),pa.int64()))
        write(table,facts/f'{name}.parquet')
    for name, role in [('04_fact_license_event','issued'),('04_fact_inspection_license_match','inspection')]:
        table = rename(pq.read_table(source/'facts'/f'{name}.parquet'), {**RENAMES,'date_key':f'{role}_date_key'})
        table = set_column(table, 'license_event_count_num' if role=='issued' else 'inspection_count_num',pa.repeat(1,len(table)))
        write(table,facts/f'{name}.parquet')

    areas = pq.read_table(source/'dimensions/dim_community_area.parquet')
    area_keys = pc.binary_join_element_wise(areas['boundary_version'],pc.cast(areas['community_area_num'],pa.string()),':')
    areas = areas.append_column('community_area_key',area_keys)
    unknown = pa.Table.from_pylist([{'boundary_version':None,'community_area_num':None,'community_area_name':None,
                                   'community_area_key':UNKNOWN}],schema=areas.schema)
    write(pa.concat_tables([areas,unknown]), dims/'dim_community_area.parquet')
    geography = pq.read_table(regional_silver/'inspection_geography.parquet')
    spatial = geography.select(['inspection_key','community_area_num','community_area_match_status','boundary_version'])
    key_values = pc.binary_join_element_wise(spatial['boundary_version'],pc.cast(spatial['community_area_num'],pa.string()),':')
    spatial = spatial.append_column('community_area_key',pc.fill_null(key_values,UNKNOWN))
    spatial = rename(spatial,RENAMES).append_column('inspection_count_num',pa.repeat(1,len(spatial)))
    spatial = set_column(spatial,'community_area_match_status_cd',pc.utf8_upper(spatial['community_area_match_status_cd']))
    write(spatial, facts/'05_fact_inspection_area.parquet')

    for path in sorted((source/'facts').glob('05_*.parquet')):
        table = pq.read_table(path)
        if 'code_system_version' in table.column_names:
            table=set_column(table,'code_system_version',era_array(table['code_system_version']))
        if 'violation_cd' in table.column_names:
            table=set_column(table,'violation_key',violation_keys(table['code_system_version'],table['violation_cd']))
        keys=pc.binary_join_element_wise(table['boundary_version'],pc.cast(table['community_area_num'],pa.string()),':')
        table=set_column(table,'community_area_key',pc.fill_null(keys,UNKNOWN))
        for grain, subset in regional_periods(table).items():
            subset=set_column(subset,'community_area_match_status_cd',pc.utf8_upper(subset['community_area_match_status_cd']))
            write(subset,marts/'05_geospatial'/f'{path.stem}_{grain}.parquet')
    report={'status':'PASS','source_inspection_license_without_dimension_rows':missing_license,
            'foreign_key_policy':'source_license_number_text retains the source; unknown is used only for a missing FK',
            'gold_facts':len(list(facts.glob('*.parquet'))),'gold_dimensions':len(list(dims.glob('*.parquet'))),
            'regional_month_year_marts':6}
    folder=root/'reports/quality'
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'gold_changes.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report
