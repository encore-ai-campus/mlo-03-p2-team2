# 현행 저장소 구조

```text
data/
  00_origin/                 공용 원천 스냅샷 1벌
  01_bronze/                 공용 원천 보존 테이블 3종
  02_silver/                 공용 표준화 테이블 3종·품질 플래그
    02_violation/            위반 관측·격리
    03_repeat_inspection/    점검 이력
    05_geospatial/           점검별 지역 배정
  03_gold/
    dimensions/              공용 차원 9개
    facts/                   상세 팩트 7개
    marts/                   관점별 집계·지역 월/연 분리
  ai_ready/                  현재 학습 릴리스 2종
  snapshot_manifest.json     최종 파일·분할본·SHA
src/
  pipeline.py                공식 실행 입구
  ingestion/                 원천 복원·스냅샷 검증
  bronze/                    공용 Bronze
  silver/                    공용 Silver·품질
  gold/                      공용 모델·검증
  ai_ready/                  학습 데이터·기준선 평가
  domains/01~05_.../          현재 필요한 관점별 업무 로직
  profiling/                 현재 프로파일·계보·사전
metadata/                    사전·계보·모델·학습 계약
reports/                     현행 검증 결과
docs/                        현재 설명·ERD·Wiki 검토 본문
archive/pre_integration/     이전 독립 코드·스냅샷·초안
archive/migration_map.csv    이동 경로·지문·사유
```

공용 기본 테이블은 하나씩 유지한다. 이전 `data/bronze`, `data/silver`, `data/gold`와 관점별 보관 릴리스를 현행 입력으로 검색하지 않는다.

공식 경로는 [data/README](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/data/README.md), 지문은 [스냅샷 매니페스트](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/data/snapshot_manifest.json), 옛 경로는 [이동표](https://github.com/encore-ai-campus/mlo-03-p2-team2/blob/main/archive/migration_map.csv)에서 확인한다. 이 본문은 작업 브랜치 검토 후 실제 Wiki에 동기화한다.
