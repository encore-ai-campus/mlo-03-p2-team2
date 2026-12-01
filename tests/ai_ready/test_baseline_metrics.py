import numpy as np
from importlib import import_module


def test_metrics_handle_perfect_separation_and_ties():
    baseline=import_module('src.ai_ready.baseline')
    r=baseline.metrics(np.array([False,True,True,False]),np.array([0.1,0.9,0.8,0.2]),0.5)
    assert r['roc_auc']==1.0
    assert r['average_precision']==1.0
    assert r['precision']==r['recall']==1.0
    tied=baseline.metrics(np.array([False,True,True,False]),np.array([0.5]*4),0.5)
    assert tied['roc_auc']==0.5
    assert tied['average_precision']==0.5
