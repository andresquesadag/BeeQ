"""Independent R1 artifact audit. Never fits or selects a new model.

Forward checks use the physical primitives covered by independent dense-state
tests, not the runner's grouped cache or saved-model scoring method.
"""
from pathlib import Path
import argparse
import hashlib
import json
import pickle
import time
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score,matthews_corrcoef
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from .config import X10_FEATURES
from .final_nested_campaign import frozen_outer_splits,inner_splits
from .iqp_exploration import RANKED_FEATURES
from .parametrized_kernels import reupload_statevectors,observable_features,chain_edges,all_pair_edges
from .quantum_feature_maps import iqp_zz_linear_statevectors

ROOT=Path(__file__).resolve().parents[1]

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def verify_manifest(base,filename='MANIFEST_SHA256.csv'):
    base=Path(base); rows=pd.read_csv(base/filename)
    for row in rows.to_dict('records'):
        name=row.get('file',row.get('relative_path'));path=base/name
        assert path.is_file(),str(path)
        assert sha(path)==row['sha256'],str(path)
        if 'bytes' in row:assert path.stat().st_size==int(row['bytes']),str(path)
    return len(rows)

def metric_values(labels,scores,pred):
    y=np.asarray(labels,int);s=np.asarray(scores,float);p=np.asarray(pred,int)
    assert np.isfinite(s).all()
    tp=int(((y==1)&(p==1)).sum());tn=int(((y==0)&(p==0)).sum())
    fp=int(((y==0)&(p==1)).sum());fn=int(((y==1)&(p==0)).sum())
    return dict(AUROC=float(roc_auc_score(y,s)),AUPRC=float(average_precision_score(y,s)),
                MCC=float(matthews_corrcoef(y,p)),BALANCED_ACCURACY=(tp/(tp+fn)+tn/(tn+fp))/2,
                SENSITIVITY=tp/(tp+fn),SPECIFICITY=tn/(tn+fp),TP=tp,TN=tn,FP=fp,FN=fn)

def threshold_reference(y,score):
    """Sweep sorted-score groups; independently evaluate MCC and tie keys."""
    y=np.asarray(y,int);score=np.asarray(score,float)
    unique=np.unique(score);candidates=np.r_[unique,np.nextafter(unique[-1],np.inf)]
    order=np.argsort(score,kind='stable');sy=y[order];ss=score[order]
    below=np.searchsorted(ss,candidates,side='left')
    positive_prefix=np.r_[0,np.cumsum(sy==1)]
    fn=positive_prefix[below].astype(float);tn=below-fn
    tp=float((y==1).sum())-fn;fp=float((y==0).sum())-tn
    den=np.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))
    mcc=np.divide(tp*tn-fp*fn,den,out=np.zeros_like(tp),where=den>0)
    ba=.5*(tp/(tp+fn)+tn/(tn+fp))
    best=max(range(len(candidates)),key=lambda i:(mcc[i],ba[i],-abs(candidates[i]),-candidates[i]))
    return float(candidates[best])

def expected_partitions(train):
    outer=frozen_outer_splits(train);result={}
    for f,(tr,va) in enumerate(outer,1):
        for k,(a,b) in enumerate(inner_splits(train,tr,f),1):
            pair=(train.iloc[tr].iloc[a].ID.to_list(),train.iloc[tr].iloc[b].ID.to_list())
            result[(f'outer_{f}_hpo',str(k))]=pair
            result[(f'outer_{f}_threshold',str(k))]=pair
        result[(f'outer_{f}_fit','all')]=(train.iloc[tr].ID.to_list(),[])
    for k,(a,b) in enumerate(outer,1):
        pair=(train.iloc[a].ID.to_list(),train.iloc[b].ID.to_list())
        result[('final_hpo',str(k))]=pair;result[('final_threshold',str(k))]=pair
    result[('final_fit','all')]=(train.ID.to_list(),[])
    return result

def readout(x,params):
    if params['family'].startswith('rbf'):return x
    edges=all_pair_edges(x.shape[1]) if params.get('edge_mode')=='all_pairs' else chain_edges(x.shape[1])
    states=reupload_statevectors(x,scale=float(params['feature_scale']),layers=int(params.get('layers',2)),
                                 entangler=bool(params.get('entangler',True)),edges=edges)
    return observable_features(states,n_qubits=x.shape[1],edges=edges,eta=float(params.get('eta',1.)))

def median_reference(x):
    """Distance calculation via direct difference, avoiding cancellation noise."""
    chunks=[]
    for i in range(len(x)-1):chunks.append(np.einsum('ij,ij->i',x[i+1:]-x[i],x[i+1:]-x[i]))
    distances=np.concatenate(chunks);tolerance=1e-9*float(distances.mean())
    positive=distances[distances>tolerance];assert len(positive)
    med=float(np.median(distances));fallback=med<=tolerance
    value=float(np.median(positive)) if fallback else med
    return 1/value,float((distances<=tolerance).mean()),fallback

def independent_cross(train,other,params,gamma=None):
    family=params['family']
    if family=='iqp_zz':
        a=iqp_zz_linear_statevectors(train*params['feature_scale'],interaction_strength=params['interaction_strength'])
        b=iqp_zz_linear_statevectors(other*params['feature_scale'],interaction_strength=params['interaction_strength'])
        return abs(b@a.conj().T)**2
    if family.startswith('fidelity'):
        edges=all_pair_edges(train.shape[1]) if params.get('edge_mode')=='all_pairs' else chain_edges(train.shape[1])
        kw=dict(scale=params['feature_scale'],layers=params['layers'],entangler=params['entangler'],edges=edges)
        a=reupload_statevectors(train,**kw);b=reupload_statevectors(other,**kw)
        return abs(b@a.conj().T)**2
    a=readout(train,params);b=readout(other,params)
    assert gamma is not None and np.isfinite(gamma) and gamma>0
    d2=np.sum(b*b,axis=1)[:,None]+np.sum(a*a,axis=1)[None,:]-2*b@a.T
    return np.exp(-gamma*np.maximum(d2,0.))

def audit_condition(directory,train,externals,width_cache=None,deep_width=True):
    directory=Path(directory);width_cache={} if width_cache is None else width_cache
    verify_manifest(directory)
    freeze=json.loads((directory/'DEVELOPMENT_FREEZE.json').read_text())
    assert freeze['status']=='frozen' and freeze['external_used_for_selection'] is False
    for name,value in freeze['hashes'].items():assert sha(directory/name)==value,name
    metadata=json.loads((directory/'FINAL_MODEL.json').read_text());features=metadata['FEATURES']
    d=len(features);rep=metadata['REPRESENTATION'];family=metadata['FAMILY']
    if rep.startswith('ranked_original'): expected=[f for f in X10_FEATURES if f in RANKED_FEATURES[:d]]
    elif rep.startswith('ranked'):expected=list(RANKED_FEATURES[:d])
    else:expected=list(X10_FEATURES[:d])
    assert features==expected
    train_index=train.set_index('ID');partitions=expected_partitions(train)
    pre=pd.read_csv(directory/'PREPROCESSING_AUDIT.csv',dtype={'FOLD':str});indexed={}
    assert len(pre)==56
    for row in pre.itertuples():
        a=json.loads(row.TRAIN_IDS);b=json.loads(row.VALIDATION_IDS)
        assert (a,b)==partitions[(row.SCOPE,row.FOLD)]
        assert len(a)==len(set(a)) and not(set(a)&set(b))
        af=train_index.loc[a];bf=train_index.loc[b]
        assert not(set(af.BUTINA_CLUSTER_ID)&set(bf.BUTINA_CLUSTER_ID))
        assert json.loads(row.FEATURES)==features
        scaler=StandardScaler().fit(af[features].to_numpy(float))
        np.testing.assert_allclose(scaler.mean_,json.loads(row.SCALER_MEAN),rtol=1e-12,atol=1e-12)
        np.testing.assert_allclose(scaler.scale_,json.loads(row.SCALER_SCALE),rtol=1e-12,atol=1e-12)
        np.testing.assert_allclose(scaler.var_,json.loads(row.SCALER_VAR),rtol=1e-12,atol=1e-12)
        assert row.SCALER_N_SAMPLES==len(a)
        indexed[(row.SCOPE,row.FOLD)]=(a,b,scaler)
    fits=pd.read_csv(directory/'FIT_AUDIT.csv',dtype={'FOLD':str})
    assert (fits.FIT_STATUS==0).all() and (fits.CLASS_WEIGHT=='balanced').all()
    assert (fits.SEED==20260824).all() and (fits.WARNINGS=='[]').all()
    for key,g in fits.groupby(['SCOPE','FOLD']):
        ids=indexed[key][0];y=train_index.loc[ids].LABEL.to_numpy(int)
        assert (g.N_TRAIN==len(y)).all() and (g.POSITIVE==(y==1).sum()).all() and (g.NEGATIVE==(y==0).sum()).all()
        expected_weights=[len(y)/(2*(y==c).sum()) for c in [0,1]]
        for v in g.CLASS_WEIGHTS.unique():np.testing.assert_allclose(json.loads(v),expected_weights,rtol=1e-12,atol=1e-12)
    qc=pd.read_csv(directory/'KERNEL_QC.csv',dtype={'FOLD':str})
    assert qc.PASS.all() and (qc.SYMMETRY_ERROR<1e-10).all() and (qc.DIAGONAL_ERROR<1e-10).all() and (qc.MIN_EIGENVALUE>=-1e-8).all()
    checked_widths=0
    if deep_width:
        for row in qc[qc.GAMMA.notna()].itertuples():
            ids,_,scaler=indexed[(row.SCOPE,row.FOLD)]
            params=json.loads(row.PARAMS)
            base_params={k:v for k,v in params.items() if k not in ['family','gamma_mode','gamma_fixed','gamma_multiplier']}
            base_params['family']='rbf' if family.startswith('rbf') else 'projected'
            cachekey=(tuple(ids),tuple(features),json.dumps(base_params,sort_keys=True))
            if cachekey not in width_cache:
                # Match the exact recorded training scaler, not validation rows.
                x=(train_index.loc[ids,features].to_numpy(float)-np.asarray(json.loads(pre[(pre.SCOPE==row.SCOPE)&(pre.FOLD==row.FOLD)].iloc[0].SCALER_MEAN)))/np.asarray(json.loads(pre[(pre.SCOPE==row.SCOPE)&(pre.FOLD==row.FOLD)].iloc[0].SCALER_SCALE))
                width_cache[cachekey]=median_reference(readout(x,base_params))
            gamma,tied,fallback=width_cache[cachekey]
            np.testing.assert_allclose(gamma,row.MEDIAN_HEURISTIC_GAMMA,rtol=2e-9,atol=1e-10)
            np.testing.assert_allclose(tied,row.TIED_PAIR_FRACTION,rtol=0,atol=1e-12)
            assert bool(row.USED_SEPARATED_MEDIAN_FALLBACK)==fallback
            expected_gamma=params.get('gamma_fixed')
            if expected_gamma is None:expected_gamma=gamma*params.get('gamma_multiplier',1.)
            np.testing.assert_allclose(expected_gamma,row.GAMMA,rtol=2e-9,atol=1e-10)
            checked_widths+=1
    hpo=pd.read_csv(directory/'HPO_CANDIDATES.csv');selected=pd.read_csv(directory/'SELECTED_PARAMS.csv')
    pools=pd.read_csv(directory/'THRESHOLD_OOF_PREDICTIONS.csv')
    assert pools.SCOPE.nunique()==6 and len(pools)==3560
    for scope,g in pools.groupby('SCOPE'):
        fscope='final' if scope=='final_threshold' else scope.replace('_threshold','')
        expected_ids=train.ID.tolist() if fscope=='final' else partitions[(fscope+'_fit','all')][0]
        assert g.ID.nunique()==len(g) and set(g.ID)==set(expected_ids)
        np.testing.assert_array_equal(g.LABEL,train_index.loc[g.ID].LABEL)
        cut=threshold_reference(g.LABEL,g.SCORE)
        np.testing.assert_allclose(g.THRESHOLD,cut,rtol=0,atol=1e-12)
        chosen=selected[selected.SCOPE==fscope].iloc[0]
        np.testing.assert_allclose(cut,chosen.THRESHOLD,rtol=0,atol=1e-12)
        candidates=hpo[hpo.SCOPE==fscope+'_hpo'].sort_values(['AUROC_MEAN','CANDIDATE','C'],ascending=[False,True,True])
        assert len(candidates)==(48 if 'grid_' in family else 16)
        for row in candidates.itertuples():
            scores=np.asarray(json.loads(row.AUROC_FOLDS))
            assert len(scores)==(5 if fscope=='final' else 4)
            np.testing.assert_allclose(scores.mean(),row.AUROC_MEAN,atol=1e-14,rtol=0)
            np.testing.assert_allclose(scores.std(ddof=1),row.AUROC_SD,atol=1e-14,rtol=0)
        best=candidates.iloc[0]
        assert json.loads(best.PARAMS)==json.loads(chosen.PARAMS) and best.C==chosen.C
    assert len(fits)==(1231 if 'grid_' in family else 431)
    model=pickle.loads((directory/'model.pkl').read_bytes());assert sha(directory/'model.pkl')==metadata['MODEL_SHA256']
    assert list(model.features)==features and model.classifier.class_weight=='balanced' and model.classifier.random_state==20260824
    assert model.classifier.fit_status_==0 and model.classifier.C==metadata['C']
    assert model.spec.kernel_params()==metadata['PARAMS'] and model.threshold==metadata['THRESHOLD']
    scalar=StandardScaler().fit(train[features].to_numpy(float))
    np.testing.assert_allclose(model.scaler.mean_,scalar.mean_,atol=1e-12,rtol=1e-12)
    np.testing.assert_allclose(model.train_scaled,model.scaler.transform(train[features].to_numpy(float)),atol=1e-12,rtol=0)
    ext=pd.read_csv(directory/'EXTERNAL_PREDICTIONS.csv');extmetrics=pd.read_csv(directory/'EXTERNAL_METRICS.csv')
    maxerr=0.
    for evaluation,frame in externals.items():
        g=ext[ext.EVALUATION==evaluation].set_index('ID').loc[frame.ID]
        assert len(g)==len(frame) and g.index.nunique()==len(frame)
        np.testing.assert_array_equal(g.LABEL,frame.LABEL)
        raw=model.scaler.transform(frame[features].to_numpy(float))
        cross=independent_cross(model.train_scaled,raw,metadata['PARAMS'],metadata['REALIZED_GAMMA'])
        score=model.classifier.decision_function(cross)
        maxerr=max(maxerr,float(np.max(abs(score-g.SCORE.to_numpy()))))
        np.testing.assert_allclose(score,g.SCORE,atol=1e-10,rtol=0)
        np.testing.assert_array_equal(g.PRED,score>=model.threshold)
        got=metric_values(g.LABEL,g.SCORE,g.PRED);row=extmetrics[extmetrics.EVALUATION==evaluation].iloc[0]
        for k,v in got.items():np.testing.assert_allclose(v,row[k],atol=1e-12,rtol=0)
    nested=pd.read_csv(directory/'NESTED_OOF_PREDICTIONS.csv');fm=pd.read_csv(directory/'NESTED_FOLD_METRICS.csv')
    assert len(nested)==nested.ID.nunique()==712
    for f,g in nested.groupby('OUTER_FOLD'):
        _,va=frozen_outer_splits(train)[int(f)-1]
        assert set(g.ID)==set(train.iloc[va].ID)
        np.testing.assert_array_equal(g.LABEL,train_index.loc[g.ID].LABEL)
        np.testing.assert_array_equal(g.PRED,g.SCORE>=g.THRESHOLD)
        got=metric_values(g.LABEL,g.SCORE,g.PRED);row=fm[fm.OUTER_FOLD==f].iloc[0]
        for k,v in got.items():np.testing.assert_allclose(v,row[k],atol=1e-12,rtol=0)
    return dict(condition=directory.name,preprocessing_rows=len(pre),fits=len(fits),width_rows_checked=checked_widths,
                thresholds=6,nested_predictions=712,external_predictions=len(ext),max_forward_score_error=maxerr)

def audit_run(path,deep_width=True):
    path=Path(path);status=json.loads((path/'STATUS.json').read_text());assert status['status']=='complete'
    files=verify_manifest(path);config=json.loads((path/'CONFIG.json').read_text())
    for rel,h in config['input_hashes'].items():assert sha(ROOT/'data/official'/rel)==h
    for rel,h in config['source_hashes'].items():assert sha(path/'sources'/rel)==h,rel
    train=pd.read_csv(ROOT/'data/official/train_RDKitFixed.csv')
    externals={'historical_holdout':pd.read_csv(ROOT/'data/official/test_RDKitFixed.csv'),
               'CR8':pd.read_csv(ROOT/'data/official/ExternalFinal_RDKitFixed.csv')}
    assert len(externals['CR8'])==8 and externals['CR8'].LABEL.sum()==2
    assert not(set(train.BUTINA_CLUSTER_ID)&set(externals['historical_holdout'].BUTINA_CLUSTER_ID))
    results=[];cache={}
    for directory in sorted((path/'conditions').iterdir()):
        if directory.is_dir():
            results.append(audit_condition(directory,train,externals,cache,deep_width))
            if len(results)%10==0:print(f'Audited {len(results)} conditions; width cache {len(cache)}',flush=True)
    assert len(results)==config['conditions']==status['conditions']
    return dict(status='passed',run=str(path),root_manifest_entries=files,conditions=len(results),
                training_widths_independently_recomputed=deep_width,width_cache_entries=len(cache),
                preprocessing_rows=sum(x['preprocessing_rows'] for x in results),
                fits=sum(x['fits'] for x in results),threshold_pools=sum(x['thresholds'] for x in results),
                nested_predictions=sum(x['nested_predictions'] for x in results),
                external_predictions=sum(x['external_predictions'] for x in results),
                max_forward_score_error=max(x['max_forward_score_error'] for x in results),details=results,
                limitation='Historical mismatched source files are not reconstructed; forward audit uses primitives tested against independent dense constructions, not a second quantum simulator.')

def watch_run(path,output,deep_width=True):
    """Audit completed condition bundles while training continues elsewhere."""
    path=Path(path);output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    train=pd.read_csv(ROOT/'data/official/train_RDKitFixed.csv')
    externals={'historical_holdout':pd.read_csv(ROOT/'data/official/test_RDKitFixed.csv'),
               'CR8':pd.read_csv(ROOT/'data/official/ExternalFinal_RDKitFixed.csv')}
    checked={};cache={};started=time.monotonic()
    while True:
        config=json.loads((path/'CONFIG.json').read_text())
        status=json.loads((path/'STATUS.json').read_text())
        assert status['status'] in ['running','complete'],status
        if (path/'FAILURE.json').exists():raise RuntimeError((path/'FAILURE.json').read_text())
        for directory in sorted((path/'conditions').glob('*')):
            if not directory.is_dir() or directory.name in checked or not(directory/'MANIFEST_SHA256.csv').exists():continue
            checked[directory.name]=audit_condition(directory,train,externals,cache,deep_width)
            if len(checked)%10==0:print(f'Independently audited {len(checked)}/{config["conditions"]} conditions; width cache {len(cache)}',flush=True)
            partial=dict(status='in_progress',checked=len(checked),expected=config['conditions'],
                         elapsed_seconds=time.monotonic()-started,details=list(checked.values()))
            output.with_suffix('.partial.json').write_text(json.dumps(partial,indent=2)+'\n',encoding='utf-8',newline='\n')
        # The runner writes the recursive manifest after STATUS. A watcher
        # must wait for the manifest to be completely written, not merely for
        # STATUS=complete or existence of a partially written CSV.
        manifest_ready=False
        if status['status']=='complete' and (path/'MANIFEST_SHA256.csv').exists():
            try:
                manifest=pd.read_csv(path/'MANIFEST_SHA256.csv')
                expected={p.relative_to(path).as_posix() for p in path.rglob('*') if p.is_file() and p!=path/'MANIFEST_SHA256.csv'}
                manifest_ready=(set(manifest['file'])==expected and manifest.sha256.astype(str).str.fullmatch('[0-9a-f]{64}').all())
            except (ValueError,KeyError,pd.errors.EmptyDataError,pd.errors.ParserError):
                pass
        if status['status']=='complete' and len(checked)==config['conditions'] and manifest_ready:
            files=verify_manifest(path)
            for rel,h in config['input_hashes'].items():assert sha(ROOT/'data/official'/rel)==h
            for rel,h in config['source_hashes'].items():assert sha(path/'sources'/rel)==h
            result=dict(status='passed',run=str(path),conditions=len(checked),root_manifest_entries=files,
                training_widths_independently_recomputed=deep_width,width_cache_entries=len(cache),
                preprocessing_rows=sum(x['preprocessing_rows'] for x in checked.values()),
                fits=sum(x['fits'] for x in checked.values()),threshold_pools=sum(x['thresholds'] for x in checked.values()),
                nested_predictions=sum(x['nested_predictions'] for x in checked.values()),
                external_predictions=sum(x['external_predictions'] for x in checked.values()),
                max_forward_score_error=max(x['max_forward_score_error'] for x in checked.values()),
                details=list(checked.values()),elapsed_seconds=time.monotonic()-started,
                limitation='Legacy mismatched source versions remain unknown. Forward encoder primitives have independent dense-state tests; this audit is not a second quantum simulator.')
            output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
            return result
        time.sleep(2)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--skip-width',action='store_true')
    p.add_argument('--watch',action='store_true')
    args=p.parse_args()
    with threadpool_limits(limits=1):result=watch_run(args.run,args.output,not args.skip_width) if args.watch else audit_run(args.run,not args.skip_width)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:v for k,v in result.items() if k!='details'},indent=2))
