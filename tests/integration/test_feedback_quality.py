from datetime import date
from importlib import import_module

import pyarrow as pa
import pyarrow.parquet as pq
import pytest


def test_quality_normalizes_known_values_and_retains_review_values():
    quality = import_module('src.silver.quality')
    values, flags = quality.normalize_values('food_inspections', 'city', pa.array([' CHCICAGO ', 'CHICAGOO', 'Evanston', '']))
    assert values.to_pylist() == ['CHICAGO', 'CHICAGO', 'EVANSTON', None]
    assert flags['alias_applied'].to_pylist() == [True, True, False, False]
    values, flags = quality.normalize_values('food_inspections', 'facility_type', pa.array([' Restaurant ', 'restaurant', 'GROCERY   STORE']))
    assert values.to_pylist() == ['RESTAURANT', 'RESTAURANT', 'GROCERY STORE']


def test_quality_flags_unreasonable_dates_codes_and_zip_without_dropping_rows():
    quality = import_module('src.silver.quality')
    values, flags = quality.normalize_values('business_licenses', 'term_end_dtm',
        pa.array([date(9999,1,1), date(206,8,17), date(2028,1,1), None], pa.date32()))
    assert len(values) == 4
    assert flags['outside_business_range'].to_pylist() == [True, True, False, False]
    values, flags = quality.normalize_values('business_licenses', 'recorded_status_cd', pa.array([' aai ', 'INQ', 'BOGUS', None]))
    assert values.to_pylist() == ['AAI', 'INQ', None, None]
    assert flags['unregistered_code'].to_pylist() == [False, False, True, False]
    assert flags['review_code'].to_pylist() == [False, True, False, False]
    values, flags = quality.normalize_values('business_licenses', 'zip_cd', pa.array(['01234', '60601-1234', 'ABC', None]))
    assert values.to_pylist() == ['01234', '60601-1234', None, None]
    values, flags = quality.normalize_values('business_licenses', 'dba_name', pa.array(['N/A', 'NA FOODS', 'Shop']))
    assert values.to_pylist() == [None, 'NA FOODS', 'Shop']


def test_quality_rate_uses_explicit_denominator():
    quality = import_module('src.silver.quality')
    row = quality.comparison('x', 'zip_cd', 'Q-ZIP', 4, [False, True, False, True], [False]*4, 'null_invalid', [{'source_row_num':2}])
    assert row['bronze_violations'] == 2
    assert row['bronze_percent'] == 50.0
    assert row['silver_percent'] == 0.0


def test_nonblank_violation_original_and_geometry_are_preserved_exactly():
    quality=import_module('src.silver.quality')
    original=pa.array(['  1. Observed - Comments: text\n  ',None])
    result,_=quality.normalize_values('food_inspections','violations_text',original)
    assert result.equals(original)
    geometry=pa.array([' {"coordinates": []} '])
    result,_=quality.normalize_values('community_areas','geometry',geometry)
    assert result.equals(geometry)


def test_common_report_includes_representation_review_and_duplicate_rules(tmp_path):
    quality=import_module('src.silver.quality')
    for directory in ('01_bronze','02_silver'):(tmp_path/'data'/directory).mkdir(parents=True)
    pq.write_table(pa.table({'Risk':['All',''],'source_row_num':[1,2]}),tmp_path/'data/01_bronze/food_inspections.parquet')
    pq.write_table(pa.table({'risk_level_cd':['ALL',None],'source_row_num':[1,2]}),tmp_path/'data/02_silver/food_inspections.parquet')
    pq.write_table(pa.table({'review_risk_level_cd':[True,False],'exact_duplicate':[False,False],
                             'source_row_num':[1,2]}),tmp_path/'data/02_silver/inspection_rule_flags.parquet')
    result=quality.report(tmp_path,{'food_inspections':[{'source_column':'Risk','target_column':'risk_level_cd',
                                                      'decision_id':'STD-06','transform':'code_map','type':'string'}]})
    rows={r['rule_id']:r for r in result}
    assert rows['Q-REPRESENTATION']['bronze_percent']==50.0
    assert rows['Q-INSPECTION-REVIEW-RISK-LEVEL-CD']['silver_percent']==50.0
    assert rows['Q-INSPECTION-EXACT-DUPLICATE']['bronze_violations']==0


def test_quality_does_not_claim_rules_for_unrelated_columns():
    quality=import_module('src.silver.quality')
    _,flags=quality.normalize_values('business_licenses','city',pa.array(['CHICAGO']))
    assert 'invalid_zip' not in flags
    assert 'unregistered_code' not in flags
    _,flags=quality.normalize_values('business_licenses','zip_code',pa.array(['60601']))
    assert 'invalid_zip' in flags
    assert 'review_code' not in flags
