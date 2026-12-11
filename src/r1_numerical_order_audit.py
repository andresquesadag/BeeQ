"""Targeted numerical audit of a mathematically permutation-invariant control.

Preserves every main result. Eight diagnostic SVC fits reproduce one outer
fold's four threshold folds in two orders; no hyperparameter search or external
evaluation is performed.
"""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import pandas as pd
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits
from .parametrized_sweep import ConditionRunner, representations
from .parametrized_kernels import EncoderSpec, kernel_matrices
from .parametrized_audit import threshold_reference

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=False)
    assert json.loads((args.run/'STATUS.json').read_text())['status']=='complete'
    frame=pd.read_csv(ROOT/'data/official/train_RDKitFixed.csv')
    reference=frame[frame.STRICT_CV_FOLD!=1]
    ids=reference.ID.to_list();indexed=frame.set_index('ID')
    spec=EncoderSpec(family='fidelity_noentangle',scale=.125,layers=2,entangler=False)
    reps={r['REPRESENTATION']:r for r in representations()[0]}
    bundles={name:args.run/'conditions'/f'fidelity_noentangle__{name}' for name in ['original_d10','ranked_d10']}
    arrays={};records=[];oof={}
    with threadpool_limits(limits=1):
        for name,folder in bundles.items():
            pre=pd.read_csv(folder/'PREPROCESSING_AUDIT.csv',dtype={'FOLD':str})
            folds=pre[pre.SCOPE=='outer_1_threshold'].sort_values('FOLD')
            runner=ConditionRunner('fidelity_noentangle',reps[name]);scored=pd.Series(index=ids,dtype=float)
            # Match the precise ordered training frame from the persisted IDs.
            all_ids=json.loads(pre[(pre.SCOPE=='outer_1_fit')].iloc[0].TRAIN_IDS)
            local=indexed.loc[all_ids].reset_index()
            loc={v:i for i,v in enumerate(local.ID)}
            for row in folds.itertuples():
                train_ids=json.loads(row.TRAIN_IDS);validation_ids=json.loads(row.VALIDATION_IDS)
                tr=np.array([loc[v] for v in train_ids]);va=np.array([loc[v] for v in validation_ids])
                _,z,v=runner._scaled(local,tr,va,'numerical_diagnostic',row.FOLD)
                gram,cross,_=kernel_matrices(spec,z,v)
                clf=SVC(C=10.,kernel='precomputed',class_weight='balanced',random_state=20260824)
                clf.fit(gram,local.LABEL.to_numpy(int)[tr])
                score=clf.decision_function(cross);scored.loc[validation_ids]=score
                saved=pd.read_csv(folder/'THRESHOLD_OOF_PREDICTIONS.csv')
                saved=saved[saved.SCOPE=='outer_1_threshold'].set_index('ID').loc[validation_ids]
                np.testing.assert_allclose(score,saved.SCORE,atol=1e-12,rtol=0)
                arrays[(name,row.FOLD)]=(gram,cross,score)
            oof[name]=scored
        for fold in ['1','2','3','4']:
            a,b=arrays[('original_d10',fold)],arrays[('ranked_d10',fold)]
            records.append(dict(INNER_FOLD=int(fold),GRAM_MAX_DIFFERENCE=float(abs(a[0]-b[0]).max()),
                CROSS_MAX_DIFFERENCE=float(abs(a[1]-b[1]).max()),SCORE_MAX_DIFFERENCE=float(abs(a[2]-b[2]).max())))
    pd.DataFrame(records).to_csv(out/'NUMERICAL_INVARIANCE.csv',index=False,lineterminator='\n')
    labels=indexed.loc[ids].LABEL.to_numpy(int);cuts={}
    for name,score in oof.items():
        cut=threshold_reference(labels,score.loc[ids].to_numpy());cuts[name]=cut
    result=dict(status='passed',scope='Numerical control only; original results unchanged',diagnostic_fits=8,
        selected_hyperparameters=dict(C=10.,scale=.125,layers=2,entangler=False),svc_tol=.001,
        max_gram_difference=max(x['GRAM_MAX_DIFFERENCE'] for x in records),
        max_cross_difference=max(x['CROSS_MAX_DIFFERENCE'] for x in records),
        max_threshold_oof_score_difference=float(abs(oof['original_d10']-oof['ranked_d10']).max()),
        thresholds=cuts,
        interpretation='Mathematically invariant encoder, near-machine-precision kernel differences, amplified by the finite-tolerance SVC solution and discrete threshold optimization. This is not evidence of an interaction/order benefit.',
        future_control='Canonical descriptor ordering for invariant controls or a paired solver-tolerance study would be separate protocol changes; neither is silently applied here.')
    assert result['max_gram_difference']<1e-12 and abs(cuts['original_d10']-.2895124084097098)<1e-12
    assert abs(cuts['ranked_d10']-.1314406744025744)<1e-12
    deps=[Path(__file__),ROOT/'src/parametrized_sweep.py',ROOT/'src/parametrized_kernels.py',ROOT/'src/parametrized_audit.py']
    result['source_hashes']={str(f.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(f.read_bytes()).hexdigest() for f in deps}
    (out/'VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
