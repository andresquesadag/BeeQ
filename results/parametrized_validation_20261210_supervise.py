"""Wait for audited full run, launch independent repeat, compare legacy and repeat."""
import hashlib
import json
import pickle
import subprocess
import sys
import time
import traceback
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT = ROOT / 'results/parametrized_validation_20261210_execution'
OUT.mkdir(exist_ok=True)
FULL = ROOT / 'results/parametrized_validation_20261210_full'
REPEAT = ROOT / 'results/parametrized_validation_20261210_repeat'

def dump(name, value):
    (OUT/name).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def wait_full():
    while True:
        if (FULL/'FAILURE.json').exists():
            raise RuntimeError((FULL/'FAILURE.json').read_text())
        if (FULL/'STATUS.json').exists():
            status=json.loads((FULL/'STATUS.json').read_text())
            if status['status']=='complete' and (FULL/'MANIFEST_SHA256.csv').exists():
                # Training marks STATUS complete just before its final manifest.
                # Require parseable coverage of every archived file so neither
                # the short pre-manifest window nor a partial CSV is accepted.
                try:
                    manifest=pd.read_csv(FULL/'MANIFEST_SHA256.csv')
                    expected={p.relative_to(FULL).as_posix() for p in FULL.rglob('*')
                              if p.is_file() and p!=FULL/'MANIFEST_SHA256.csv'}
                    if set(manifest['file'])==expected and manifest['sha256'].str.len().eq(64).all():
                        return
                except (OSError,ValueError,KeyError,pd.errors.ParserError,pd.errors.EmptyDataError):
                    pass
        time.sleep(5)

def verify(bundle):
    status=json.loads((bundle/'STATUS.json').read_text())
    assert status['status']=='complete' and status['conditions']==336
    manifest=pd.read_csv(bundle/'MANIFEST_SHA256.csv')
    for row in manifest.itertuples(index=False):
        assert sha(bundle/row.file)==row.sha256, row.file
    conditions=list((bundle/'conditions').iterdir())
    assert len(conditions)==336
    qc=pd.read_csv(bundle/'KERNEL_QC.csv')
    assert len(qc)==55216 and qc['PASS'].all()
    assert len(pd.read_csv(bundle/'HPO_CANDIDATES.csv'))==43008
    assert len(pd.read_csv(bundle/'NESTED_OOF_PREDICTIONS.csv'))==336*712
    threshold_rows=0
    for condition in conditions:
        frozen=json.loads((condition/'DEVELOPMENT_FREEZE.json').read_text())
        for name, expected in frozen['hashes'].items():
            assert sha(condition/name)==expected
        post=json.loads((condition/'POSTFREEZE_AUDIT.json').read_text())
        assert post['frozen_files_unchanged']
        assert all(r['MAX_SCORE_ERROR']<=1e-12 for r in post['reloaded_scores'])
        assert len(pd.read_csv(condition/'PREPROCESSING_AUDIT.csv'))==56
        threshold=pd.read_csv(condition/'THRESHOLD_OOF_PREDICTIONS.csv')
        assert len(threshold)==3560
        assert not threshold.duplicated(['SCOPE','ID']).any()
        threshold_rows+=len(threshold)
    return dict(conditions=len(conditions), manifested_files=len(manifest), all_hashes_valid=True,
                frozen_files_unchanged=True, reloaded_scores_equal=True,
                kernel_qc_rows=len(qc),all_kernel_qc_pass=True,threshold_oof_rows=threshold_rows)

FILES = {
    'NESTED_SUMMARY':['FAMILY','REPRESENTATION'],
    'NESTED_FOLD_METRICS':['FAMILY','REPRESENTATION','OUTER_FOLD'],
    'NESTED_OOF_PREDICTIONS':['FAMILY','REPRESENTATION','ID'],
    'EXTERNAL_METRICS':['FAMILY','REPRESENTATION','EVALUATION'],
    'EXTERNAL_PREDICTIONS':['FAMILY','REPRESENTATION','EVALUATION','ID'],
    'SELECTED_PARAMS':['FAMILY','REPRESENTATION','SCOPE'],
    'HPO_CANDIDATES':['FAMILY','REPRESENTATION','SCOPE','CANDIDATE','C'],
}

def comparison(left, right, label):
    records=[]
    for name,keys in FILES.items():
        a=pd.read_csv(left/(name+'.csv'))
        if isinstance(right,list):
            b=pd.concat([pd.read_csv(p/(name+'.csv')) for p in right],ignore_index=True)
        else:
            b=pd.read_csv(right/(name+'.csv'))
        assert not a.duplicated(keys).any(), name
        assert not b.duplicated(keys).any(), name
        a=a.set_index(keys).sort_index()
        b=b.set_index(keys).sort_index()
        assert a.index.equals(b.index), name
        for col in sorted(set(a.columns)&set(b.columns)):
            if pd.api.types.is_numeric_dtype(a[col]) and pd.api.types.is_numeric_dtype(b[col]):
                av=a[col].to_numpy(float); bv=b[col].to_numpy(float)
                finite=np.isfinite(av)&np.isfinite(bv)
                same_nan=bool(np.array_equal(np.isnan(av),np.isnan(bv)))
                error=float(np.max(abs(av[finite]-bv[finite]))) if finite.any() else 0.0
                records.append(dict(comparison=label,file=name,column=col,rows=len(a),
                    max_abs_error=error,same_nan=same_nan,within_1e_12=same_nan and error<=1e-12))
    pd.DataFrame(records).to_csv(OUT/(label+'.csv'),index=False)
    return dict(columns=len(records),max_abs_error=max(r['max_abs_error'] for r in records),
                all_within_1e_12=all(r['within_1e_12'] for r in records))

def exact_case_comparison():
    records=[]
    csv_names=['PREPROCESSING_AUDIT','FIT_AUDIT','THRESHOLD_OOF_PREDICTIONS',
               'HPO_CANDIDATES','SELECTED_PARAMS','KERNEL_QC','NESTED_FOLD_METRICS',
               'NESTED_OOF_PREDICTIONS','EXTERNAL_METRICS','EXTERNAL_PREDICTIONS']
    for condition in sorted((FULL/'conditions').iterdir()):
        other=REPEAT/'conditions'/condition.name
        for filename in [n+'.csv' for n in csv_names]+['model.pkl','FINAL_MODEL.json']:
            left=condition/filename; right=other/filename
            lh=sha(left); rh=sha(right)
            row=dict(condition=condition.name,file=filename,full_sha256=lh,repeat_sha256=rh,
                     exact_bytes=lh==rh,full_bytes=left.stat().st_size,repeat_bytes=right.stat().st_size)
            if lh!=rh and filename.endswith('.csv'):
                a=pd.read_csv(left); b=pd.read_csv(right)
                row['same_shape_columns']=a.shape==b.shape and list(a.columns)==list(b.columns)
                errors={}; text_differences=[]
                if row['same_shape_columns']:
                    for col in a.columns:
                        if pd.api.types.is_numeric_dtype(a[col]) and pd.api.types.is_numeric_dtype(b[col]):
                            av=a[col].to_numpy(float); bv=b[col].to_numpy(float)
                            finite=np.isfinite(av)&np.isfinite(bv)
                            errors[col]=dict(max_abs_error=float(np.max(abs(av[finite]-bv[finite]))) if finite.any() else 0.,
                                             same_nan=bool(np.array_equal(np.isnan(av),np.isnan(bv))))
                        elif not a[col].fillna('<NULL>').equals(b[col].fillna('<NULL>')):
                            text_differences.append(col)
                row['numeric_differences']=json.dumps(errors,sort_keys=True)
                row['text_different_columns']=json.dumps(text_differences)
                row['reason']='CSV bytes differ; numeric and categorical comparison recorded'
            elif lh!=rh and filename=='model.pkl':
                a=pickle.loads(left.read_bytes()); b=pickle.loads(right.read_bytes())
                errors={}
                for name,av,bv in [('train_scaled',a.train_scaled,b.train_scaled),
                                   ('threshold',a.threshold,b.threshold),
                                   *[(f'scaler.{n}',getattr(a.scaler,n),getattr(b.scaler,n)) for n in ['mean_','scale_','var_','n_samples_seen_']],
                                   *[(f'classifier.{n}',getattr(a.classifier,n),getattr(b.classifier,n)) for n in ['support_','dual_coef_','intercept_','n_iter_','class_weight_','classes_']]]:
                    av=np.asarray(av,dtype=float); bv=np.asarray(bv,dtype=float)
                    errors[name]=dict(same_shape=av.shape==bv.shape,max_abs_error=float(np.max(abs(av-bv))) if av.shape==bv.shape and av.size else 0.)
                row['numeric_differences']=json.dumps(errors,sort_keys=True)
                row['same_features_spec']=a.features==b.features and a.spec==b.spec and a.realized_gamma==b.realized_gamma
                row['reason']='Pickle bytes differ; model numeric state comparison recorded'
            elif lh!=rh:
                row['reason']='Model metadata bytes differ; inspect model numeric state and hashes'
            records.append(row)
    pd.DataFrame(records).to_csv(OUT/'FULL_VS_REPEAT_CASE_BYTES.csv',index=False)
    result=dict(conditions=336,files=len(records),all_exact_bytes=all(r['exact_bytes'] for r in records),
                different_files=sum(not r['exact_bytes'] for r in records),
                model_pickles_exact=all(r['exact_bytes'] for r in records if r['file']=='model.pkl'))
    dump('FULL_VS_REPEAT_CASE_BYTES.json',result)
    return result

try:
    dump('STATUS.json',dict(status='waiting_for_full'))
    wait_full()
    verified=verify(FULL)
    legacy=comparison(FULL,[ROOT/'results/parametrized_sweep',ROOT/'results/parametrized_classical',
                            ROOT/'results/parametrized_noentangle'],'FULL_VS_LEGACY')
    dump('FULL_VERIFIED.json',dict(verification=verified,legacy=legacy))
    sources=json.loads((FULL/'CONFIG.json').read_text())['source_hashes']
    assert all(sha(ROOT/name)==value for name,value in sources.items()), 'source changed after full run'
    dump('STATUS.json',dict(status='running_repeat',full=verified,legacy=legacy))
    with (OUT/'repeat.stdout.log').open('w') as stdout, (OUT/'repeat.stderr.log').open('w') as stderr:
        result=subprocess.run([sys.executable,'-m','src.parametrized_sweep','--output-dir',str(REPEAT),'--jobs','8'],
                              cwd=ROOT,stdout=stdout,stderr=stderr)
    assert result.returncode==0, f'repeat failed with exit {result.returncode}'
    repeated=verify(REPEAT)
    assert json.loads((REPEAT/'CONFIG.json').read_text())['source_hashes']==sources
    comparison_result=comparison(FULL,REPEAT,'FULL_VS_REPEAT')
    case_bytes=exact_case_comparison()
    assert comparison_result['all_within_1e_12'], comparison_result
    dump('STATUS.json',dict(status='complete',full=verified,repeat=repeated,
                           legacy=legacy,independent_repeat=comparison_result,case_bytes=case_bytes))
except Exception:
    dump('FAILURE.json',dict(traceback=traceback.format_exc()))
    raise
