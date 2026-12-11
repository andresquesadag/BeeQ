"""Retrospective IQP-ZZ ordering/subset hypotheses on frozen BeeQ partitions.

The slide ranking was observed on all Development: this is a predefined
exploratory comparison, NOT unbiased nested feature selection.
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import pickle
import platform
import time
import warnings

import numpy as np
import pandas as pd
import sklearn
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import roc_auc_score,balanced_accuracy_score,matthews_corrcoef,confusion_matrix
from threadpoolctl import threadpool_limits

from .config import X10_FEATURES
from .final_nested_campaign import (SEED, QUANTUM_CONFIG, EXPECTED_HASHES,
    frozen_outer_splits,inner_splits,classification_metrics,prediction_rows,select_threshold)
from .quantum_experiment import _kernel_candidates,_kernel_matrices
from .kernels import centered_kernel_alignment,effective_rank
from .model_artifacts import FrozenKernel

ROOT=Path(__file__).resolve().parents[1]
REFERENCE=ROOT/'results/campaigns/BEEQ_FINAL_NESTED_STRUCT_IMPL_20260827T144143Z'
MODEL='quantum_iqp_zz_linear'
RANKED_FEATURES=('n_OP','MolLogP','NumHDonors','NumRotatableBonds','TPSA_SP',
 'sasa002_frac_polar_hetero_only','NumAromaticRings','MolWt','nHalogen','LiPHEX_prediction')
VARIANTS={'original10':tuple(X10_FEATURES),'reordered10':RANKED_FEATURES,'ranked6':RANKED_FEATURES[:6]}

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8',newline='\n')
def threshold(y,score):
    # Same exhaustive candidates/tie rule, avoiding recomputing AUROC at each candidate.
    candidates=np.r_[np.unique(score),np.nextafter(score.max(),np.inf)]
    pred=score[None,:]>=candidates[:,None]; positive=y==1; negative=~positive
    tp=(pred&positive).sum(1).astype(float); fp=(pred&negative).sum(1).astype(float)
    fn=positive.sum()-tp; tn=negative.sum()-fp
    den=np.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))
    mcc=np.divide(tp*tn-fp*fn,den,out=np.zeros_like(tp),where=den!=0)
    ba=(tp/(tp+fn)+tn/(tn+fp))/2
    index=min(range(len(candidates)),key=lambda i:(-mcc[i],-ba[i],abs(candidates[i]),candidates[i]))
    return float(candidates[index])

class Runner:
    def __init__(self,out):
        self.out=out; self.fits=[]; self.preprocessing=[]; self.qc=[]; self.members=[]
        self.candidates=[]; self.threshold_rows=[]; self.warnings=[]; self.context={}
    def split_record(self,frame,tr,va,variant,scope,fold):
        a,b=frame.iloc[tr],frame.iloc[va]
        assert not(set(a.ID)&set(b.ID))
        assert not(set(a.BUTINA_CLUSTER_ID)&set(b.BUTINA_CLUSTER_ID))
        for role,f in [('train',a),('validation',b)]:
            self.members.extend(dict(VARIANT=variant,SCOPE=scope,FOLD=str(fold),ROLE=role,ID=int(r.ID),
                BUTINA_CLUSTER_ID=int(r.BUTINA_CLUSTER_ID),LABEL=int(r.LABEL)) for r in f.itertuples())
    def scale(self,frame,tr,va,features,variant,scope,fold):
        self.split_record(frame,tr,va,variant,scope,fold)
        x=frame[list(features)].to_numpy(float); scaler=StandardScaler().fit(x[tr])
        assert np.isfinite(scaler.mean_).all()
        self.preprocessing.append(dict(VARIANT=variant,SCOPE=scope,FOLD=str(fold),
          FEATURES=json.dumps(features),TRAIN_IDS=json.dumps(frame.iloc[tr].ID.astype(int).tolist()),
          VALIDATION_IDS=json.dumps(frame.iloc[va].ID.astype(int).tolist()),
          SCALER_MEAN=json.dumps(scaler.mean_.tolist()),SCALER_SCALE=json.dumps(scaler.scale_.tolist())))
        return scaler,scaler.transform(x[tr]),scaler.transform(x[va])
    def matrices(self,params,x,v,variant,scope,fold):
        a,b=_kernel_matrices(MODEL,{k:v for k,v in params.items() if k!='C'},x,v)
        eigen=np.linalg.eigvalsh((a+a.T)/2)
        row=dict(VARIANT=variant,SCOPE=scope,FOLD=str(fold),PARAMS=json.dumps(params),N=len(a),
                 SYMMETRY_ERROR=float(abs(a-a.T).max()),DIAGONAL_ERROR=float(abs(np.diag(a)-1).max()),MIN_EIGENVALUE=float(eigen.min()))
        row['PASS']=bool(row['SYMMETRY_ERROR']<1e-10 and row['DIAGONAL_ERROR']<1e-10 and row['MIN_EIGENVALUE']>=-1e-8)
        assert row['PASS']; self.qc.append(row)
        return a,b
    def fit(self,k,y,params,variant,scope,fold):
        classifier=SVC(C=float(params['C']),kernel='precomputed',class_weight='balanced',random_state=SEED)
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always'); classifier.fit(k,y)
        self.fits.append(dict(VARIANT=variant,SCOPE=scope,FOLD=str(fold),N=len(y),NEGATIVE=int((y==0).sum()),
          POSITIVE=int((y==1).sum()),PARAMS=json.dumps(params),FIT_STATUS=int(classifier.fit_status_),WARNINGS=len(captured)))
        self.warnings.extend(str(w.message) for w in captured)
        assert classifier.fit_status_==0
        return classifier
    def search(self,frame,splits,features,variant,scope):
        candidates=_kernel_candidates(MODEL,QUANTUM_CONFIG); scores={(i,float(c)):[] for i in range(len(candidates)) for c in QUANTUM_CONFIG['c_values']}
        y=frame.LABEL.to_numpy(int)
        for f,(tr,va) in enumerate(splits,1):
            _,x,v=self.scale(frame,tr,va,features,variant,scope,f)
            for i,p in enumerate(candidates):
                k,kv=self.matrices(p,x,v,variant,scope,f)
                for c in QUANTUM_CONFIG['c_values']:
                    clf=self.fit(k,y[tr],{'C':float(c),**p},variant,scope,f)
                    auc=float(roc_auc_score(y[va],clf.decision_function(kv)))
                    scores[(i,float(c))].append(auc)
        ranked=sorted(((float(np.mean(v)),float(np.std(v,ddof=1)),i,c) for (i,c),v in scores.items()),key=lambda x:(-x[0],x[2],x[3]))
        for mean,sd,i,c in ranked:
            self.candidates.append(dict(VARIANT=variant,SCOPE=scope,CANDIDATE=i,C=c,PARAMS=json.dumps(candidates[i]),AUROC_MEAN=mean,AUROC_SD=sd))
        mean,sd,i,c=ranked[0]
        return {'C':c,**candidates[i]},mean,sd
    def oof(self,frame,splits,features,params,variant,scope):
        scores=np.full(len(frame),np.nan); y=frame.LABEL.to_numpy(int)
        for f,(tr,va) in enumerate(splits,1):
            _,x,v=self.scale(frame,tr,va,features,variant,scope,f)
            k,kv=self.matrices(params,x,v,variant,scope,f)
            scores[va]=self.fit(k,y[tr],params,variant,scope,f).decision_function(kv)
        assert np.isfinite(scores).all()
        t=threshold(y,scores)
        self.threshold_rows.extend(dict(SCOPE=scope,**r) for r in prediction_rows(frame,variant,scope,scores,t))
        return t,scores
    def final_fit(self,frame,features,params,t,variant,scope):
        x=frame[list(features)].to_numpy(float)
        # Historical outer x_train uses advanced indexing (C contiguous), while
        # the final full-Development table is Fortran contiguous. Preserve this
        # floating-point reduction order for the original SVC reproduction.
        if scope.startswith('outer_'): x=np.ascontiguousarray(x)
        scaler=StandardScaler().fit(x)
        self.preprocessing.append(dict(VARIANT=variant,SCOPE=scope,FOLD='all',FEATURES=json.dumps(features),
          TRAIN_IDS=json.dumps(frame.ID.astype(int).tolist()),VALIDATION_IDS='[]',
          SCALER_MEAN=json.dumps(scaler.mean_.tolist()),SCALER_SCALE=json.dumps(scaler.scale_.tolist())))
        z=scaler.transform(x); k,_=self.matrices(params,z,None,variant,scope,'all')
        clf=self.fit(k,frame.LABEL.to_numpy(int),params,variant,scope,'all')
        return FrozenKernel(scaler,clf,z,params,t),k
    def flush(self):
        for name,rows in [('FIT_AUDIT',self.fits),('PREPROCESSING_AUDIT',self.preprocessing),('KERNEL_QC',self.qc),
          ('SPLIT_MEMBERSHIP',self.members),('HPO_CANDIDATES',self.candidates),('THRESHOLD_OOF_PREDICTIONS',self.threshold_rows)]:
            pd.DataFrame(rows).to_csv(self.out/(name+'.csv'),index=False,lineterminator='\n')

def run(out,smoke=False):
    out=Path(out); out.mkdir(parents=True,exist_ok=False); start=time.time()
    train=pd.read_csv(ROOT/'data/official/train_RDKitFixed.csv')
    assert len(train)==712
    assert sha(ROOT/'data/official/train_RDKitFixed.csv')==EXPECTED_HASHES['train_RDKitFixed.csv']
    config=dict(variants=VARIANTS,seed=SEED,search=QUANTUM_CONFIG,retrospective=True,
      feature_selection_nested=False,ranking_source='Final presentation slide 15, full-Development descriptive univariate AUROC',
      note='Fixed exploratory order/subset; full-Development-informed hypotheses, not unbiased nested feature selection.',
      python=platform.python_version(),numpy=np.__version__,sklearn=sklearn.__version__,smoke=smoke)
    config['adjacent_edges']={v:list(zip(features[:-1],features[1:])) for v,features in VARIANTS.items()}
    config['input_hashes']={name:sha(ROOT/'data/official'/name) for name in EXPECTED_HASHES}
    assert config['input_hashes']==EXPECTED_HASHES
    config['source_hashes']={name:sha(ROOT/name) for name in ['src/iqp_exploration.py','src/final_nested_campaign.py',
      'src/quantum_experiment.py','src/quantum_feature_maps.py','src/kernels.py','src/config.py']}
    config['baseline_tolerance']=1e-10
    config['statevector_dimension']={v:2**len(features) for v,features in VARIANTS.items()}
    dump(out/'CONFIG.json',config); dump(out/'STATUS.json',{'status':'running'})
    runner=Runner(out); rows=[]; outerpred=[]; finals=[]; bundles={}; grams={}; reproduction=[]
    reference_oof=pd.read_csv(REFERENCE/'03_NESTED_CV/NESTED_OUTER_OOF_PREDICTIONS.csv')
    reference_params=pd.read_csv(REFERENCE/'03_NESTED_CV/SELECTED_PARAMS_PER_OUTER_FOLD.csv')
    orig_final=pickle.loads((REFERENCE/'04_FINAL_SELECTION/model_artifacts/quantum_iqp_zz_linear.pkl').read_bytes())
    outer=frozen_outer_splits(train)
    for variant,features in VARIANTS.items():
        for f,(tr,va) in enumerate(outer,1):
            if smoke and f>1: break
            frame=train.iloc[tr].reset_index(drop=True); valid=train.iloc[va]
            runner.split_record(train,tr,va,variant,'outer',f)
            splits=inner_splits(train,tr,f)
            params,mean,sd=runner.search(frame,splits,features,variant,f'outer_{f}_hpo')
            t,_=runner.oof(frame,splits,features,params,variant,f'outer_{f}_threshold')
            bundle,_=runner.final_fit(frame,features,params,t,variant,f'outer_{f}_fit')
            x=bundle.scaler.transform(valid[list(features)].to_numpy(float))
            _,kv=_kernel_matrices(MODEL,{k:v for k,v in params.items() if k!='C'},bundle.train_scaled,x)
            score=bundle.classifier.decision_function(kv)
            metrics=classification_metrics(valid.LABEL.to_numpy(int),score,t)
            rows.append(dict(MODEL=variant,OUTER_FOLD=f,N_TRAIN=len(frame),N_VALIDATION=len(valid),
                INNER_AUROC_MEAN=mean,INNER_AUROC_SD=sd,THRESHOLD=t,PARAMS=json.dumps(params),**{k.upper():v for k,v in metrics.items()}))
            outerpred.extend(prediction_rows(valid,variant,f,score,t))
            if variant=='original10':
                rp=reference_params[(reference_params.MODEL==MODEL)&(reference_params.OUTER_FOLD==f)].iloc[0]
                assert params==json.loads(rp.BEST_PARAMS)
                expected=reference_oof[(reference_oof.MODEL==MODEL)&(reference_oof.OUTER_FOLD==f)].set_index('ID').loc[valid.ID]
                err=float(abs(expected.SCORE.to_numpy()-score).max())
                if not (err<1e-10 and abs(t-float(rp.THRESHOLD))<1e-10):
                    dump(out/'REPRODUCTION_FAILURE.json',dict(error=err,threshold=t,reference_threshold=float(rp.THRESHOLD),params=params))
                    raise RuntimeError(f'Original reproduction mismatch: score {err}, threshold {t} vs {rp.THRESHOLD}')
                reproduction.append(dict(scope=f'outer_{f}',max_score_error=err,threshold_error=abs(t-float(rp.THRESHOLD))))
            runner.flush(); pd.DataFrame(rows).to_csv(out/'NESTED_FOLD_METRICS.csv',index=False,lineterminator='\n')
            print(f'{variant} outer {f}: ROC {metrics["auroc"]:.6f}, AP {metrics["auprc"]:.6f}, elapsed {time.time()-start:.1f}s',flush=True)
        if not smoke:
            params,mean,sd=runner.search(train,outer,features,variant,'final_hpo')
            t,_=runner.oof(train,outer,features,params,variant,'final_threshold')
            bundle,gram=runner.final_fit(train,features,params,t,variant,'final_fit')
            bundles[variant]=bundle; grams[variant]=gram
            artifact=out/(variant+'.pkl'); artifact.write_bytes(pickle.dumps(bundle,protocol=pickle.HIGHEST_PROTOCOL))
            np.save(out/(variant+'_GRAM.npy'),gram)
            finals.append(dict(MODEL=variant,FEATURES=list(features),PARAMS=params,THRESHOLD=t,INNER_AUROC_MEAN=mean,INNER_AUROC_SD=sd,ARTIFACT=artifact.name,SHA256=sha(artifact)))
            if variant=='original10':
                assert params==orig_final.params
                assert abs(t-orig_final.threshold)<1e-10
            print(f'{variant} final frozen, elapsed {time.time()-start:.1f}s',flush=True)
    runner.flush(); pd.DataFrame(outerpred).to_csv(out/'NESTED_OOF_PREDICTIONS.csv',index=False,lineterminator='\n')
    dump(out/'FINAL_SELECTIONS.json',finals); dump(out/'ORIGINAL_REPRODUCTION.json',reproduction)
    if smoke:
        dump(out/'STATUS.json',{'status':'smoke_complete','elapsed_seconds':time.time()-start,'fits':len(runner.fits)})
        return
    for variant in VARIANTS:
        p=pd.DataFrame(outerpred); p=p[p.MODEL==variant]
        assert len(p)==712 and p.ID.nunique()==712
    freeze={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='STATUS.json'}
    dump(out/'DEVELOPMENT_FREEZE.json',{'retrospective':True,'external_labels_used_in_current_selection':False,
       'utc':datetime.now(timezone.utc).isoformat(),'hashes':freeze})
    extrows=[]; extpred=[]; repeat=[]
    for evaluation,filename in [('historical_holdout','test_RDKitFixed.csv'),('CR8','ExternalFinal_RDKitFixed.csv')]:
        path=ROOT/'data/official'/filename; assert sha(path)==EXPECTED_HASHES[filename]
        frame=pd.read_csv(path)
        if evaluation=='historical_holdout': assert not(set(frame.BUTINA_CLUSTER_ID)&set(train.BUTINA_CLUSTER_ID))
        for variant,features in VARIANTS.items():
            bundle=pickle.loads((out/(variant+'.pkl')).read_bytes())
            _,kv=_kernel_matrices(MODEL,{k:v for k,v in bundle.params.items() if k!='C'},bundle.train_scaled,bundle.scaler.transform(frame[list(features)].to_numpy(float)))
            scores=bundle.classifier.decision_function(kv)
            metrics=classification_metrics(frame.LABEL.to_numpy(int),scores,bundle.threshold)
            extrows.append(dict(MODEL=variant,EVALUATION=evaluation,THRESHOLD=bundle.threshold,**{k.upper():v for k,v in metrics.items()}))
            extpred.extend(dict(EVALUATION=evaluation,**r) for r in prediction_rows(frame,variant,evaluation,scores,bundle.threshold))
            # Deterministic repeat from a newly deserialized artifact, no training shortcut claimed.
            b2=pickle.loads((out/(variant+'.pkl')).read_bytes())
            np.testing.assert_array_equal(scores,b2.classifier.decision_function(kv))
            repeat.append(dict(MODEL=variant,SCOPE=evaluation,RELOAD_SCORE_MAX_ERROR=0.0))
            if variant=='original10':
                folder,name=('05_HOLDOUT','HOLDOUT') if evaluation=='historical_holdout' else ('06_EXTERNAL_CR8','CR8')
                old=pd.read_csv(REFERENCE/folder/(name+'_PREDICTIONS.csv'))
                expected=old[old.MODEL==MODEL].set_index('ID').loc[frame.ID]
                error=float(abs(scores-expected.SCORE.to_numpy()).max()); assert error<1e-10
                reproduction.append(dict(scope=evaluation,max_score_error=error))
    geometry=[]
    for a,ka in grams.items():
        for b,kb in grams.items():
            geometry.append(dict(LEFT=a,RIGHT=b,CKA=centered_kernel_alignment(ka,kb),MAX_ABS_DIFFERENCE=float(abs(ka-kb).max()),FROBENIUS_DIFFERENCE=float(np.linalg.norm(ka-kb)),LEFT_EFFECTIVE_RANK=effective_rank(ka),RIGHT_EFFECTIVE_RANK=effective_rank(kb)))
    pd.DataFrame(extrows).to_csv(out/'EXTERNAL_METRICS.csv',index=False,lineterminator='\n')
    pd.DataFrame(extpred).to_csv(out/'EXTERNAL_PREDICTIONS.csv',index=False,lineterminator='\n')
    pd.DataFrame(geometry).to_csv(out/'KERNEL_GEOMETRY.csv',index=False,lineterminator='\n')
    dump(out/'POSTFREEZE_ORIGINAL_REPRODUCTION.json',reproduction); dump(out/'RELOAD_REPRODUCIBILITY.json',repeat)
    metrics=pd.DataFrame(rows); summaries=[]
    for variant in VARIANTS:
        f=metrics[metrics.MODEL==variant]; p=pd.DataFrame(outerpred); p=p[p.MODEL==variant]
        y=p.LABEL.to_numpy(int); pred=p.PRED.to_numpy(int); tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
        summaries.append(dict(MODEL=variant,AUROC_MEAN=f.AUROC.mean(),AUROC_SD=f.AUROC.std(ddof=1),AUPRC_MEAN=f.AUPRC.mean(),AUPRC_SD=f.AUPRC.std(ddof=1),
          POOLED_BA=balanced_accuracy_score(y,pred),POOLED_MCC=matthews_corrcoef(y,pred),SENSITIVITY=tp/(tp+fn),SPECIFICITY=tn/(tn+fp),TP=int(tp),TN=int(tn),FP=int(fp),FN=int(fn)))
    pd.DataFrame(summaries).to_csv(out/'NESTED_SUMMARY.csv',index=False,lineterminator='\n')
    deltas=[]
    base=metrics[metrics.MODEL=='original10'].set_index('OUTER_FOLD')
    for variant in ['reordered10','ranked6']:
        for row in metrics[metrics.MODEL==variant].itertuples():
            for metric in ['AUROC','AUPRC','BALANCED_ACCURACY','MCC','SENSITIVITY','SPECIFICITY']:
                deltas.append(dict(MODEL=variant,OUTER_FOLD=row.OUTER_FOLD,METRIC=metric,DELTA=getattr(row,metric)-base.loc[row.OUTER_FOLD,metric]))
    pd.DataFrame(deltas).to_csv(out/'PAIRED_FOLD_DELTAS.csv',index=False,lineterminator='\n')
    # Every pre-external file remains byte-identical, except explicitly post-freeze reproduction report.
    for name,expected in freeze.items():
        assert sha(out/name)==expected,name
    dump(out/'STATUS.json',{'status':'complete','elapsed_seconds':time.time()-start,'fits':len(runner.fits),'warnings':runner.warnings,
      'full_independent_training_repeat':False,'scope':'three full nested/final fits; smoke; original archived-score reproduction; artifact reload repeat'})
    pd.DataFrame([dict(file=p.name,sha256=sha(p),bytes=p.stat().st_size) for p in sorted(out.iterdir()) if p.is_file()]).to_csv(out/'MANIFEST_SHA256.csv',index=False,lineterminator='\n')
    print(pd.DataFrame(summaries).to_string(index=False),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--smoke',action='store_true')
    parser.add_argument('--compare-to',type=Path,help='Independently rerun training, then verify all scientific CSV/model/Gram bytes')
    args=parser.parse_args()
    try:
        with threadpool_limits(limits=1): run(args.output_dir,args.smoke)
        if args.compare_to and not args.smoke:
            comparisons=[]
            for p in sorted(args.compare_to.iterdir()):
                if p.suffix not in {'.csv','.pkl','.npy'} or p.name=='MANIFEST_SHA256.csv': continue
                actual=args.output_dir/p.name
                same=actual.exists() and sha(p)==sha(actual)
                comparisons.append(dict(file=p.name,exact_bytes_match=same))
                assert same,p.name
            dump(args.output_dir/'FULL_REPEAT_COMPARISON.json',comparisons)
            manifest=[dict(file=p.name,sha256=sha(p),bytes=p.stat().st_size) for p in sorted(args.output_dir.iterdir()) if p.is_file() and p.name!='MANIFEST_SHA256.csv']
            pd.DataFrame(manifest).to_csv(args.output_dir/'MANIFEST_SHA256.csv',index=False,lineterminator='\n')
    except Exception as error:
        if args.output_dir.exists():
            dump(args.output_dir/'FAILURE.json',{'type':type(error).__name__,'error':str(error)})
        raise
if __name__=='__main__': main()
