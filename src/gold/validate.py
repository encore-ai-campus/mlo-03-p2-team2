"""Validate declared grains, true foreign keys and additive measures."""

import json
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .build_dimensions import verify_grain,verify_references


GRAINS={
 '01_fact_inspection':['inspection_key'],
 '02_fact_inspection_violation':['source_row_num','item_sequence_num'],
 '03_fact_reinspection':['base_inspection_key'],
 '03_fact_repeat_violation':['base_inspection_key','code_system_version','violation_cd'],
 '04_fact_license_event':['license_event_key'],
 '04_fact_inspection_license_match':['inspection_key'],
 '05_fact_inspection_area':['inspection_key'],
}
DIM_KEYS={'date':'date_key','license':'license_number_key','establishment':'establishment_key',
          'facility_type':'facility_type_key','inspection_type':'inspection_type_key',
          'risk_level':'risk_level_cd_key','result':'result_cd_key','violation':'violation_key',
          'community_area':'community_area_key'}


def additive_measure(table,column):
    if column.startswith('description_variant') or not column.endswith('_count_num'):
        return False
    if 'violation_area_period' in table and column in ('evaluated_count_num','violation_code_ready_count_num'):
        return False
    return True


def validate(root):
    folder=root/'data/03_gold'
    dimensions={name:pq.read_table(folder/'dimensions'/f'dim_{name}.parquet') for name in DIM_KEYS}
    for name,table in dimensions.items(): verify_grain(table,[DIM_KEYS[name]],name)
    tables={name:pq.read_table(folder/'facts'/f'{name}.parquet') for name in GRAINS}
    observations=tables['01_fact_inspection']['inspection_key']
    events=tables['04_fact_license_event']['license_event_key']
    for name,table in tables.items():
        verify_grain(table,GRAINS[name],name)
        refs={}
        for dimension,key in DIM_KEYS.items():
            if key in table.column_names:
                refs[key]=dimensions[dimension][key]
        for column in table.column_names:
            if column.endswith('_date_key'):
                refs[column]=dimensions['date']['date_key']
        for column in ('inspection_key','base_inspection_key','followup_inspection_key'):
            if column in table.column_names: refs[column]=observations
        if 'matched_license_event_key' in table.column_names: refs['matched_license_event_key']=events
        verify_references(table,refs,name,nullable=('followup_inspection_key','matched_license_event_key'))
    inspections=len(tables['01_fact_inspection'])
    if len(tables['05_fact_inspection_area'])!=inspections or len(tables['04_fact_inspection_license_match'])!=inspections:
        raise ValueError('Inspection-level facts change the inspection population')
    facts=tables['01_fact_inspection']
    silver=pq.read_table(root/'data/02_silver/food_inspections.parquet',columns=['result_cd'])
    original=pq.read_table(root/'data/01_bronze/food_inspections.parquet',columns=['Violations'])['Violations']
    preserved=pq.read_table(root/'data/02_silver/food_inspections.parquet',columns=['violations_text'])['violations_text']
    nonblank=pc.fill_null(pc.not_equal(pc.utf8_trim_whitespace(original),''),False)
    mismatches=pc.and_(nonblank,pc.fill_null(pc.not_equal(original,preserved),True))
    if pc.any(mismatches).as_py():
        raise ValueError('Nonblank original violation text changed')
    counts={'inspection_count_num':inspections,'fail_count_num':pc.sum(pc.cast(pc.equal(silver['result_cd'],'FAIL'),pa.int64())).as_py(),
            'decision_count_num':pc.sum(pc.cast(pc.is_in(silver['result_cd'],value_set=pa.array(['PASS','PASS W/ CONDITIONS','FAIL'])),pa.int64())).as_py()}
    for column,expected in counts.items():
        if pc.sum(facts[column]).as_py()!=expected:
            raise ValueError(f'Gold measure differs from Silver: {column}')
    if pc.sum(tables['02_fact_inspection_violation']['violation_count_num']).as_py()!=len(tables['02_fact_inspection_violation']):
        raise ValueError('Violation count measure differs from grain')
    for kind in ('inspection','violation','violation_coverage'):
        prefix=f'05_fact_{kind}_area_period'
        monthly=pq.read_table(folder/'marts/05_geospatial'/f'{prefix}_month.parquet')
        yearly=pq.read_table(folder/'marts/05_geospatial'/f'{prefix}_year.parquet')
        keys=['period_start_dtm','community_area_match_status_cd','community_area_num']
        if 'code_system_version' in monthly.column_names: keys.append('code_system_version')
        if 'violation_cd' in monthly.column_names: keys.append('violation_cd')
        for grain,table in [('MONTH',monthly),('YEAR',yearly)]:
            verify_grain(table,keys,prefix+grain,nullable=('community_area_num',))
            if set(table['period_grain_cd'].to_pylist())!={grain}:
                raise ValueError('Mixed regional period grain')
            verify_references(table,{'community_area_key':dimensions['community_area']['community_area_key']},prefix)
            if 'violation_key' in table.column_names:
                verify_references(table,{'violation_key':dimensions['violation']['violation_key']},prefix)
        for column in monthly.column_names:
            if additive_measure(prefix,column):
                if pc.sum(monthly[column]).as_py()!=pc.sum(yearly[column]).as_py():
                    raise ValueError(f'Month/year aggregate discrepancy: {prefix}.{column}')
    summary={'status':'PASS','primary_key_duplicates':0,'foreign_key_missing':0,
             'fact_rows':{name:len(table) for name,table in tables.items()},
             'dimension_rows':{name:len(table) for name,table in dimensions.items()},'measures':counts,
             'regional_grains_separated':True,'nonblank_original_text_mismatches':0}
    return summary
