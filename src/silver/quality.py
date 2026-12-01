"""Shared value rules and reproducible Bronze/Silver comparisons.

Source rows are retained. A flag records each issue separately from the value
conversion, so increased null counts after invalid-key removal remain visible.
"""

from collections import defaultdict
import csv
from datetime import date
from itertools import islice
import json
from pathlib import Path
import re

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[2]
MISSING_TOKENS = {'N/A', 'NULL', 'NONE', 'NA'}
MIN_DAY, MAX_DAY = date(1900, 1, 1), date(2100, 12, 31)


def code_rows(table, column):
    with (ROOT / 'metadata/data_dictionary/shared_code_map.csv').open(encoding='utf-8-sig', newline='') as stream:
        return {row['standard_code']: row for row in csv.DictReader(stream)
                if row['dataset'] == table and row['target_column'] == column}


def aliases(table, column):
    path = ROOT / 'metadata/data_dictionary/value_aliases.csv'
    if not path.exists():
        return {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return {r['source_value']: r['standard_value'] for r in csv.DictReader(stream)
                if r['column'] == column and r['table'] in ('*', table)}


def normalize_values(table, column, values):
    """Return converted values and boolean row flags without dropping rows."""
    if column in ('violations_text','geometry'):
        return values, {}
    if pa.types.is_date32(values.type):
        invalid = pc.fill_null(pc.or_(pc.less(values, pa.scalar(MIN_DAY)), pc.greater(values, pa.scalar(MAX_DAY))), False)
        return values, {'outside_business_range': invalid}
    if column in ('latitude', 'longitude'):
        limit = 90.0 if column == 'latitude' else 180.0
        invalid = pc.fill_null(pc.or_(pc.less(values, -limit), pc.greater(values, limit)), False)
        return pc.if_else(invalid, None, values), {'outside_coordinate_range': invalid}
    if not (pa.types.is_string(values.type) or pa.types.is_large_string(values.type)):
        return values, {}
    encoded = pc.dictionary_encode(values).combine_chunks() if isinstance(values, pa.ChunkedArray) else pc.dictionary_encode(values)
    mapping = aliases(table, column)
    codes = code_rows(table, column) if column in ('application_cd', 'recorded_status_cd', 'conditional_approval_cd') else {}
    fields = ('city', 'state_cd', 'facility_type', 'inspection_type', 'application_cd', 'recorded_status_cd')
    names = ('dba_name', 'legal_name', 'aka_name')
    outputs, markers = [], defaultdict(list)
    for raw in encoded.dictionary.to_pylist():
        text = raw.strip()
        if column in fields:
            text = re.sub(r'\s+', ' ', text).upper()
        flags = {'alias_applied': False, 'placeholder_missing': False,
                 'invalid_zip': False, 'unregistered_code': False, 'review_code': False}
        if column in names and text.upper() in MISSING_TOKENS:
            text = ''
            flags['placeholder_missing'] = True
        if text in mapping:
            text = mapping[text]
            flags['alias_applied'] = True
        if column in ('zip_code', 'zip_cd') and text and not re.fullmatch(r'[0-9]{5}(?:-[0-9]{4})?', text):
            text = ''
            flags['invalid_zip'] = True
        if codes and text:
            if text not in codes:
                text = ''
                flags['unregistered_code'] = True
            else:
                flags['review_code'] = codes[text]['mapping_status'] == 'review'
        outputs.append(text or None)
        for name, flag in flags.items():
            markers[name].append(flag)
    result = pc.take(pa.array(outputs, pa.string()), encoded.indices)
    applicable=set()
    if mapping:applicable.add('alias_applied')
    if column in names:applicable.add('placeholder_missing')
    if column in ('zip_code','zip_cd'):applicable.add('invalid_zip')
    if codes:applicable.update(('unregistered_code','review_code'))
    flags = {name: pc.fill_null(pc.take(pa.array(items, pa.bool_()), encoded.indices), False)
             for name, items in markers.items() if name in applicable}
    return result, flags


def comparison(dataset, column, rule_id, denominator, before, after, action, examples):
    left, right = sum(before), sum(after)
    decision='STD-02'
    if 'ZIP' in rule_id:decision='Q-ZIP-01'
    elif 'PLACEHOLDER' in rule_id:decision='Q-TEXT-01'
    elif 'BUSINESS-RANGE' in rule_id or 'PERIOD-INVERSION' in rule_id:decision='Q-DATE-01'
    elif 'ALIAS' in rule_id:decision='Q-CITY-01' if column=='city' else 'Q-TYPE-01'
    elif 'DUPLICATE' in rule_id or 'CONFLICT' in rule_id:decision='QUALITY-01'
    elif any(word in rule_id for word in ('CODE','UNMAPPED','REVIEW')):decision='STD-06'
    dimension='consistency' if rule_id in ('Q-REPRESENTATION','Q-PERIOD-INVERSION') else 'validity'
    if 'missing' in rule_id.lower():dimension='completeness'
    if 'DUPLICATE' in rule_id or 'CONFLICT' in rule_id:dimension='uniqueness'
    return {'rule_id': rule_id, 'decision_id': decision, 'dataset': dataset, 'column': column,
            'dimension': dimension,
            'denominator': denominator, 'bronze_violations': left,
            'bronze_percent': round(left * 100 / denominator, 6) if denominator else 0.0,
            'silver_violations': right, 'silver_percent': round(right * 100 / denominator, 6) if denominator else 0.0,
            'action': action, 'examples': json.dumps(examples, ensure_ascii=False, default=str)}


def missing(values):
    if pa.types.is_string(values.type) or pa.types.is_large_string(values.type):
        return pc.fill_null(pc.equal(pc.utf8_trim_whitespace(values), ''), True).to_pylist()
    return pc.is_null(values).to_pylist()


def report(root, fields):
    """Generate rules and examples from actual shared Parquet, never stored counts."""
    rows = []
    for dataset, specs in fields.items():
        raw = pq.read_table(root / 'data/01_bronze' / f'{dataset}.parquet')
        clean = pq.read_table(root / 'data/02_silver' / f'{dataset}.parquet')
        rule_flags = {}
        for spec in specs:
            source, target = spec['source_column'], spec['target_column']
            left, right = missing(raw[source]), missing(clean[target])
            examples = list(islice(({'source_row_num': i+1, 'bronze': raw[source][i].as_py(), 'silver': clean[target][i].as_py()}
                        for i, (a,b) in enumerate(zip(left,right)) if a or b),3))
            rows.append(comparison(dataset, target, 'Q-MISSING', len(clean), left, right, 'retain_null_or_null_invalid', examples))
            if pa.types.is_string(clean[target].type) or pa.types.is_large_string(clean[target].type):
                changed=pc.fill_null(pc.not_equal(raw[source],clean[target]),False).to_pylist()
                examples=list(islice(({'source_row_num':i+1,'bronze':raw[source][i].as_py(),'silver':clean[target][i].as_py()}
                                      for i,issue in enumerate(changed) if issue),3))
                row=comparison(dataset,target,'Q-REPRESENTATION',len(clean),changed,[False]*len(clean),'normalize_representation',examples)
                row['decision_id']=spec.get('decision_id','STD-02')
                rows.append(row)
            converted, flags = normalize_values(dataset, target, clean[target])
            for rule, values in flags.items():
                # Mutation flags were recorded during build, not recomputed on already normalized values.
                flag_path = root / 'data/02_silver' / f'{dataset}_quality_flags.parquet'
                if flag_path.exists():
                    if dataset not in rule_flags:
                        rule_flags[dataset] = pq.read_table(flag_path)
                    flag_name = f'{target}__{rule}'
                    if flag_name in rule_flags[dataset].column_names:
                        values = rule_flags[dataset][flag_name]
                before = values.to_pylist()
                if not any(before) and rule not in ('outside_business_range','unregistered_code','invalid_zip','review_code'):
                    continue
                after = flags[rule].to_pylist()
                if rule in ('alias_applied','placeholder_missing','invalid_zip','unregistered_code'):
                    after = [False] * len(clean)
                examples = list(islice(({'source_row_num': i+1, 'bronze': raw[source][i].as_py(), 'silver': clean[target][i].as_py()}
                            for i, issue in enumerate(before) if issue),3))
                rows.append(comparison(dataset, target, 'Q-' + rule.upper().replace('_','-'), len(clean), before, after,
                                       'flag_and_preserve' if rule in ('outside_business_range','review_code') else 'standardize', examples))
        if dataset=='food_inspections':
            path=root/'data/02_silver/inspection_rule_flags.parquet'
            if path.exists():
                flags=pq.read_table(path)
                for rule in flags.column_names:
                    if rule=='source_row_num' or rule.startswith('missing_'):continue
                    before=flags[rule].to_pylist()
                    rows.append(comparison(dataset,'inspection_record','Q-INSPECTION-'+rule.upper().replace('_','-'),
                                           len(clean),before,before,'flag_and_preserve',
                                           [{'source_row_num':i+1} for i in list(islice((i for i,v in enumerate(before) if v),3))]))
        if dataset=='business_licenses':
            path=root/'data/02_silver/business_licenses_quality_flags.parquet'
            if path.exists():
                flags=pq.read_table(path)
                if 'period_inversion' in flags.column_names:
                    before=flags['period_inversion'].to_pylist()
                    rows.append(comparison(dataset,'term_start_dtm + term_end_dtm','Q-PERIOD-INVERSION',len(clean),
                                           before,before,'flag_and_exclude_matching_candidate',
                                           [{'source_row_num':i+1} for i in list(islice((i for i,v in enumerate(before) if v),3))]))
    folder = root / 'reports/quality'
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'quality_comparison.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    content = ['# 공용 Bronze·Silver 품질 비교', '', '분모는 해당 원천의 전체 행 수다. 결측 보존과 유효하지 않은 값의 null 전환을 구분한다. 이상 연도와 의미 미확정 코드는 플래그를 붙여 유지한다.', '',
               '| 데이터 | 컬럼 | 규칙 | 분모 | Bronze 건수·비율 | Silver 건수·비율 | 처리 |', '| --- | --- | --- | ---: | ---: | ---: | --- |']
    for r in rows:
        if r['bronze_violations'] or r['silver_violations']:
            content.append(f"| {r['dataset']} | {r['column']} | {r['rule_id']} | {r['denominator']:,} | {r['bronze_violations']:,} · {r['bronze_percent']:.4f}% | {r['silver_violations']:,} · {r['silver_percent']:.4f}% | {r['action']} |")
    (folder / 'quality_comparison.md').write_text('\n'.join(content)+'\n', encoding='utf-8')
    return rows
