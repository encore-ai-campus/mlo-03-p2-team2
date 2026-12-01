# 학습용 2종 기준선 평가

고정 시간 분할과 feature 역할 컬럼만 사용한다. 수치 결측 대체·스케일과 범주 사전은 train에서만 적합한다. 지역/이력 값은 매 시점보다 앞서 관측된 정답만 순차 갱신한다.

| 과제 | 모델 | 입력 피처 수 | 학습 표본 | Test 건수 | ROC-AUC | Average precision | Precision | Recall |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| preinspection_failure | constant | 0 | 213,919 | 28,161 | 0.5000 | 0.2124 | 0.0000 | 0.0000 |
| preinspection_failure | historical | 6 | 60,000 | 28,161 | 0.5731 | 0.2436 | 0.0000 | 0.0000 |
| preinspection_failure | enriched | 14 | 60,000 | 28,161 | 0.5861 | 0.2528 | 0.0000 | 0.0000 |
| next_inspection_violation_recurrence | constant | 0 | 179,964 | 47,472 | 0.5000 | 0.4173 | 0.0000 | 0.0000 |
| next_inspection_violation_recurrence | historical | 11 | 60,000 | 47,472 | 0.6653 | 0.5915 | 0.6789 | 0.2596 |
| next_inspection_violation_recurrence | enriched | 19 | 60,000 | 47,472 | 0.6583 | 0.5855 | 0.6793 | 0.2516 |
