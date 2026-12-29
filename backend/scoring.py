"""Exact interventional Shapley values on eight original fields, in probability units."""
from pathlib import Path
from math import comb
import json, joblib
import pandas as pd
import numpy as np
from .features import RAW, features

HERE=Path(__file__).resolve().parent
meta=json.loads((HERE/'meta.json').read_text())
model=joblib.load(HERE/'model.joblib')
reference=pd.DataFrame(json.loads((HERE/'reference.json').read_text()))[RAW]
n=len(RAW)
# Row S holds one subset of raw fields. Each column is either present or masked.
subsets=np.arange(2**n)
mask=(subsets[:,None] & (1<<np.arange(n)))!=0
weights=np.array([1/(n*comb(n-1,int(size))) if size<n else 0 for size in mask.sum(axis=1)])

def assess(data):
    # Marginalise a missing feature over the same 32 training vectors. Category
    # indicators stay together because the replacement precedes one-hot encoding.
    hybrids={}
    for j,name in enumerate(RAW):
        values=reference[name].to_numpy()
        hybrids[name]=np.where(mask[:,j,None],data[name],values[None,:]).ravel()
    scores=model.predict_proba(features(pd.DataFrame(hybrids))).astype(float)
    scores=scores.reshape(len(mask),len(reference),-1).mean(axis=1)
    pred=scores[-1]
    i=int(pred.argmax())
    v=scores[:,i]
    effects={}
    for j,name in enumerate(RAW):
        absent=subsets[~mask[:,j]]
        effects[name]=float(weights[absent] @ (v[absent+(1<<j)]-v[absent]))
    if not np.isclose(v[0]+sum(effects.values()),pred[i],atol=1e-6):
        raise ValueError('Explanation did not reconcile')
    unusual=[k for k,(low,high) in meta['ranges'].items() if not low<=data[k]<=high]
    return dict(predicted_class=meta['labels'][i],scores=dict(zip(meta['labels'],pred.tolist())),
                base=float(v[0]),shap=dict(sorted(effects.items(),key=lambda a:-abs(a[1]))),
                model=meta['model'],outside_sample_range=bool(unusual),unusual_fields=unusual)
