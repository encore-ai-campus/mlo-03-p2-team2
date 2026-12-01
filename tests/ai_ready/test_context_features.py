from datetime import date
from importlib import import_module


def test_context_excludes_same_day_and_future_attributes_and_area_results():
    feature = import_module('src.ai_ready.context_features')
    records = [
        {'inspection_key':'a','license_number_key':'L','inspection_dtm':date(2022,1,1),'result_cd':'FAIL',
         'facility_type':'OLD','risk_level_cd':'RISK_1','inspection_type':'CANVASS','community_area_key':'region:1'},
        {'inspection_key':'b','license_number_key':'L','inspection_dtm':date(2022,1,2),'result_cd':'PASS',
         'facility_type':'NEW','risk_level_cd':'RISK_2','inspection_type':'NEW','community_area_key':'region:1'},
        {'inspection_key':'c','license_number_key':'L','inspection_dtm':date(2022,1,2),'result_cd':'FAIL',
         'facility_type':'SAME_DAY','risk_level_cd':'RISK_3','inspection_type':'SAME','community_area_key':'region:1'},
        {'inspection_key':'d','license_number_key':'L','inspection_dtm':date(2022,1,3),'result_cd':'PASS',
         'facility_type':'FUTURE','risk_level_cd':'RISK_3','inspection_type':'FUTURE','community_area_key':'region:1'},
    ]
    result = feature.context_rows(records, [], 365)
    assert result['a']['prior_facility_type_cd'] is None
    assert result['b']['prior_facility_type_cd'] == 'OLD'
    assert result['c']['prior_facility_type_cd'] == 'OLD'
    assert result['b']['prior_area_fail_rate'] == 1.0
    assert result['c']['prior_area_decision_count_num'] == 1
    # Latest prior day is ambiguous, so never pick an arbitrary same-day inspection.
    assert result['d']['prior_facility_type_cd'] is None
    assert result['d']['context_status_cd'] == 'AMBIGUOUS_PRIOR_DAY'


def test_license_feature_uses_issued_events_and_valid_period_without_future_status():
    feature = import_module('src.ai_ready.context_features')
    rows=[{'inspection_key':'a','license_number_key':'L','inspection_dtm':date(2022,1,2),'result_cd':'PASS',
           'facility_type':'X','risk_level_cd':'RISK_1','inspection_type':'CANVASS','community_area_key':'region:1'}]
    events=[{'license_number_key':'L','issued_dtm':date(2022,1,3),'term_start_dtm':date(2022,1,1),'term_end_dtm':date(2022,12,31)},
            {'license_number_key':'L','issued_dtm':date(2022,1,1),'term_start_dtm':date(2022,1,1),'term_end_dtm':date(9999,1,1)}]
    assert feature.context_rows(rows,events,365)['a']['known_valid_license_count_num'] == 0
    events.append({'license_number_key':'L','issued_dtm':date(2022,1,1),'term_start_dtm':date(2022,1,1),'term_end_dtm':date(2022,12,31)})
    assert feature.context_rows(rows,events,365)['a']['known_valid_license_count_num'] == 1
