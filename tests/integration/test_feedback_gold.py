from importlib import import_module

import pyarrow as pa
import pytest


def test_inspection_number_is_retained_but_fk_is_mapped_to_unknown():
    gold = import_module('src.gold.standardize')
    table = pa.table({'inspection_key':['1','2'], 'license_number_key':['11','missing']})
    result = gold.inspection_license_keys(table, {'11','__unknown__'})
    assert result['source_license_number_text'].to_pylist() == ['11','missing']
    assert result['license_number_key'].to_pylist() == ['11','__unknown__']


def test_violation_identity_distinguishes_eras_and_unifies_names():
    gold = import_module('src.gold.standardize')
    assert gold.violation_identity('pre_2018_07_01','1') == ('pre_2018-07-01','1')
    assert gold.violation_identity('from_2018_07_01','1') == ('2018-07-01','1')
    assert gold.violation_identity('2018-07-01','1') == ('2018-07-01','1')
    with pytest.raises(ValueError, match='code system'):
        gold.violation_identity('not-an-era','1')


def test_history_and_performance_outputs_share_the_same_count_and_calendar_words():
    gold=import_module('src.gold.standardize')
    table=pa.table({'same_day_inspection_count':[2], 'inspection_year_num':[2025],
                    'inspection_month_num':[1], 'failure_rate':[0.5]})
    result=gold.rename(table,gold.RENAMES)
    assert result.column_names==['same_day_inspection_count_num','year_num','month_num','fail_rate']


def test_regional_periods_are_separated_and_measures_are_additive_within_period():
    gold = import_module('src.gold.standardize')
    table = pa.table({'period_grain_cd':['month','year'], 'failed_count':[2,4], 'failure_rate':[0.2,0.4]})
    result = gold.regional_periods(table)
    assert set(result) == {'month','year'}
    assert result['month']['fail_count_num'].to_pylist() == [2]
    assert result['year']['fail_rate'].to_pylist() == [0.4]


def test_sparse_code_mart_does_not_sum_repeated_evaluation_denominators():
    validate=import_module('src.gold.validate')
    assert validate.additive_measure('05_fact_violation_area_period','code_inspection_count_num')
    assert not validate.additive_measure('05_fact_violation_area_period','evaluated_count_num')
    assert not validate.additive_measure('05_fact_violation_area_period','violation_code_ready_count_num')


def test_source_fingerprints_survive_windows_checkout_line_endings(tmp_path):
    snapshot=import_module('src.ingestion.snapshot')
    lf=tmp_path/'lf.py';crlf=tmp_path/'crlf.py'
    lf.write_bytes(b'x = 1\nprint(x)\n')
    crlf.write_bytes(b'x = 1\r\nprint(x)\r\n')
    assert snapshot.sha256(lf)!=snapshot.sha256(crlf)
    assert snapshot.text_sha256(lf)==snapshot.text_sha256(crlf)
    crlf.write_bytes(b'x = 2\r\nprint(x)\r\n')
    assert snapshot.text_sha256(lf)!=snapshot.text_sha256(crlf)
