# Chicago Food Safety Data Quality & AI-Ready Platform

시카고 공개 원천 3종을 표준화하고 다섯 관점을 연결한 **공용 차원 9개·상세 팩트 7개·지역 월/연 마트 6개**, 학습용 AI Ready 2종을 구축했습니다. 모든 수치는 Git에 고정한 원천 스냅샷 기준입니다.

[빠른 실행](#7-주요-프로시저) · [데이터 경로](data/README.md) · [품질 전후 비교](reports/quality/quality_comparison.md) · [평가 피드백 반영](reports/quality/evaluation_feedback_progress.md)

## 1. 팀 소개

**치카치카**

| 팀원 | 담당 관점 | GitHub |
| --- | --- | --- |
| 이하영 | 01 점검 성과 | [@coffeewoouuu](https://github.com/coffeewoouuu) |
| 이자연 | 02 위반 유형 | [@naturedevworks](https://github.com/naturedevworks) |
| 김한울 | 03 반복 위반·재검사 | [@hannyeee](https://github.com/hannyeee) |
| 노진산 | 04 사업체 인허가 | [@jinsan02](https://github.com/jinsan02) |
| 오정민 | 05 지역 분석 | [@OZAM0415](https://github.com/OZAM0415) |

## 2. 프로젝트 개요

| 공식 원천 | 고정한 규모 | 데이터 내용 |
| --- | ---: | --- |
| [Food Inspections](https://data.cityofchicago.org/d/4ijn-s7e5) | 318,627행 | 점검일·결과·시설 유형·위반 원문·좌표 |
| [Business Licenses](https://data.cityofchicago.org/d/r5kz-chrr) | 1,212,132행 | 발급·갱신 이력·사업장·유효기간 |
| [Community Area Boundaries](https://data.cityofchicago.org/d/igwz-8jzy) | 77개 지역 | 점검 위치를 배정할 지역 경계 |

### AS-IS · 데이터가 서로 달라서 생기는 문제

- **같은 면허번호의 이름과 역할이 다릅니다.** 점검의 `License #`와 인허가의 `LICENSE NUMBER`를 연결해야 합니다. 점검의 `0` 840건·`9999999` 1건은 실제 연결 값으로 쓰기 어렵고, 번호만 연결하면 발급·갱신 이력 때문에 점검 한 건이 여러 행으로 늘어납니다.
- **문자열과 날짜의 표현이 다릅니다.** City의 `CHCICAGO`·`CHICAGOO`, 시설 유형의 대소문자·공백 차이가 범주를 나눕니다. 원천 날짜는 `MM/DD/YYYY`이고 `0206`·`9999`도 날짜로 읽히므로 파싱 성공과 업무 유효성을 따로 검사해야 합니다.
- **위반과 판정의 단위가 다릅니다.** `Violations` 한 셀에 코드·설명·`Comments:`가 함께 들어 있습니다. 원문 공란 90,022건을 무위반으로 볼 수 없고, `No Entry`·`Out of Business` 같은 미평가 결과를 불합격률 분모에 넣어서도 안 됩니다.
- **코드·공간·집계의 기준이 다릅니다.** 같은 위반 코드도 2018-07-01 전후 의미가 다릅니다. 점검 좌표는 지역 경계와 별도이며, 월 집계와 연 집계를 한꺼번에 합하면 같은 점검을 중복 계산합니다.

### TO-BE · 프로젝트 목표

공용 Bronze·Silver에서 값과 계보를 보존하고, Gold에서 키·grain·분모를 통일합니다. 예측 기준일보다 앞서 관측한 피처와 이후 확인한 정답을 분리해 학습 가능한 데이터로 제공합니다.

[현재 원천 프로파일](reports/quality/source_profile.csv) · [65개 전체 컬럼 계보](metadata/lineage/shared_columns.csv) · [표준화·품질 결정](docs/standardization.md)

## 3. 기술 스택

| 용도 | 기술 |
| --- | --- |
| 처리·저장·공간 | ![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white) ![Parquet](https://img.shields.io/badge/Apache-Parquet-168B89) ![Shapely](https://img.shields.io/badge/Shapely-1F766E) ![GeoJSON](https://img.shields.io/badge/GeoJSON-3A6B35) |
| 검증·설계 | ![pytest](https://img.shields.io/badge/pytest-0A9EDC?logo=pytest&logoColor=white) ![draw.io](https://img.shields.io/badge/draw.io-F08705?logo=diagramsdotnet&logoColor=white) |

## 4. WBS

| 작업 | 담당 | 기간 KST | 산출물·기록 |
| --- | --- | --- | --- |
| 공용 원천 고정 | 노진산 | 11/20 | [원천 반영](https://github.com/encore-ai-campus/mlo-03-p2-team2/commit/69d1105) |
| 관점별 분석·모델링 | 01~05 담당자 | 11/19~11/23 | 관점별 코드·테스트·결과, [이전 이력](archive/README.md) |
| 공용 Bronze·Silver | 이자연 | 11/23 | [PR #11](https://github.com/encore-ai-campus/mlo-03-p2-team2/pull/11) |
| 공용 Gold | 김한울 | 11/23 | [통합 모델](https://github.com/encore-ai-campus/mlo-03-p2-team2/commit/be9f8f1) |
| 학습용 AI Ready 2종 | 오정민 | 11/23 | [PR #16](https://github.com/encore-ai-campus/mlo-03-p2-team2/pull/16) |
| 일괄 실행·문서 통합 | 노진산 | 11/23 | [공용 입력 연결](https://github.com/encore-ai-campus/mlo-03-p2-team2/commit/c72ba8b) |
| 평가 피드백·구조 개편·품질·피처 보강 | 노진산 | 12/01 | [계획과 검증 결과](reports/quality/evaluation_feedback_progress.md) |

## 5. 요구사항 명세

| ID | 단계 | 요구사항 | 검증 코드·근거 | 결과 |
| --- | --- | --- | --- | :---: |
| O-01 | Origin | 원천·분할본·복원본의 무결성 | [restore_origin.py](src/ingestion/restore_origin.py) | ✅ |
| B-01 | Bronze | 원천의 값·행 수·순서 보존 | [build.py](src/bronze/build.py) | ✅ |
| B-02 | Bronze | 원천 파일·적재 시각·행 순번 추적 | [스냅샷 기록](metadata/source_catalog/snapshot.json) | ✅ |
| S-01 | Silver | 사전에 맞춘 컬럼·타입·코드 표준화 | [공용 사전·검증](src/silver/shared_dictionary.py) | ✅ |
| S-02 | Silver | 기본 행 보존·원문 보존·예외 플래그 | [Silver 생성](src/silver/build.py) · [원문 대조](src/gold/validate.py) | ✅ |
| Q-01 | 품질 | 규칙별 Bronze·Silver 건수·비율·사유 | [quality.py](src/silver/quality.py) · [비교표](reports/quality/quality_comparison.csv) | ✅ |
| G-01 | Gold | PK 중복·선언 FK 누락 0 | [validate.py](src/gold/validate.py) · [실제 검증](reports/quality/model_validation.json) | ✅ |
| G-02 | Gold | 날짜 역할·위반 버전·집계 grain 통일 | [standardize.py](src/gold/standardize.py) · [측정값 사전](metadata/data_dictionary/gold_measures.csv) | ✅ |
| A-01 | AI Ready | 같은 날·미래 이력 배제, 시간순 분할 | [이력·정답](src/ai_ready/inspection_training.py) · [추가 피처](src/ai_ready/context_features.py) | ✅ |
| R-01 | 재현 | 입력·코드·산출물 지문, 분할 복원·재검증 | [snapshot.py](src/ingestion/snapshot.py) · [배포 매니페스트](data/snapshot_manifest.json) | ✅ |

검증은 명시한 데이터 계약에 대한 결과입니다. `All` 90건·`INQ` 1건처럼 의미가 미확정인 값은 검토 플래그로 유지합니다. 원천 65개 중 Silver 업무 컬럼은 39개이며, 미사용 26개도 Bronze에서 보존합니다.

## 6. ERD와 Gold 모델

![점검·인허가·지역의 공용 차원과 상세 팩트](docs/chicago_food_gold_erd.png)

[위반·재점검 ERD](docs/chicago_food_violation_erd.png) · [편집 가능한 draw.io](docs/chicago_food_star_schema.drawio) · [모든 컬럼·코드 사전](metadata/data_dictionary/README.md)

| 관점 | 상세 Fact | 한 행의 의미 | 측정값 | 행 수 |
| --- | --- | --- | --- | ---: |
| 01 점검 | `01_fact_inspection` | 점검 1건 | 점검·판정·불합격 건수 | 318,627 |
| 02 위반 | `02_fact_inspection_violation` | 정상 위반 조각 1개 | 위반 조각 수 1 | 1,029,281 |
| 03 재점검 | `03_fact_reinspection` | 기준 불합격 점검 1건 | 기준 불합격·재점검 건수 | 61,344 |
| 03 재관측 | `03_fact_repeat_violation` | 기준 점검·버전·코드 조합 1개 | 비교 가능·재관측 건수 | 444,768 |
| 04 인허가 | `04_fact_license_event` | 발급·갱신 기록 1건 | 인허가 이력 수 1 | 1,212,132 |
| 04 기간 매칭 | `04_fact_inspection_license_match` | 점검일의 면허 후보를 확인한 점검 1건 | 기간 후보 수 | 318,627 |
| 05 지역 | `05_fact_inspection_area` | 지역 배정 결과를 기록한 점검 1건 | 점검 건수 1 | 318,627 |

기존 Gold의 지역 집계 팩트 3개는 월·연을 나눈 **마트 6개**로 옮겼습니다. 점검 단위 지역 팩트를 추가해 상세 팩트는 9→7개가 됐습니다. 월·연을 함께 합산하거나 코드별로 반복된 판정 분모를 더하지 않습니다.

`inspection_date_key`·`issued_date_key`·`base_date_key`·`followup_date_key`는 같은 날짜 차원을 역할별로 참조합니다. 위반 키는 버전과 코드의 조합입니다. 차원에 없는 원천 면허번호 15,724행은 원천 번호를 별도 보존하고 실제 FK만 미상 차원에 연결했습니다.

[테이블·grain·행 수](metadata/model_catalog/gold_tables.json) · [컬럼](metadata/data_dictionary/gold_columns.csv) · [코드 뜻](metadata/data_dictionary/gold_codes.csv) · [측정값·가산성](metadata/data_dictionary/gold_measures.csv)

## 7. 주요 프로시저

**Origin → 공용 Bronze → 공용 Silver·품질 → 관점별 Gold → 공용 모델 → AI Ready·기준선**

```powershell
conda env create -f environment.yml
conda activate pro_2
python -m pytest -q
python -m src.pipeline --output reports/runs/current
python -m src.pipeline --output reports/runs/current --verify
```

기존 환경은 `conda env update -n pro_2 -f environment.yml`로 갱신합니다. 이미 생성된 출력은 `--verify`, 새 재생성은 다른 `--output` 경로를 사용합니다. Git 배포 파일의 분할 복원과 검증은 `python -m src.pipeline --published`입니다.

[실행·게시 상세](docs/pipeline.md) · [현재 데이터 경로](data/README.md) · [과거 파일 이동표](archive/migration_map.csv) · [Wiki 갱신안](docs/wiki/README.md)

## 8. 수행 결과

### 같은 점검 ID로 본 단계별 변화

점검 **`1434559`**의 실제 산출물입니다. 비공란 위반 원문은 모든 단계에서 보존·추적합니다.

| 단계 | 실제 값과 변화 |
| --- | --- |
| Origin → Bronze | `Facility Type=Restaurant`, `Results=Fail`, `Inspection Date=04/04/2014` · 원천 값·행 순번 보존 |
| Silver | `facility_type=RESTAURANT`, `result_cd=FAIL`, `inspection_dtm=2014-04-04` |
| Gold | `inspection_count_num=1`, `fail_count_num=1`, `match_status_cd=UNIQUE_MATCH` |
| AI Ready | 이전 점검과 199일 차이, 이전 지역 판정 828건, 발급·기간 후보 1건, `label_fail_flag=true` |

[두 개 점검의 전체 전후 값](reports/quality/transformation_examples.json)

### 품질과 모델 변화

| 항목 | 전 → 후 |
| --- | --- |
| 점검 면허번호 결측 | 19건 → 860건 · 센티널 841건을 null로 표준화 |
| 인허가 ZIP | 무효 형식 166건 → null+플래그 · 선행 0 보존 |
| 인허가 상호 | 가짜 결측 토큰 398건 → null+플래그 |
| 특이 만료 연도 | `0206`, `9999` 각 1건 유지·표시, 정상 기간 후보에서 제외 |
| 기간 역전 | 2,963건 유지·표시, 매칭 후보에서 제외 |
| 시설 유형 차원 멤버 | 528 → 473 · 미상 포함 |
| 점검 유형 차원 멤버 | 111 → 99 · 미상 포함 |
| 키·원문 검증 | PK 중복 0, FK 누락 0, 비공란 위반 원문 불일치 0 |

[규칙별 분모·건수·비율·예시](reports/quality/quality_comparison.md) · [기존 데이터와 값 대조](reports/quality/baseline_changes.json)

### AI Ready 2종과 기준선

| 과제 | 학습 행 수 | feature 역할 컬럼 | 전체 컬럼 | 실제 양성 |
| --- | ---: | ---: | ---: | ---: |
| 점검 직전 불합격 | 273,488 | 6 → 14 | 14 → 22 | 61,344 · 22.43% |
| 다음 점검 동일 위반 재관측 | 287,535 | 11 → 19 | 20 → 28 | 116,674 · 40.58% |

추가 피처는 이전 관측 시설·위험·점검 유형·지역, 지역의 과거 불합격률과 판정수, 이전 발급 면허의 기간 후보 수와 관측 상태입니다. 현재 점검의 속성이 사전에 알려졌다고 가정하지 않습니다. 지역 성과는 기준일 이전에 관측된 결과만 순차 갱신합니다.

| Test 기준선 | 기존 피처 AP | 보강 피처 AP | 기존 ROC-AUC | 보강 ROC-AUC |
| --- | ---: | ---: | ---: | ---: |
| 불합격 | 0.2436 | 0.2528 | 0.5731 | 0.5861 |
| 재관측 | 0.5915 | 0.5855 | 0.6653 | 0.6583 |

고정 시간 분할에서 train만으로 전처리하고 모델당 최대 60,000행으로 간단한 로지스틱 회귀를 적합했습니다. AP는 average precision입니다. 피처 보강은 불합격 과제에서 개선됐고 재관측에서는 소폭 하락했습니다. 임계값 0.5에서 불합격 모델의 양성 예측은 0건이며, 모델 최적화 완료를 뜻하지 않습니다.

기존 학습 행·이력·정답 값은 유지했습니다. 평가서가 언급한 ‘불합격 피처 7개’와 실제 계약의 feature 역할 6개를 구분했습니다.

[학습 계약](metadata/feature_dictionary/inspection_training/contract.json) · [현재 학습 릴리스](data/snapshot_manifest.json) · [기준선 전체 결과](reports/ai_ready/baseline_metrics.md)

## 9. 한 줄 회고

**Keep** : 팀원별 역할을 분담하고 데이터 처리 과정을 단계별로 정리한 점 <br>
**Problem** : 분석 관점을 스스로 충분히 고민하기보다 제안된 관점을 중심으로 진행하다 보니, 각 관점의 목적과 의미를 깊이 이해하는 데 다소 아쉬움이 있었음<br>
**Try** : 프로젝트 초기에 데이터 활용 목적을 충분히 고민하고, 분석 관점과 데이터 표준화 및 품질 검증 기준을 명확히 정의하기<br>

**Liked** : 원천 데이터가 분석 가능한 데이터로 변하는 전체 과정을 경험한 점<br>
**Learned** : Bronze, Silver, Gold 계층의 역할과 데이터 품질 관리의 중요성을 이해한 점<br>
**Lacked** : 데이터 모델링 경험과 데이터 품질 검증에 대한 이해가 다소 부족했던 점<br>
**Longed For** : 실제 데이터 활용 목적에 맞는 모델링과 AI-Ready Data 구축 과정을 더 깊이 경험해 보고 싶음<br>

| 팀&#8288;원 | 한 줄 회고 |
| :---: | --- |
| 이&#8288;하&#8288;영 | 분석 관점을 조금 더 고민한 뒤 설정했어야 하는데, 그 부분이 아쉬웠던 것 같습니다. |
| 이&#8288;자&#8288;연 | 배운 내용을 실제 데이터셋에 단계별로 적용해 볼 수 있어 의미 있었습니다.<br>다음 프로젝트에서는 통합 전 사전 규칙을 명확히 수립하고,<br>전체 흐름에 맞춰 단계를 체계화하는 과정을 보완할 계획입니다. |
| 김&#8288;한&#8288;울 | 프로젝트를 충분히 이해한 뒤 작업을 시작했어야 했는데<br>시간에 쫓겨 바로 진행하다 보니 방향이 많이 흔들렸던 것 같습니다. |
| 노&#8288;진&#8288;산 | AI에게 데이터셋과 골드 분석 관점을 미리 뽑게 했었는데,<br>골드 분석 관점 도출하기를 AI에게 기회를 빼앗긴거 같아서 아쉬웠습니다. |
| 오&#8288;정&#8288;민 | 이번 교육 과정에서 배운 내용을 충분히 이해하고 숙지하지 못한 상태로<br>프로젝트를 시작한 점이 아쉬웠습니다.<br>그로 인해 AI에 지나치게 의존하여 프로젝트를 진행하게 되었고,<br>초반부터 명확한 방향을 잡지 못한 채 끝까지 이어갔다는 점이 가장 큰 아쉬움으로 남습니다. |
