"""Pre-prediction features from all five views, with strict day boundaries."""

from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from itertools import groupby

import pyarrow.parquet as pq


MIN_DAY,MAX_DAY=date(1900,1,1),date(2100,12,31)
CONTEXT_COLUMNS={'prior_facility_type_cd':('string',True),'prior_risk_level_cd':('string',True),
                 'prior_inspection_type_cd':('string',True),'prior_community_area_key':('string',True),
                 'prior_area_fail_rate':('double',True),'prior_area_decision_count_num':('int32',False),
                 'known_valid_license_count_num':('int32',True),'context_status_cd':('string',False)}


def context_rows(records,events,history_days):
    """Use latest *strictly earlier* attributes and an earlier-only area history.

    Multiple inspections on the latest prior day are ambiguous. Current-day
    attributes/locations are not treated as information available in advance.
    The observed license periods must already have been issued before the day.
    This is a recorded valid-period candidate count, not a legal status claim.
    """
    periods=defaultdict(list)
    for event in events:
        number=event['license_number_key']
        issued,start,end=(event[name] for name in ('issued_dtm','term_start_dtm','term_end_dtm'))
        if number and issued and start and end and MIN_DAY<=start<=end<=MAX_DAY:
            periods[number].append((issued,start,end))
    records=sorted(records,key=lambda r:(r['inspection_dtm'],r['inspection_key']))
    prior={}
    area_windows=defaultdict(deque)
    area_counts=defaultdict(Counter)
    result={}
    for day,group in groupby(records,key=lambda r:r['inspection_dtm']):
        daily=list(group)
        # Prequential history: outcomes from any strictly earlier day are observable.
        # A new split never permits outcomes from the current/future day.
        for row in daily:
            license_number=row['license_number_key']
            previous=prior.get(license_number) if license_number else None
            within=previous is not None and previous[0]>=day-timedelta(days=history_days)
            status='NO_PRIOR_INSPECTION'
            attributes=None
            if not license_number:
                status='MISSING_LICENSE'
            elif within:
                status='AMBIGUOUS_PRIOR_DAY' if len(previous[1])!=1 else 'OBSERVED_PRIOR_INSPECTION'
                if len(previous[1])==1:
                    attributes=previous[1][0]
            area=attributes.get('community_area_key') if attributes else None
            if area=='__unknown__': area=None
            if area:
                window=area_windows[area]
                counts=area_counts[area]
                while window and window[0][0]<day-timedelta(days=history_days):
                    _,is_fail=window.popleft()
                    counts['evaluated']-=1;counts['fail']-=is_fail
                denominator=counts['evaluated']
            else:
                denominator=0
            number_count=(sum(issued<day and start<=day<=end for issued,start,end in periods.get(license_number,()))
                          if license_number else None)
            result[row['inspection_key']]={
                'prior_facility_type_cd':attributes.get('facility_type') if attributes else None,
                'prior_risk_level_cd':attributes.get('risk_level_cd') if attributes else None,
                'prior_inspection_type_cd':attributes.get('inspection_type') if attributes else None,
                'prior_community_area_key':area,
                'prior_area_fail_rate':area_counts[area]['fail']/denominator if denominator else None,
                'prior_area_decision_count_num':denominator,
                'known_valid_license_count_num':number_count,'context_status_cd':status,
            }
        by_license=defaultdict(list)
        for row in daily:
            if row['license_number_key']: by_license[row['license_number_key']].append(row)
            area=row.get('community_area_key')
            if area and area!='__unknown__' and row['result_cd'] in ('PASS','PASS W/ CONDITIONS','FAIL'):
                is_fail=int(row['result_cd']=='FAIL')
                area_windows[area].append((day,is_fail))
                area_counts[area]['evaluated']+=1;area_counts[area]['fail']+=is_fail
        for license_number,items in by_license.items():
            prior[license_number]=(day,items)
    return result


def load(root,history_days):
    columns=['inspection_key','license_number_key','inspection_dtm','result_cd','facility_type','risk_level_cd','inspection_type']
    records=pq.read_table(root/'data/02_silver/food_inspections.parquet',columns=columns).to_pylist()
    areas={r['inspection_key']:r['community_area_key'] for r in pq.read_table(
        root/'data/03_gold/facts/05_fact_inspection_area.parquet',columns=['inspection_key','community_area_key']).to_pylist()}
    for row in records: row['community_area_key']=areas[row['inspection_key']]
    events=pq.read_table(root/'data/02_silver/business_licenses.parquet',
                         columns=['license_number_key','issued_dtm','term_start_dtm','term_end_dtm']).to_pylist()
    return context_rows(records,events,history_days)


def enrich(examples,context):
    for name,row in examples:
        yield name,{**row,**context[row['inspection_key']]}
