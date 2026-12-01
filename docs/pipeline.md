# 최신 통합 파이프라인

공식 실행 입구는 `python -m src.pipeline`이다. 원천 스냅샷을 복원·검증하고 공용 Bronze와 Silver를 만든 다음 다섯 관점의 업무 로직으로 Gold, 학습용 2종, 기준선 모델과 검증 보고서를 생성한다.

## 실행 환경과 명령

```powershell
conda env create -f environment.yml
conda activate pro_2
python -m pytest -q
python -m src.pipeline --output reports/runs/current
python -m src.pipeline --output reports/runs/current --verify
```

`pro_2`는 Python 3.14이며 패키지 버전의 기준은 루트 `requirements.txt`다. 같은 출력 경로가 이미 있으면 새 생성은 중단한다. 검증은 `--verify`, 별도 재실행은 새로운 `--output` 경로를 사용한다. 전역 환경에 pandas가 없는 경우에도 environment 명세로 필수 패키지를 함께 설치한다.

이미 `pro_2` 환경이 있으면 `conda env update -n pro_2 -f environment.yml`로 갱신하거나 해당 환경을 활성화한 뒤 `python -m pip install -r requirements.txt`를 실행한다.

검증을 마친 결과를 현행 배포 경로에 반영하는 명령은 다음과 같다.

```powershell
python -m src.pipeline --output reports/runs/current --verify --publish
python -m src.pipeline --published
```

게시된 파일은 `data/snapshot_manifest.json`에 명시돼 있다. 95,000,000바이트를 넘는 파일은 분할본과 각 조각의 SHA-256을 배포한다. 원본 Parquet은 로컬에서 복원하고, 분할본 및 복원본의 해시를 각각 검증한다. 게시 스냅샷의 복원은 `--published`에 포함된다. 새 출력 재생성은 전체 원천에서 수행하며 과거 관점별 파일이나 `archive/`를 읽지 않는다.

## 단계별 처리와 검증

| 단계 | 입력과 처리 | 산출물 | 확인할 조건 |
| --- | --- | --- | --- |
| Origin | Git에 고정한 CSV 압축 조각과 GeoJSON을 원천 목록의 SHA와 대조 | 읽기 전용 원천 스냅샷 | 원천 파일·조각·복원본의 크기와 SHA 일치 |
| Bronze | CSV 문자열과 GeoJSON 속성·도형을 원천 순서대로 보존 | 세 원천 Parquet, 원천 파일명·고정 스냅샷 적재 시각·행 순번 | 원천 대비 값·행 수·순서·키 일치 |
| Silver | 공용 사전으로 이름·타입·코드 변환, 결측·문자·ZIP·날짜·범주·좌표 품질 처리 | 기본 테이블 3종, 행별 플래그, 위반·이력·지역 파생 테이블 | 기본 행 보존, 기본 키 유일성, 규칙별 전후 수치 |
| Gold | 관점별 상세 grain, 역할별 날짜 키, 공용 차원, 버전별 위반 키, 기간 매칭·지역 배정 | 상세 팩트·공용 차원, 월/연 분리 마트 | PK 중복·선언 FK 누락 0, Silver 대비 측정값 대사, 월/연 총량 대사 |
| AI Ready | 기준일 이전 365일 이력, 이전 관측 속성·지역, 이전 발급 면허 기간 후보, 관측 정답 | 불합격·위반 재관측 학습 Parquet 2종 | 같은 날·미래 이력 배제, 시간 분할, 정답·기존 컬럼 전후 비교 |
| 기준선 | feature 역할 컬럼만 사용, train에서만 전처리 적합 | 상수·기존 피처·보강 피처의 시간순 평가 | 테스트 정답으로 학습·전처리·임계값을 선택하지 않음 |

## 원천과 계보

팀 기준은 점검 318,627행, 인허가 1,212,132행, 지역 경계 77행이다. 원천 조사 대상은 65개 컬럼이며 Silver 업무 컬럼은 39개다. 제외한 26개는 Bronze에서 값을 그대로 보존한다. 원천 전체의 적용/제외와 사유는 [전체 컬럼 계보](../metadata/lineage/shared_columns.csv)에, 실제 원천별 결측과 고유값은 [현재 프로파일](../reports/quality/source_profile.csv)에 기록한다.

Bronze의 `_LOAD_DTM`은 [스냅샷 기록](../metadata/source_catalog/snapshot.json)의 최초 공용 적재 시각을 재사용한다. 동일한 스냅샷을 재현할 때 새로운 시각을 임의로 붙이지 않는다. 새 원천을 도입할 때는 원천 체크섬·목록과 스냅샷 기록을 새로운 버전으로 갱신한다.

## 코드와 데이터 버전

`src/domains/01~05`에는 이번 통합 실행에 필요한 업무 로직이 남아 있다. 동일 이름의 파일은 패키지 상대 import로 구분하며 `sys.path`를 바꿔 서로 다른 `silver`, `quality`, `common`을 섞지 않는다. 과거 06 실행기와 독립 실행기는 보관 경로에 있다.

현재 실행에서 사용할 05 릴리스는 이번 실행의 산출물에서 명시적으로 선택한다. 예전 두 릴리스를 검색해 임의의 최신 폴더를 고르지 않는다. 인허가·점검·지역 Silver와 학습 입력은 공용 실제 경로를 사용하며, 04 입력 경로를 가장하는 임시 어댑터를 만들지 않는다.

`data/snapshot_manifest.json`은 게시 파일의 SHA·크기·분할본과 원천 식별자를 기록한다. 실행 코드·사전·계약의 지문도 연결한다. 코드가 변경된 뒤 옛 산출물을 검증하면 재생성이 필요한 변경으로 탐지한다. 의미 있는 데이터 변경과 단순 경로 이동은 [전후 비교 보고서](../reports/quality/baseline_changes.json)에서 구분한다.

## 문서와 보관

현행 사전은 `metadata/data_dictionary/`, 검증 결과는 `reports/quality/`와 `reports/ai_ready/`에서 확인한다. 보관본은 `archive/pre_integration/`에 모았으며 과거 실행 경로를 보존한다. [이동표](../archive/migration_map.csv)는 이동 전 SHA와 경로를 함께 기록한다. 보관 코드의 완전한 과거 실행 환경은 기준 커밋 `3dda023`으로 확인한다.

Wiki는 별도 Git 저장소다. 이번 브랜치에는 검토용 Wiki 본문도 함께 둔다. 브랜치 검토·main 반영 전에는 실제 Wiki를 먼저 최신 상태로 바꿨다고 표시하지 않는다.
