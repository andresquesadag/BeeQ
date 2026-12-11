import numpy as np
import pytest
import json
import shutil
import pandas as pd
from pathlib import Path
from sklearn.metrics import balanced_accuracy_score,matthews_corrcoef
from src.parametrized_audit import threshold_reference,median_reference,audit_condition,sha,ROOT


def test_independent_sorted_threshold_matches_exhaustive_score_group_search():
    # Ties, negative scores and uneven classes exercise the four tie priorities.
    y=np.array([0,1,0,0,1,0,1]);score=np.array([-.3,-.3,.1,.1,.1,.7,.9])
    candidates=np.r_[np.unique(score),np.nextafter(score.max(),np.inf)]
    expected=max(candidates,key=lambda t:(matthews_corrcoef(y,score>=t),
                 balanced_accuracy_score(y,score>=t),-abs(t),-t))
    assert threshold_reference(y,score)==expected


def test_independent_median_handles_majority_duplicates_and_uniform_rescaling():
    x=np.array([[0.],[0.],[0.],[0.],[1.]])
    gamma,ties,fallback=median_reference(x)
    assert gamma==1 and ties==.6 and fallback
    g2,t2,f2=median_reference(x*3)
    assert g2==pytest.approx(gamma/9) and t2==ties and f2
    with pytest.raises(AssertionError):median_reference(np.zeros((5,2)))


def test_semantic_audit_rejects_nonlocal_scaler_even_with_recomputed_hashes(tmp_path):
    source=ROOT/'results/parametrized_validation_20261210_full/conditions/iqp_zz__original_d01'
    case=tmp_path/'condition';shutil.copytree(source,case)
    records=pd.read_csv(case/'PREPROCESSING_AUDIT.csv')
    values=json.loads(records.loc[0,'SCALER_MEAN']);values[0]+=1.
    records.loc[0,'SCALER_MEAN']=json.dumps(values)
    records.to_csv(case/'PREPROCESSING_AUDIT.csv',index=False)
    freeze=json.loads((case/'DEVELOPMENT_FREEZE.json').read_text())
    freeze['hashes']['PREPROCESSING_AUDIT.csv']=sha(case/'PREPROCESSING_AUDIT.csv')
    (case/'DEVELOPMENT_FREEZE.json').write_text(json.dumps(freeze))
    manifest=pd.read_csv(case/'MANIFEST_SHA256.csv')
    for i,row in manifest.iterrows():
        manifest.loc[i,'sha256']=sha(case/row['file'])
        manifest.loc[i,'bytes']=(case/row['file']).stat().st_size
    manifest.to_csv(case/'MANIFEST_SHA256.csv',index=False)
    train=pd.read_csv(ROOT/'data/official/train_RDKitFixed.csv')
    with pytest.raises(AssertionError):audit_condition(case,train,{},deep_width=False)
