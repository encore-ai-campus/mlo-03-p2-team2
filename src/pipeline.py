"""Official Origin -> Bronze -> Silver -> Gold -> AI Ready entry point."""

import argparse
from importlib import import_module
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import pyarrow.parquet as pq

from src.bronze import build as bronze
from src.silver import build as silver
from src.ingestion import snapshot
from src.gold import build_dimensions, standardize
from src.ai_ready import build_inspection_training as training


ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('metadata/source_catalog/snapshot.json')


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True,default=str)+'\n',encoding='utf-8',newline='\n')


def copy(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    copyfile(source,target)


def inspection_gold(work,inspections,flags,rows):
    common=import_module('src.domains.01_inspection.common')
    quality=import_module('src.domains.01_inspection.quality')
    gold=import_module('src.domains.01_inspection.gold')
    metadata=quality.transform(work,work,{},inspections=inspections,rule_flags=flags)
    metadata.update(gold.transform(work,work,{**metadata,'source_rows':rows}))
    write_json(work/common.REPORTS/'inspection_quality_report.json',metadata)
    return work/common.GOLD/'analysis/star_schema'


def derivatives(repo,stage,source):
    work=stage/'work'
    work.mkdir()
    inspections=stage/'data/02_silver/food_inspections.parquet'
    licenses=stage/'data/02_silver/business_licenses.parquet'
    flags=inspections.with_name('inspection_rule_flags.parquet')
    star=inspection_gold(work,inspections,flags,source['origin']['food_inspections']['rows'])
    print('02: violation parsing and reconciliation',flush=True)
    domain02=import_module('src.domains.02_violation.runner')
    domain02.run(repo,shared_bronze=stage/'data/01_bronze/food_inspections.parquet',output_root=work)
    exporter=import_module('src.domains.02_violation.export_shared_sample')
    provenance=work/'inspection_silver_manifest.json'
    write_json(provenance,{'source_sha256':source['origin']['food_inspections']['sha256'].lower(),
                          'silver_rows':source['origin']['food_inspections']['rows'],
                          'artifacts':{inspections.name:snapshot.sha256(inspections)}})
    shared=work/'data/02_silver/02_violation/shared'
    exporter.export_sample(work,repo,shared,inspection_path=inspections,inspection_manifest=provenance)
    print('03: repeat-violation and reinspection facts',flush=True)
    mart=import_module('src.domains.03_repeat_inspection.build_inspection_marts')
    mart.build(inspections,work/'data/02_silver/03_repeat_inspection',work/'data/03_gold/03_repeat_inspection',
               work/'reports/03_repeat_inspection',domain02_root=work,inspection_manifest=provenance)
    print('04: license period candidates',flush=True)
    modeling=import_module('src.domains.04_license.modeling')
    modeling.build_gold_from_silver(licenses,inspections,work/'data/03_gold')
    print('05: inspection-level spatial assignment and period rollups',flush=True)
    region=import_module('src.domains.05_geospatial.geographic_shared')
    region.run(inspections,stage/'data/02_silver/community_areas.parquet',flags,shared,work/'data',
               source['origin']['food_inspections']['sha256'].lower(),source['origin']['community_areas']['sha256'].lower())
    regional=list((work/'data/03_gold/05_geospatial').glob('*/*/manifest.json'))
    regional_silver=list((work/'data/02_silver/05_geospatial').glob('*/*/manifest.json'))
    if len(regional)!=1 or len(regional_silver)!=1:
        raise ValueError('Current run must explicitly identify one regional release')
    build_dimensions.build(work/'data/03_gold',star,regional[0].parent,work/'data/03_gold')
    print('Publishing canonical Gold keys, dimensions and split monthly/yearly marts',flush=True)
    changes=standardize.build(work,stage,regional_silver[0].parent)
    for path in (work/'data/02_silver/02_violation').rglob('*.parquet'):
        if path.name in ('02_inspection_violations.parquet','02_inspection_violations_accepted.parquet'):
            continue
        table=pq.read_table(path)
        table=standardize.rename(table,{**standardize.RENAMES,'parsing_status':'parsing_status_cd','rejection_reason':'rejection_reason_cd',
                                           'violation_observation_status':'violation_observation_status_cd'})
        # 05 handoff exports are internal computations, not additional public interfaces.
        if 'shared' not in path.relative_to(work).parts:
            standardize.write(table,stage/path.relative_to(work))
    history=work/'data/02_silver/03_repeat_inspection/03_inspection_history.parquet'
    standardize.write(standardize.rename(pq.read_table(history),standardize.RENAMES),stage/'data/02_silver/03_repeat_inspection'/history.name)
    for name in ('inspection_community_areas.parquet','inspection_geography.parquet'):
        table=standardize.rename(pq.read_table(regional_silver[0].parent/name),standardize.RENAMES)
        standardize.write(table,stage/'data/02_silver/05_geospatial'/name)
    # Canonical analysis mart is the detailed violation fact; no duplicate copy is published.
    for path in (work/'data/03_gold/01_inspection/analysis').glob('*.csv'):
        import pandas as pd
        destination=stage/'data/03_gold/marts/01_inspection'/path.name
        destination.parent.mkdir(parents=True,exist_ok=True)
        pd.read_csv(path).rename(columns=standardize.RENAMES).to_csv(destination,index=False,lineterminator='\n')
    reconciliation=json.loads((work/exporter.REPORT_RELATIVE).read_text(encoding='utf-8'))
    # Keep the original rule counts, replace artifact paths and schemas with this publication's ones.
    report={k:reconciliation[k] for k in ('status','origin_sha256','counts','issues','quarantine_reasons') if k in reconciliation}
    for key,relative in [('source_bronze','data/01_bronze/food_inspections.parquet'),
                         ('accepted_file','data/03_gold/facts/02_fact_inspection_violation.parquet'),
                         ('quarantine_file','data/02_silver/02_violation/02_inspection_violations_quarantine.parquet')]:
        report[key]=relative;report[key+'_sha256']=snapshot.sha256(stage/relative)
    write_json(stage/'reports/quality/violations_reconciliation.json',report)
    copy(work/'reports/01_inspection/inspection_quality_report.json',stage/'reports/quality/inspection_quality_report.json')
    return changes


def code_digests(repo):
    files=[*sorted((repo/'src').rglob('*.py')),
           *(repo/'metadata/data_dictionary'/name for name in ('shared_silver_columns.csv','shared_code_map.csv','value_aliases.csv')),
           repo/SOURCE,repo/training.CONTRACT,repo/'metadata/lineage/baseline_3dda023.json',
           repo/'metadata/data_dictionary/05_geospatial/column_contract.json',
           repo/'metadata/feature_dictionary/05_geospatial/semantic_contract.json',repo/'requirements.txt']
    return {p.relative_to(repo).as_posix():snapshot.text_sha256(p) for p in files if p.is_file()}


def verify(root,repo=ROOT):
    result=snapshot.verify(root)
    from src.ingestion import restore_origin
    restore_origin.run(repo/'data/00_origin',bronze.CATALOG,False)
    from src.silver.shared_dictionary import load_shared_columns,verify_schema
    for name,fields in load_shared_columns(repo).items():
        verify_schema(root/'data/02_silver'/f'{name}.parquet',fields)
    from src.gold.validate import validate
    validate(root)
    for relative,digest in result.get('pipeline_code_sha256',{}).items():
        if snapshot.text_sha256(repo/relative)!=digest:
            raise ValueError(f'Pipeline code changed since build: {relative}')
    training.build(root,verify_only=True)
    print(f'PASS: {len(result["artifacts"])} current artifacts, schemas, keys, measures and training release',flush=True)
    return result


def build(repo,output):
    if output.exists():
        raise FileExistsError(f'Use --verify or a new output directory: {output}')
    source=json.loads((repo/SOURCE).read_text(encoding='utf-8'))
    digests=code_digests(repo)
    output.parent.mkdir(parents=True,exist_ok=True)
    with snapshot.build_directory(output.parent) as temporary:
        stage=Path(temporary)/'current'
        stage.mkdir()
        for path in (repo/'metadata').rglob('*'):
            if path.is_file(): copy(path,stage/path.relative_to(repo))
        bronze.build(repo/'data/00_origin',stage,source)
        silver.build(stage)
        derivatives(repo,stage,source)
        from src.gold.validate import validate
        write_json(stage/'reports/quality/model_validation.json',validate(stage))
        from src.profiling.current import generate
        generate(stage)
        snapshot.canonicalize_text(stage)
        snapshot.record(stage,source)
        release=training.build(stage)
        transformation_examples(stage,release)
        from src.ai_ready.baseline import evaluate
        evaluate(stage,release)
        write_json(stage/'reports/quality/baseline_changes.json',baseline_comparison(repo,stage,release))
        snapshot.canonicalize_text(stage)
        result=snapshot.record(stage,source)
        result.update(pipeline_code_sha256=digests,training_release=release.relative_to(stage).as_posix())
        write_json(stage/snapshot.MANIFEST,result)
        snapshot.split_large_files(stage)
        verify(stage,repo)
        if code_digests(repo)!=digests:
            raise ValueError('Pipeline code or contracts changed during the run')
        stage.rename(output)
    return output



def transformation_examples(stage,release):
    import pyarrow as pa
    import pyarrow.compute as pc
    table=pq.read_table(release/'01_preinspection_failure.parquet')
    chosen=[]
    for row in table.to_pylist():
        if row['context_status_cd']=='OBSERVED_PRIOR_INSPECTION' and row['label_fail_flag']:
            chosen.append(row)
            if len(chosen)==2:break
    keys=pa.array([row['inspection_key'] for row in chosen])
    layers={
        'bronze':(stage/'data/01_bronze/food_inspections.parquet','Inspection ID'),
        'silver':(stage/'data/02_silver/food_inspections.parquet','inspection_key'),
        'gold':(stage/'data/03_gold/facts/01_fact_inspection.parquet','inspection_key'),
        'license_match':(stage/'data/03_gold/facts/04_fact_inspection_license_match.parquet','inspection_key'),
    }
    examples=[]
    selections={}
    for name,(path,key) in layers.items():
        data=pq.read_table(path)
        selections[name]={row[key]:row for row in data.filter(pc.is_in(data[key],value_set=keys)).to_pylist()}
    for row in chosen:
        key=row['inspection_key']
        examples.append({'inspection_key':key,**{name:data[key] for name,data in selections.items()},'ai_ready':row})
    write_json(stage/'reports/quality/transformation_examples.json',examples)


def baseline_comparison(repo,stage,release):
    receipt=json.loads((stage/'metadata/lineage/baseline_3dda023.json').read_text(encoding='utf-8'))
    comparisons={}
    for spec in training.read_json(stage/training.CONTRACT)['datasets'].values():
        entry=receipt['training'][spec['file']]
        path=release/spec['file']
        schema=pq.read_schema(path)
        if ([str(schema.field(name).type) for name in entry['columns']]!=entry['types']
                or pq.read_metadata(path).num_rows!=entry['rows']
                or snapshot.ordered_values_sha256(path,entry['columns'])!=entry['ordered_values_sha256']):
            raise ValueError(f'Existing training keys, history or labels changed: {spec["file"]}')
        comparisons[spec['file']]={'rows':entry['rows'],'old_columns':len(entry['columns']),
                                  'new_columns':len(schema),'existing_columns_values_equal':True,
                                  'ordered_values_sha256':entry['ordered_values_sha256']}
    return {'status':'PASS','baseline_commit':receipt['baseline_commit'],'training':comparisons,
            'old_dimensions':9,'old_facts':9,'new_dimensions':9,'new_facts':7,
            'reason':'Three mixed-grain regional aggregates become six marts and one inspection-level regional fact.'}


def publish(run,repo):
    verify(run,repo)
    manifest=json.loads((run/snapshot.MANIFEST).read_text(encoding='utf-8'))
    paths=set()
    for relative,entry in manifest['artifacts'].items():
        paths.update(entry.get('parts') or [relative])
    paths.add(snapshot.MANIFEST.as_posix())
    for relative in sorted(paths): copy(run/relative,repo/relative)
    exclusions=['/'+name for name,entry in manifest['artifacts'].items() if entry.get('parts')]
    with (repo/'.gitignore').open('a',encoding='utf-8',newline='\n') as stream:
        stream.write('\n# Current restored large files, published as verified parts\n'+'\n'.join(exclusions)+'\n')
    print(f'Published {len(paths)} current files; split artifacts restore through the snapshot manifest',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'reports/runs/current')
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--publish',action='store_true',help='Publish verified results to current repository paths')
    parser.add_argument('--published',action='store_true',help='Verify the published repository snapshot')
    args=parser.parse_args()
    if args.published:
        verify(ROOT)
    elif args.verify:
        verify(args.output.resolve())
    else:
        build(ROOT,args.output.resolve())
    if args.publish: publish(args.output.resolve(),ROOT)


if __name__=='__main__':
    main()
