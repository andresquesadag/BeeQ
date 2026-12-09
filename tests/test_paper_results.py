"""Regression checks against switching the final comparison back to original MLP."""
import json
import pickle
import numpy as np
import pandas as pd

from src.config import X10_FEATURES
from src.paper_results import ROOT, DEFAULT_OUTPUT, ORIGINAL, BALANCED


def test_final_mlp_scores_reproduce_registered_balanced_artifact():
    models=json.loads((DEFAULT_OUTPUT/'MODELS.json').read_text())
    mlp=models['mlp']
    assert mlp['variant']=='balanced_search_B'
    model=pickle.loads((ROOT/mlp['artifact']).read_bytes())
    frame=pd.read_csv(ROOT/'data/official/ExternalFinal_RDKitFixed.csv')
    expected=pd.read_csv(DEFAULT_OUTPUT/'CR8_PREDICTIONS.csv')
    expected=expected[expected.MODEL=='mlp'].set_index('ID').loc[frame.ID]
    scores=model.estimator.predict_proba(frame[list(X10_FEATURES)].to_numpy(float))[:,1]
    np.testing.assert_allclose(scores,expected.SCORE,atol=1e-14,rtol=0)
    np.testing.assert_array_equal(scores>=mlp['threshold'],expected.PRED)
    metrics=pd.read_csv(DEFAULT_OUTPUT/'EXTERNAL_METRICS.csv')
    m=metrics[(metrics.MODEL=='mlp')&(metrics.EVALUATION=='historical_holdout')].iloc[0]
    assert (m.TP,m.FP)==(13,22)
    assert abs(m.AUROC-.48206555349412494)<1e-14


def test_final_comparison_preserves_all_other_families_predictions():
    columns=['MODEL','ID','LABEL','SCORE','THRESHOLD','PRED']
    for exported,source in [('NESTED_OOF_PREDICTIONS.csv','03_NESTED_CV/NESTED_OUTER_OOF_PREDICTIONS.csv'),
                            ('HOLDOUT_PREDICTIONS.csv','05_HOLDOUT/HOLDOUT_PREDICTIONS.csv'),
                            ('CR8_PREDICTIONS.csv','06_EXTERNAL_CR8/CR8_PREDICTIONS.csv')]:
        final=pd.read_csv(DEFAULT_OUTPUT/exported)
        original=pd.read_csv(ORIGINAL/source)
        a=final[final.MODEL!='mlp'][columns].sort_values(['MODEL','ID']).reset_index(drop=True)
        b=original[original.MODEL!='mlp'][columns].sort_values(['MODEL','ID']).reset_index(drop=True)
        pd.testing.assert_frame_equal(a,b,atol=1e-14,rtol=0)
