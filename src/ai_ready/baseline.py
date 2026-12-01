"""Deterministic small logistic-regression baselines using feature-role columns."""

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from .context_features import CONTEXT_COLUMNS


def metrics(labels,scores,threshold):
    labels=np.asarray(labels,dtype=np.int64)
    scores=np.asarray(scores,dtype=np.float64)
    order=np.argsort(-scores,kind='stable')
    y=labels[order];s=scores[order]
    ends=np.r_[np.flatnonzero(s[1:]!=s[:-1]),len(s)-1]
    positive=int(labels.sum());negative=len(labels)-positive
    tp=np.cumsum(y)[ends].astype(float)
    fp=(ends+1)-tp
    recall=tp/positive if positive else np.zeros_like(tp)
    precision=tp/(ends+1)
    average_precision=float(np.sum(np.diff(np.r_[0,recall])*precision)) if positive else None
    auc=float(np.trapezoid(np.r_[0,recall,1],np.r_[0,fp/negative,1])) if positive and negative else None
    predicted=scores>=threshold
    true_positive=int(np.sum(predicted & (labels==1)))
    return {'rows':len(labels),'positive':positive,'positive_rate':positive/len(labels),
            'roc_auc':auc,'average_precision':average_precision,
            'precision':true_positive/int(predicted.sum()) if predicted.sum() else 0.0,
            'recall':true_positive/positive if positive else 0.0,'threshold':threshold}


def matrix(table,columns,train):
    arrays=[]
    for column in columns:
        values=table[column]
        if pa.types.is_string(values.type) or pa.types.is_large_string(values.type):
            raw=np.array(values.to_pylist(),dtype=object)
            counts={}
            for value in raw[train]: counts[value]=counts.get(value,0)+1
            vocabulary=sorted(counts,key=lambda v:(-counts[v],str(v)))[:20]
            arrays.extend((raw==value).astype(np.float64) for value in vocabulary)
        else:
            raw=np.array([np.nan if value is None else value for value in values.to_pylist()],dtype=np.float64)
            known=raw[train][np.isfinite(raw[train])]
            median=float(np.median(known)) if len(known) else 0.0
            arrays.append((~np.isfinite(raw)).astype(np.float64))
            raw=np.where(np.isfinite(raw),raw,median)
            mean=float(raw[train].mean());std=max(float(raw[train].std()),1.0)
            arrays.append(np.clip((raw-mean)/std,-10,10))
    return np.column_stack([np.ones(len(table)),*arrays])


def fit(matrix,labels,train):
    rng=np.random.default_rng(42)
    eligible=np.flatnonzero(train)
    selected=rng.choice(eligible,min(60000,len(eligible)),replace=False)
    x=matrix[selected];y=labels[selected]
    weights=np.zeros(x.shape[1],dtype=np.float64)
    prevalence=np.clip(y.mean(),1e-6,1-1e-6)
    weights[0]=np.log(prevalence/(1-prevalence))
    for _ in range(240):
        batch=rng.choice(len(x),min(1024,len(x)),replace=False)
        xb=x[batch]
        score=1/(1+np.exp(-np.clip(xb@weights,-30,30)))
        gradient=xb.T@(score-y[batch])/len(batch)
        weights-=0.08*(gradient+0.001*np.r_[0,weights[1:]])
    return 1/(1+np.exp(-np.clip(matrix@weights,-30,30))),len(selected)


def evaluate(root,release):
    contract=json.loads((root/'metadata/feature_dictionary/inspection_training/contract.json').read_text(encoding='utf-8'))
    reports={}
    for name,spec in contract['datasets'].items():
        table=pq.read_table(release/spec['file'])
        splits=np.array(table['split_cd'].to_pylist())
        train=splits=='train'
        labels=np.array(table[spec['target']].to_pylist(),dtype=np.int64)
        features=[column for column in spec['columns'] if contract['columns'][column]['role']=='feature']
        historical=[column for column in features if column not in CONTEXT_COLUMNS]
        if not train.any() or not (splits=='validation').any() or not (splits=='test').any():
            raise ValueError('Baseline evaluation requires train, validation and test examples')
        report={'feature_columns':features,'historical_feature_columns':historical,
                'evaluation_policy':'fixed chronological split; train-only preprocessing; prequential strictly-earlier histories',
                'model':'numpy logistic regression; seed 42; 240 minibatches; at most 60000 train rows',
                'models':{}}
        for model,columns in [('constant',[]),('historical',historical),('enriched',features)]:
            if columns:
                x=matrix(table,columns,train)
                scores,fit_rows=fit(x,labels,train)
            else:
                scores=np.full(len(labels),labels[train].mean())
                fit_rows=int(train.sum())
            # A fixed threshold avoids selecting parameters on held-out test labels.
            report['models'][model]={'fit_rows':fit_rows,'train_population_rows':int(train.sum()),
                                      'feature_count':len(columns),
                                      'validation':metrics(labels[splits=='validation'],scores[splits=='validation'],0.5),
                                      'test':metrics(labels[splits=='test'],scores[splits=='test'],0.5)}
        reports[name]=report
    folder=root/'reports/ai_ready'
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'baseline_metrics.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# 학습용 2종 기준선 평가','','고정 시간 분할과 feature 역할 컬럼만 사용한다. 수치 결측 대체·스케일과 범주 사전은 train에서만 적합한다. 지역/이력 값은 매 시점보다 앞서 관측된 정답만 순차 갱신한다.','','| 과제 | 모델 | 입력 피처 수 | 학습 표본 | Test 건수 | ROC-AUC | Average precision | Precision | Recall |','| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for name,report in reports.items():
        for model,values in report['models'].items():
            r=values['test']
            lines.append(f"| {name} | {model} | {values['feature_count']} | {values['fit_rows']:,} | {r['rows']:,} | {r['roc_auc']:.4f} | {r['average_precision']:.4f} | {r['precision']:.4f} | {r['recall']:.4f} |")
    (folder/'baseline_metrics.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return reports
