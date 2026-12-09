"""Read-only numerical audit of the final-paper MLP claim; no model fitting."""
from pathlib import Path
import hashlib
import json
import pickle
import sys
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, average_precision_score, matthews_corrcoef

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from src.config import X10_FEATURES

OUT = Path(__file__).resolve().parent
RUN = ROOT / 'results/mlp_sensitivity/full_20261009_v2'
PAPER = ROOT / 'docs/publication/reported_paper.pdf'
if not PAPER.exists():
    PAPER = Path('C:/Users/johnn/Downloads/BeeQ (2).pdf')
pred = pd.read_csv(RUN/'EXTERNAL_PREDICTIONS.csv')
stored = pd.read_csv(RUN/'EXTERNAL_METRICS.csv')
folds = pd.read_csv(RUN/'NESTED_FOLD_METRICS.csv')
oof = pd.read_csv(RUN/'NESTED_OOF_PREDICTIONS.csv')
inner = pd.read_csv(RUN/'THRESHOLD_OOF_PREDICTIONS.csv')
selections = json.loads((RUN/'FINAL_SELECTIONS.json').read_text())

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def metrics(y, score, threshold):
    y=np.asarray(y,int); score=np.asarray(score,float)
    positive=score >= threshold
    tp=int(((y==1)&positive).sum()); fp=int(((y==0)&positive).sum())
    tn=int(((y==0)&~positive).sum()); fn=int(((y==1)&~positive).sum())
    sensitivity=tp/(tp+fn); specificity=tn/(tn+fp)
    return dict(AUROC=float(roc_auc_score(y,score)), AUPRC=float(average_precision_score(y,score)),
                BALANCED_ACCURACY=(sensitivity+specificity)/2, MCC=float(matthews_corrcoef(y,positive)),
                SENSITIVITY=sensitivity, SPECIFICITY=specificity, TP=tp,TN=tn,FP=fp,FN=fn,
                ACCURACY=(tp+tn)/len(y))

records=[]
for (model,evaluation),g in pred.groupby(['MODEL','EVALUATION']):
    assert not g.ID.duplicated().any()
    assert len(g)=={'CR8':8,'historical_holdout':181}[evaluation]
    assert g.THRESHOLD.nunique()==1
    assert np.isfinite(g.SCORE).all()
    threshold=float(g.THRESHOLD.iloc[0])
    np.testing.assert_array_equal(g.PRED,g.SCORE>=threshold)
    np.testing.assert_allclose(g.MARGIN,g.SCORE-threshold,atol=1e-15,rtol=0)
    got=metrics(g.LABEL,g.SCORE,threshold)
    reference=stored[(stored.MODEL==model)&(stored.EVALUATION==evaluation)].iloc[0]
    for key,value in got.items():
        if key in reference:
            np.testing.assert_allclose(value,reference[key],atol=1e-14,rtol=0)
    records.append(dict(MODEL=model,EVALUATION=evaluation,THRESHOLD=threshold,**got))
pd.DataFrame(records).to_csv(OUT/'RECOMPUTED_EXTERNAL_METRICS.csv',index=False)

rankings=[]; pairs=[]
for model,g in pred[pred.EVALUATION=='CR8'].groupby('MODEL'):
    g=g.sort_values('SCORE',ascending=False).copy()
    g['RANK']=np.arange(1,len(g)+1)
    rankings.append(g)
    for _,positive in g[g.LABEL==1].iterrows():
        for _,negative in g[g.LABEL==0].iterrows():
            credit=float(positive.SCORE>negative.SCORE)+0.5*float(positive.SCORE==negative.SCORE)
            pairs.append(dict(MODEL=model,TOXIC=positive['name'],NONTOXIC=negative['name'],AUROC_PAIR_CREDIT=credit))
    np.testing.assert_allclose(sum(p['AUROC_PAIR_CREDIT'] for p in pairs if p['MODEL']==model)/12,
                               roc_auc_score(g.LABEL,g.SCORE),atol=1e-15,rtol=0)
pd.concat(rankings).to_csv(OUT/'CR8_RANKS_AND_DECISIONS.csv',index=False)
pd.DataFrame(pairs).to_csv(OUT/'CR8_AUROC_PAIRS.csv',index=False)

hashes=[]
for row in pd.read_csv(RUN/'MANIFEST_SHA256.csv').itertuples(index=False):
    actual=digest(RUN/row.relative_path)
    hashes.append(dict(file=row.relative_path,match=actual==row.sha256,sha256=actual))
assert all(h['match'] for h in hashes)

rescore=[]; thresholds=[]
for selected in selections:
    model=selected['variant']
    bundle=pickle.loads((RUN/selected['artifact']).read_bytes())
    assert digest(RUN/selected['artifact'])==selected['artifact_sha256']
    for evaluation,filename in [('CR8','ExternalFinal_RDKitFixed.csv'),('historical_holdout','test_RDKitFixed.csv')]:
        frame=pd.read_csv(ROOT/'data/official'/filename)
        score=bundle.estimator.predict_proba(frame[list(X10_FEATURES)].to_numpy(float))[:,1]
        saved=pred[(pred.MODEL==model)&(pred.EVALUATION==evaluation)].set_index('ID').loc[frame.ID]
        np.testing.assert_array_equal(frame.LABEL,saved.LABEL)
        error=float(np.max(np.abs(score-saved.SCORE.to_numpy())))
        assert error<1e-12
        np.testing.assert_array_equal(score>=bundle.threshold,saved.PRED)
        rescore.append(dict(MODEL=model,EVALUATION=evaluation,MAX_SCORE_ERROR=error))
    g=inner[(inner.MODEL==model)&(inner.SCOPE=='final')]
    assert len(g)==712 and not g.ID.duplicated().any()
    score=g.SCORE.to_numpy(); y=g.LABEL.to_numpy(int)
    candidates=np.r_[np.unique(score),np.nextafter(score.max(),np.inf)]
    # Independent implementation of MCC -> BA -> |threshold| -> threshold tie-breaks.
    def key(t):
        p=score>=t
        tp=((y==1)&p).sum(); tn=((y==0)&~p).sum()
        fp=((y==0)&p).sum(); fn=((y==1)&~p).sum()
        den=float((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))**0.5
        mcc=(float(tp)*tn-float(fp)*fn)/den if den else 0.0
        ba=(tp/(tp+fn)+tn/(tn+fp))/2
        return mcc,ba,-abs(t),-t
    threshold=float(max(candidates,key=key))
    assert abs(threshold-selected['threshold'])<1e-14
    thresholds.append(dict(MODEL=model,THRESHOLD=threshold,TRAINING_OOF_ROWS=len(g)))

summary=[]
for model,g in folds.groupby('MODEL'):
    p=oof[oof.MODEL==model]
    assert len(p)==712 and not p.ID.duplicated().any()
    for fold,gf in p.groupby('OUTER_FOLD'):
        row=g[g.OUTER_FOLD==fold].iloc[0]
        for key,value in metrics(gf.LABEL,gf.SCORE,float(gf.THRESHOLD.iloc[0])).items():
            if key in row:
                np.testing.assert_allclose(value,row[key],atol=1e-14,rtol=0)
    summary.append(dict(MODEL=model,AUROC_MEAN=g.AUROC.mean(),AUROC_SD=g.AUROC.std(ddof=1),
                        AUPRC_MEAN=g.AUPRC.mean(),AUPRC_SD=g.AUPRC.std(ddof=1)))
pd.DataFrame(summary).to_csv(OUT/'RECOMPUTED_DEVELOPMENT.csv',index=False)

audit=dict(status='passed',paper=str(PAPER),paper_sha256=digest(PAPER),run=str(RUN),
           external_rows=len(pred),nested_oof_rows=len(oof),model_fits_performed=0,
           external_metric_rows_verified=len(records),outer_fold_metric_rows_verified=len(folds),
           manifest_files_verified=len(hashes),rescore=rescore,final_thresholds=thresholds,
           notes=['Saved local models were rescored, never fitted.',
                  'Numerical integrity of the local bundle does not validate undisclosed experiments or PDF figures.',
                  'The manuscript figure mismatch is a separately documented visual finding.'])
(OUT/'AUDIT.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
print(json.dumps(audit,indent=2))
