"""Generate current profiling, full-source lineage and Gold dictionaries."""

import csv
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from src.silver.shared_dictionary import load_shared_columns
from src.silver.quality import missing
from src.gold.validate import GRAINS,DIM_KEYS,additive_measure


ROOT=Path(__file__).resolve().parents[2]
DESCRIPTIONS={
 'inspection_key':'점검 1건의 표준 식별자. 공용 점검 팩트 참조',
 'base_inspection_key':'재점검·위반 비교의 기준 점검 식별자',
 'followup_inspection_key':'기준일 이후 비교 대상으로 관측된 점검 식별자. 관측되지 않으면 null',
 'license_event_key':'발급·갱신 등 인허가 기록 1건의 식별자',
 'matched_license_event_key':'점검일의 후보가 유일할 때 연결한 인허가 기록 키. 미확정이면 null',
 'license_number_key':'공용 면허 차원 FK. 원천 번호가 차원에 없으면 __unknown__',
 'source_license_number_text':'원천에서 표준화한 연결 후보 면허번호. 차원 미존재여도 원래 후보 값을 보존',
 'violation_key':'코드 체계 버전과 위반 코드의 조합을 나타내는 공용 위반 차원 키',
 'code_system_version':'2018-07-01 또는 pre_2018-07-01. 분류 변경 전후 코드를 구분',
 'violation_cd':'분류 체계 안에서의 위반 코드. 단독으로 차원에 연결하지 않음',
 'violation_description_text':'해당 코드·버전의 대표 설명 또는 팩트에서 실제 관측한 설명',
 'violation_comments_text':'위반 원문에서 Comments 표시 뒤 분리한 점검 의견',
 'source_violations_fragment_text':'개별 위반 후보의 원문 조각',
 'inspection_count_num':'해당 행이 나타내는 점검 수. 상세 팩트는 1',
 'decision_count_num':'PASS, PASS W/ CONDITIONS, FAIL 중 하나로 판정된 점검 수',
 'pass_count_num':'PASS로 판정된 점검 수',
 'conditional_pass_count_num':'PASS W/ CONDITIONS로 판정된 점검 수',
 'fail_count_num':'FAIL로 판정된 점검 수',
 'fail_rate':'fail_count_num / 판정 점검 수. 분모 0이면 null',
 'violation_count_num':'정상 분류된 위반 조각의 수. 조각 단위 팩트는 1',
 'comparison_count_num':'비교 상태가 comparable이면 1, 아니면 0',
 'repeat_count_num':'동일 버전·코드가 다음 비교 가능 점검에서 재관측되면 1, 나머지는 0. 분모는 comparison_count_num',
 'base_fail_count_num':'기준 불합격 점검 1건을 나타내는 값 1',
 'reinspection_count_num':'후속 점검이 연결되면 1, 연결되지 않으면 0',
 'license_event_count_num':'인허가 기록 1건을 나타내는 값 1',
 'candidate_count_num':'시작일 ≤ 점검일 ≤ 만료일을 만족하는 기간 후보 수. 날짜 범위 오류 제외',
 'days_to_followup_num':'후속 점검일 - 기준 점검일의 달력 일수. 점검별 평균 시 grain을 먼저 확인',
 'inspection_date_key':'점검일 역할의 dim_date FK',
 'issued_date_key':'인허가 발급일 역할의 dim_date FK',
 'base_date_key':'기준 점검일 역할의 dim_date FK',
 'followup_date_key':'후속 점검일 역할의 dim_date FK. 관측되지 않으면 미상 날짜 키',
 'year_num':'날짜의 연도. 점검·발급 등 날짜 역할과 독립적인 달력 속성',
 'month_num':'날짜의 월 1~12',
 'date_key':'ISO 달력일 또는 __unknown__인 공용 날짜 식별자',
 'calendar_dtm':'실제 달력일 date32. 미상 날짜 행은 null',
 'comparison_status_cd':'후속 점검의 결과와 위반 파싱 상태를 포함한 비교 가능 여부',
 'reinspection_window_cd':'기준일 이후 재점검 관측 구간. 아래 코드표에서 정확한 범위 확인',
 'community_area_match_status_cd':'좌표와 지역 경계의 배정 결과. 미배정 사유를 포함',
 'community_area_key':'경계 버전과 지역 번호의 조합. 배정 불가 시 __unknown__',
 'boundary_version':'지역 경계 원천의 SHA-256으로 고정한 공간 버전',
 'period_grain_cd':'MONTH 또는 YEAR. 서로 다른 테이블로 분리하며 함께 합산하지 않음',
 'period_start_dtm':'집계 월 또는 연도의 시작일',
 'period_end_dtm':'집계 월 또는 연도의 종료일',
 'covered_start_dtm':'원천 관측 범위와 집계 구간이 겹치는 시작일',
 'covered_end_dtm':'원천 관측 범위와 집계 구간이 겹치는 종료일',
 'partial_period_flag':'원천 관측 범위가 집계 월·연 전체를 덮지 않으면 true',
 'source_row_num':'원천의 1부터 시작하는 논리 레코드 순번',
 'item_sequence_num':'원천 한 행 안에서 분리한 위반 조각 순번',
 'description_variant_count_num':'코드·버전에서 관측한 서로 다른 설명 수. 합산하지 않음',
 'description_variant_count':'코드·기간에서 관측한 서로 다른 설명 수. 합산하지 않음',
}
CODE_LABELS={
 'comparable':'비교 가능한 기준·후속 결과 및 파싱 완료 위반 기록',
 'no_followup':'관측 범위에 후속 점검 없음',
 'UNIQUE_MATCH':'유효기간 후보 1건', 'MULTIPLE_MATCHES':'유효기간 후보 여러 건으로 연결 미확정',
 'NO_VALID_PERIOD':'면허번호는 있으나 점검일을 포함한 정상 기간 후보 없음',
 'NO_LICENSE_NUMBER_MATCH':'원천 면허번호가 인허가 차원에 없음',
 'MISSING_LICENSE_NUMBER':'점검의 면허번호가 공란 또는 무효 센티널',
 'unique_area':'유일한 지역에 배정', 'UNIQUE_AREA':'유일한 지역에 배정',
 'missing_coordinates':'좌표 공란', 'MISSING_COORDINATES':'좌표 공란',
 'outside_boundaries':'경계 밖', 'OUTSIDE_BOUNDARIES':'경계 밖',
 'within_30_days':'기준일 다음 날부터 30일 이내',
 'within_30_days_flag':'기준일 다음 날부터 30일 이내 여부',
 'ambiguous_same_day':'기준 또는 연결할 날짜에 복수 점검이 있어 유일한 순서를 정할 수 없음',
 'base_violations_unconfirmed':'기준 점검의 위반 원문이 없거나 파싱이 완료되지 않아 비교 불가',
 'followup_violations_unconfirmed':'후속 점검의 위반 원문이 없거나 파싱이 완료되지 않아 비교 불가',
 'insufficient_observation':'기준일 뒤 30일을 모두 확인하기 전에 원천 관측 기간이 종료됨',
 'matched':'정의된 1~30일 내 재점검 유형의 후속 점검을 유일하게 연결',
 'not_observed':'30일 구간을 관측했으나 조건을 만족하는 재점검이 관측되지 않음',
 'missing_license':'면허번호가 없어 같은 면허 이력을 연결할 수 없음',
 'missing_date':'점검일이 없어 시간순 연결을 결정할 수 없음',
 'dated':'점검일과 면허번호로 날짜 순서를 정할 수 있는 점검',
 'parsed':'승인 위반 코드가 있고 격리된 조각 없이 파싱 완료',
 'partial':'승인 코드와 격리되거나 해석하지 못한 원문이 함께 있음',
 'raw_missing':'위반 원문이 비어 있음. 무위반이나 양성/음성 정답을 의미하지 않음',
 'unrecognized':'비공란 원문에서 승인 위반 코드를 확인하지 못함',
}


def write_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)


def generate(root):
    fields=load_shared_columns(ROOT)
    profiles,lineage=[],[]
    for dataset,specs in fields.items():
        table=pq.read_table(root/'data/01_bronze'/f'{dataset}.parquet')
        mapping={spec['source_column']:spec for spec in specs}
        for column in table.column_names:
            if column in ('_SRC_FILE','_LOAD_DTM','source_row_num'): continue
            spec=mapping.get(column)
            absent=sum(missing(table[column]))
            profiles.append({'dataset':dataset,'column':column,'rows':len(table),'bronze_type':str(table[column].type),
                             'missing_count':absent,'missing_percent':round(absent*100/len(table),6),
                             'distinct_count':pc.count_distinct(table[column]).as_py()})
            lineage.append({'dataset':dataset,'source_column':column,'bronze_column':column,
                            'silver_column':spec['target_column'] if spec else '',
                            'action':'standardize' if spec else 'bronze_only',
                            'decision_id':spec['decision_id'] if spec else 'SCOPE-01',
                            'rule':spec['transform'] if spec else 'preserve_in_bronze',
                            'reason':'shared analysis input' if spec else 'outside current shared analysis scope; fully retained and profiled in Bronze',
                            'bronze_file':f'data/01_bronze/{dataset}.parquet',
                            'silver_file':f'data/02_silver/{dataset}.parquet' if spec else ''})
    if len(lineage)!=65 or sum(row['action']=='standardize' for row in lineage)!=39:
        raise ValueError('Source column lineage must cover all 65 columns, with 39 shared Silver fields')
    write_csv(root/'metadata/lineage/shared_columns.csv',lineage)
    write_csv(root/'reports/quality/source_profile.csv',profiles)
    derived=[]
    for path in sorted((root/'data/02_silver').rglob('*.parquet')):
        if path.parent==root/'data/02_silver' and path.stem in fields:continue
        for field in pq.read_schema(path):
            derived.append({'table':path.stem,'file':path.relative_to(root).as_posix(),'column':field.name,
                            'type':str(field.type),'description':DESCRIPTIONS.get(field.name,field.name.replace('_',' ')),
                            'decision_id':'QUALITY-01' if 'flags' in path.name else 'GOLD-01'})
    write_csv(root/'metadata/data_dictionary/silver_derived_columns.csv',derived)
    (root/'metadata/source_profiles.json').write_text(json.dumps(profiles,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    gold_columns,code_rows,models,measures=[],[],[],[]
    files=[*sorted((root/'data/03_gold/dimensions').glob('*.parquet')),
           *sorted((root/'data/03_gold/facts').glob('*.parquet')),
           *sorted((root/'data/03_gold/marts').rglob('*.parquet'))]
    for path in files:
        table=pq.read_table(path)
        grain=GRAINS.get(path.stem)
        if grain is None and path.parent.name=='dimensions': grain=[DIM_KEYS[path.stem.removeprefix('dim_')]]
        if grain is None:
            grain=['period_start_dtm','community_area_match_status_cd','community_area_num']
            if 'code_system_version' in table.column_names:grain.append('code_system_version')
            if 'violation_cd' in table.column_names:grain.append('violation_cd')
        models.append({'table':path.stem,'path':path.relative_to(root).as_posix(),'rows':len(table),'grain':grain,
                       'kind':'dimension' if path.parent.name=='dimensions' else 'fact' if path.parent.name=='facts' else 'mart'})
        for field in table.schema:
            column=field.name
            description=DESCRIPTIONS.get(column)
            if description is None:
                if column.endswith('_count_num'):description=f'{column.removesuffix("_count_num")} 대상의 관측 건수. 해당 테이블 grain 안에서만 합산'
                elif column.endswith('_rate'):description=f'{column} 비율. 행별 비율을 합산하지 않고 관련 분자·분모의 합으로 다시 계산'
                elif column.endswith('_key'):description=f'{column} 차원 식별자. 모델 참조 규칙으로 유효성 확인'
                elif column.endswith('_cd'):description=f'{column} 범주 코드. 허용값과 의미는 Gold 코드 사전 참조'
                elif column.endswith('_dtm'):description=f'{column} 달력 날짜 date32, YYYY-MM-DD'
                else:description=f'{column} 업무 속성. 원천 또는 공용 Silver에서 계승'
            gold_columns.append({'table':path.stem,'column':column,'type':str(field.type),'nullable':table[column].null_count>0,
                                 'grain_role':'key' if column in grain else 'measure' if column.endswith(('_num','_rate','_flag')) else 'attribute',
                                 'description':description,'decision_id':'GOLD-01'})
            if column.endswith('_count_num') or column.endswith('_rate'):
                additive=additive_measure(path.stem,column)
                measures.append({'table':path.stem,'column':column,'definition':description,
                                 'additivity':'within declared grain; across MONTH/YEAR files prohibited' if additive else 'non-additive; recompute from numerator and denominator',
                                 'grain':' + '.join(grain),'decision_id':'GOLD-02'})
            if column.endswith('_cd') or column in ('code_system_version','period_grain_cd'):
                values=pc.unique(pc.drop_null(table[column])).to_pylist()
                if len(values)<=200:
                    for value in sorted(values):
                        code_rows.append({'table':path.stem,'column':column,'code':value,
                                          'meaning':CODE_LABELS.get(value,code_meaning(column,value)),
                                          'implementation_status':'applied','decision_id':'GOLD-03'})
    write_csv(root/'metadata/data_dictionary/gold_columns.csv',gold_columns)
    write_csv(root/'metadata/data_dictionary/gold_codes.csv',code_rows)
    write_csv(root/'metadata/data_dictionary/gold_measures.csv',measures)
    (root/'metadata/model_catalog').mkdir(parents=True,exist_ok=True)
    (root/'metadata/model_catalog/gold_tables.json').write_text(json.dumps(models,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return models


def code_meaning(column,value):
    if column=='violation_cd': return '해당 코드 체계의 위반 코드. dim_violation의 버전별 설명 참조'
    if column=='comparison_status_cd':
        return {'missing_license_number':'면허번호가 없어 후속 비교 불가','not_comparable_result':'기준 또는 후속 점검이 비교 가능한 판정 결과가 아님',
                'base_violation_unobserved':'기준 점검 위반 기록을 비교할 수 없음','followup_violation_unobserved':'후속 점검 위반 기록을 비교할 수 없음'}.get(value,value.replace('_',' '))
    if column=='reinspection_window_cd':
        return {'within_30_days':'1~30일 내 후속 점검','after_30_days':'30일 초과 후속 점검','right_censored':'관측 종료로 30일 전체 확인 불가',
                'no_followup':'관측된 후속 점검 없음','no_followup_within_30_days':'30일 내 관측된 후속 점검 없음'}.get(value,value.replace('_',' '))
    if column=='code_system_version':return '2018-07-01 분류 체계' if value=='2018-07-01' else '2018-07-01 이전 분류 체계'
    return value.replace('_',' ')
