# 현행 데이터 경로

공식 실행과 재현 방법은 [통합 파이프라인](../docs/pipeline.md)에 있다. 현행 스냅샷은 [매니페스트](snapshot_manifest.json)에 명시된 파일만 사용한다.

| 위치 | 내용 | 한 행의 의미 |
| --- | --- | --- |
| `00_origin/` | 팀 공용 원천과 분할 압축 파일 | 원천 스냅샷의 기록 |
| `01_bronze/` | 점검·인허가·지역 경계 Parquet 3종 | 원천 기록 1개. 값·순서 보존 |
| `02_silver/` | 표준화 테이블 3종과 행별 품질 플래그 | 기본 테이블은 Bronze와 1:1 |
| `02_silver/02_violation/` | 위반 격리·관측 파생 결과 | 위반 조각 또는 점검 관측 |
| `02_silver/03_repeat_inspection/` | 점검 이력 | 점검 1건 |
| `02_silver/05_geospatial/` | 점검별 지역 배정 | 점검 1건 |
| `03_gold/dimensions/` | 공용 차원 | 날짜·시설·위반 버전 등 각 차원 멤버 |
| `03_gold/facts/` | 01~05 상세 팩트 | 테이블별 grain은 모델 목록 참조 |
| `03_gold/marts/` | 관점별 분석·지역 월·연 집계 | 각 마트의 집계 단위 |
| `ai_ready/inspection_training/` | 현재 학습 릴리스 2종 | 점검 또는 기준 점검·위반 버전·코드 |

최종 학습 릴리스 경로는 매니페스트의 `training_release` 필드로 선택한다. 폴더 이름을 정렬해 최신 릴리스를 추측하지 않는다. 100 MB 제한보다 작은 95 MB를 기준으로 대용량 Parquet을 나누며 조각과 복원본의 SHA를 함께 기록한다. 복원본은 Git에 중복 업로드하지 않는다.

이전 `data/bronze`, `data/silver`, `data/gold`, 관점별 복제 스냅샷은 [보관 경로](../archive/pre_integration/data/)로 이동했다. [이동표](../archive/migration_map.csv)에서 이전 위치와 이동 전 지문을 확인할 수 있다. 현행 생성·검증 코드는 이 보관 경로를 입력으로 사용하지 않는다.

[전체 원천 컬럼 계보](../metadata/lineage/shared_columns.csv) · [모델·행 수·grain](../metadata/model_catalog/gold_tables.json) · [품질 전후 비교](../reports/quality/quality_comparison.md)
