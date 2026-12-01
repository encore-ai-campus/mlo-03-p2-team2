# 프로젝트 상세

2026-12-01 평가 피드백 반영안. 공용 Bronze·Silver, 관점별 Gold, 팀 학습용 AI Ready는 구현돼 있다. ‘AI Ready 구현 대기’는 이전 상태이며 이력은 보관 영역에 있다.

## 원천과 표준화

점검 318,627행, 인허가 1,212,132행, 지역 경계 77행의 동일 스냅샷을 사용한다. Bronze는 원천 값과 순서를 보존한다. 원천 65개 컬럼의 적용/제외 사유를 기록하고 공용 Silver에 업무 컬럼 39개를 적용한다.

대소문자·공백·명시적 City 오타·ZIP·가짜 결측·코드 허용값을 표준화한다. `0206`, `9999`처럼 파싱돼도 업무상 의심스러운 날짜는 플래그로 남기고 정상 기간 매칭 후보에서 제외한다. 비공란 위반 원문은 그대로 보존한다.

[공용 사전](https://github.com/encore-ai-campus/mlo-03-p2-team2/tree/main/metadata/data_dictionary) · [품질 전후 수치](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/reports/quality/quality_comparison.md) · [전체 컬럼 계보](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/metadata/lineage/shared_columns.csv)

## Gold와 지표

상세 팩트 7개와 공용 차원 9개를 사용한다. 지역의 기존 혼합 월·연 집계 3개는 마트 6개로 분리하고 점검 단위 지역 팩트를 제공한다. 위반은 분류 버전과 코드를 함께 식별하며 날짜 키는 점검일·발급일·기준일·후속일 역할을 구분한다.

차원에 없는 면허번호도 원천 후보 컬럼에 보존하고 실제 FK만 미상 차원에 연결한다. 비율과 코드별 반복 분모는 합산하지 않는다. 지표의 분자·분모와 grain은 측정값 사전에서 확인한다.

[테이블·grain·행 수](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/metadata/model_catalog/gold_tables.json) · [측정값 사전](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/metadata/data_dictionary/gold_measures.csv) · [편집 가능한 ERD](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/docs/chicago_food_star_schema.drawio)

## AI Ready

점검 직전 불합격과 다음 점검의 동일 위반 재관측 과제를 유지한다. 기존 이력에 과거 최근 점검의 시설·위험·점검 유형·지역, 지역의 이전 날짜 불합격률과 판정수, 기준일 이전 발급 면허의 기간 후보 수를 연결한다.

역할 계약 기준 피처 수는 불합격 6→14개, 재관측 11→19개다. 평가서의 불합격 7개와 실제 feature 역할 지정 6개의 차이는 실행 보고서에 구분한다. 같은 날짜·미래 값을 이력에 넣지 않는다. 지역 이력은 이전에 관측된 결과만 순차 갱신하는 prequential 평가다.

상수 모델, 기존 피처와 보강 피처의 간단한 로지스틱 회귀를 동일 시간 분할에서 비교한다. 전처리는 train에서만 적합하고 성능 변화는 실제 평가 결과로 확인한다.

[학습 계약](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/metadata/feature_dictionary/inspection_training/contract.json) · [기준선 결과](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/reports/ai_ready/baseline_metrics.md)

## 실행과 검증

```powershell
conda env create -f environment.yml
conda activate pro_2
python -m pytest -q
python -m src.pipeline --output reports/runs/current
python -m src.pipeline --output reports/runs/current --verify
```

기존 pro_2는 `conda env update -n pro_2 -f environment.yml`로 갱신한다. 게시본은 `python -m src.pipeline --published`로 분할본 복원과 지문·모델·학습 릴리스를 확인한다. 실제 Wiki 갱신은 main 검토 후 이 본문을 동기화하는 단계다.
