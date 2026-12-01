# 현행 데이터 사전

| 사전 | 내용 | 실행과의 연결 |
| --- | --- | --- |
| [단어](words.csv) | 공통 영문 단어와 한국어 뜻 | inspection, license, fail 등 공통 개념 |
| [도메인](domains.csv) | 타입·형식·허용 범위·결측 정책 | 식별자, 날짜, 건수, 비율, 코드 |
| [공용 Silver 컬럼](shared_silver_columns.csv) | 원천명 → 표준명·타입·변환 규칙·결정 ID | 생성·검증 코드가 직접 조회 |
| [공용 코드](shared_code_map.csv) | 원천 범주와 표준 코드·의미·상태 | 결과·위험·신청·상태 허용값 검사 |
| [값 별칭](value_aliases.csv) | 명시적 철자 수정 | City와 시설 유형의 관측 오타만 보정 |
| [Gold 컬럼·용어](gold_columns.csv) | 테이블별 컬럼·타입·역할·뜻 | 현재 Parquet에서 생성, 모델 검증과 대조 |
| [Gold 코드](gold_codes.csv) | 실제 상태·분류 코드의 뜻 | 비교 상태·재점검 구간·매칭 상태 확인 |
| [Gold 측정값](gold_measures.csv) | 산식과 가산성·grain | 건수와 비율을 구분하고 중복 합산 방지 |

원천 65개 전체의 적용·제외와 사유는 [컬럼 계보](../lineage/shared_columns.csv)에 있다. 기본 Silver의 업무 컬럼은 39개이며 `source_row_num`은 별도 계보 컬럼이다.

적용 상태와 의미 확정 상태는 별도다. `All`, `INQ` 등 review 값은 원천 표현을 유지하고 검토 플래그로 남긴다. 타입 사전의 `date`는 달력일 `date32`다. 학습의 역할·시점·결측·정답은 [AI Ready 계약](../feature_dictionary/inspection_training/contract.json)을 기준으로 확인한다.
