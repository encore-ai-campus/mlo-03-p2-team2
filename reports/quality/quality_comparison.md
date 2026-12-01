# 공용 Bronze·Silver 품질 비교

분모는 해당 원천의 전체 행 수다. 결측 보존과 유효하지 않은 값의 null 전환을 구분한다. 이상 연도와 의미 미확정 코드는 플래그를 붙여 유지한다.

| 데이터 | 컬럼 | 규칙 | 분모 | Bronze 건수·비율 | Silver 건수·비율 | 처리 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| food_inspections | dba_name | Q-REPRESENTATION | 318,627 | 3 · 0.0009% | 0 · 0.0000% | normalize_representation |
| food_inspections | aka_name | Q-MISSING | 318,627 | 2,425 · 0.7611% | 2,425 · 0.7611% | retain_null_or_null_invalid |
| food_inspections | aka_name | Q-REPRESENTATION | 318,627 | 3 · 0.0009% | 0 · 0.0000% | normalize_representation |
| food_inspections | license_number_key | Q-MISSING | 318,627 | 19 · 0.0060% | 860 · 0.2699% | retain_null_or_null_invalid |
| food_inspections | facility_type | Q-MISSING | 318,627 | 5,358 · 1.6816% | 5,358 · 1.6816% | retain_null_or_null_invalid |
| food_inspections | facility_type | Q-REPRESENTATION | 318,627 | 308,533 · 96.8320% | 0 · 0.0000% | normalize_representation |
| food_inspections | risk_level_cd | Q-MISSING | 318,627 | 88 · 0.0276% | 88 · 0.0276% | retain_null_or_null_invalid |
| food_inspections | risk_level_cd | Q-REPRESENTATION | 318,627 | 318,539 · 99.9724% | 0 · 0.0000% | normalize_representation |
| food_inspections | address | Q-MISSING | 318,627 | 3 · 0.0009% | 3 · 0.0009% | retain_null_or_null_invalid |
| food_inspections | address | Q-REPRESENTATION | 318,627 | 246,272 · 77.2916% | 0 · 0.0000% | normalize_representation |
| food_inspections | city | Q-MISSING | 318,627 | 184 · 0.0577% | 184 · 0.0577% | retain_null_or_null_invalid |
| food_inspections | city | Q-REPRESENTATION | 318,627 | 759 · 0.2382% | 0 · 0.0000% | normalize_representation |
| food_inspections | city | Q-ALIAS-APPLIED | 318,627 | 14 · 0.0044% | 0 · 0.0000% | standardize |
| food_inspections | state_cd | Q-MISSING | 318,627 | 76 · 0.0239% | 76 · 0.0239% | retain_null_or_null_invalid |
| food_inspections | zip_code | Q-MISSING | 318,627 | 42 · 0.0132% | 42 · 0.0132% | retain_null_or_null_invalid |
| food_inspections | inspection_type | Q-MISSING | 318,627 | 1 · 0.0003% | 1 · 0.0003% | retain_null_or_null_invalid |
| food_inspections | inspection_type | Q-REPRESENTATION | 318,627 | 318,506 · 99.9620% | 0 · 0.0000% | normalize_representation |
| food_inspections | result_cd | Q-REPRESENTATION | 318,627 | 318,627 · 100.0000% | 0 · 0.0000% | normalize_representation |
| food_inspections | violations_text | Q-MISSING | 318,627 | 90,022 · 28.2531% | 90,022 · 28.2531% | retain_null_or_null_invalid |
| food_inspections | latitude | Q-MISSING | 318,627 | 1,065 · 0.3342% | 1,065 · 0.3342% | retain_null_or_null_invalid |
| food_inspections | longitude | Q-MISSING | 318,627 | 1,065 · 0.3342% | 1,065 · 0.3342% | retain_null_or_null_invalid |
| food_inspections | location_text | Q-MISSING | 318,627 | 1,065 · 0.3342% | 1,065 · 0.3342% | retain_null_or_null_invalid |
| food_inspections | inspection_record | Q-INSPECTION-REVIEW-RISK-LEVEL-CD | 318,627 | 90 · 0.0282% | 90 · 0.0282% | flag_and_preserve |
| business_licenses | license_number_key | Q-MISSING | 1,212,132 | 1 · 0.0001% | 1 · 0.0001% | retain_null_or_null_invalid |
| business_licenses | dba_name | Q-MISSING | 1,212,132 | 0 · 0.0000% | 398 · 0.0328% | retain_null_or_null_invalid |
| business_licenses | dba_name | Q-PLACEHOLDER-MISSING | 1,212,132 | 398 · 0.0328% | 0 · 0.0000% | standardize |
| business_licenses | city | Q-REPRESENTATION | 1,212,132 | 68 · 0.0056% | 0 · 0.0000% | normalize_representation |
| business_licenses | city | Q-ALIAS-APPLIED | 1,212,132 | 18 · 0.0015% | 0 · 0.0000% | standardize |
| business_licenses | state_cd | Q-MISSING | 1,212,132 | 12 · 0.0010% | 12 · 0.0010% | retain_null_or_null_invalid |
| business_licenses | zip_code | Q-MISSING | 1,212,132 | 329 · 0.0271% | 495 · 0.0408% | retain_null_or_null_invalid |
| business_licenses | zip_code | Q-INVALID-ZIP | 1,212,132 | 166 · 0.0137% | 0 · 0.0000% | standardize |
| business_licenses | recorded_status_cd | Q-REVIEW-CODE | 1,212,132 | 1 · 0.0001% | 1 · 0.0001% | flag_and_preserve |
| business_licenses | status_change_dtm | Q-MISSING | 1,212,132 | 1,131,478 · 93.3461% | 1,131,478 · 93.3461% | retain_null_or_null_invalid |
| business_licenses | term_start_dtm | Q-MISSING | 1,212,132 | 2,719 · 0.2243% | 2,719 · 0.2243% | retain_null_or_null_invalid |
| business_licenses | term_end_dtm | Q-MISSING | 1,212,132 | 170 · 0.0140% | 170 · 0.0140% | retain_null_or_null_invalid |
| business_licenses | term_end_dtm | Q-OUTSIDE-BUSINESS-RANGE | 1,212,132 | 2 · 0.0002% | 2 · 0.0002% | flag_and_preserve |
| business_licenses | application_created_dtm | Q-MISSING | 1,212,132 | 929,252 · 76.6626% | 929,252 · 76.6626% | retain_null_or_null_invalid |
| business_licenses | term_start_dtm + term_end_dtm | Q-PERIOD-INVERSION | 1,212,132 | 2,963 · 0.2444% | 2,963 · 0.2444% | flag_and_exclude_matching_candidate |
