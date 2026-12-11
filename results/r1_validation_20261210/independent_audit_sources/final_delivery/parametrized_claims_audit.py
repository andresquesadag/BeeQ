"""Read-only numerical synthesis of R1 claims; writes new review artifacts only."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'docs/iqp_exploration/r1_claims'
BUNDLES=('parametrized_sweep','parametrized_classical','parametrized_noentangle')

def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    inputs={}
    def read(bundle,name):
        path=ROOT/'results'/bundle/name
        inputs[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
        frame=pd.read_csv(path); frame['BUNDLE']=bundle
        return frame
    summaries=pd.concat([read(b,'NESTED_SUMMARY.csv') for b in BUNDLES],ignore_index=True)
    external=pd.concat([read(b,'EXTERNAL_METRICS.csv') for b in BUNDLES],ignore_index=True)
    folds=pd.concat([read(b,'NESTED_FOLD_METRICS.csv') for b in BUNDLES],ignore_index=True)
    assert not summaries.duplicated(['FAMILY','REPRESENTATION']).any()
    assert len(summaries)==336 and len(folds)==1680 and len(external)==672
    selected=('original_d10','ranked_d10','ranked_d06','ranked_d02')
    primary=summaries[summaries.REPRESENTATION.isin(selected)].copy()
    primary=primary.merge(external[external.EVALUATION=='historical_holdout'][[
        'FAMILY','REPRESENTATION','AUROC','AUPRC','SENSITIVITY','SPECIFICITY','TP','FP']],
        on=['FAMILY','REPRESENTATION'],suffixes=('_DEV','_HOLDOUT'),validate='one_to_one')
    primary=primary.merge(external[external.EVALUATION=='CR8'][['FAMILY','REPRESENTATION','TP','FP']],
        on=['FAMILY','REPRESENTATION'],suffixes=('','_CR8'),validate='one_to_one')
    primary.to_csv(OUTPUT/'PRIMARY_CONDITIONS.csv',index=False,lineterminator='\n')
    # All folds must match validation population size for every condition.
    populations=folds.groupby('OUTER_FOLD').N_VALIDATION.nunique()
    assert (populations==1).all()
    rows=[]
    for family,block in folds.groupby('FAMILY'):
        for d in (2,6,10):
            left=block[block.REPRESENTATION==f'ranked_d{d:02d}'].set_index('OUTER_FOLD')
            right_rep='original_d10' if d==10 else (f'ranked_original_d{d:02d}' if d!=2 else 'ranked_original_d02')
            right=block[block.REPRESENTATION==right_rep].set_index('OUTER_FOLD')
            if right.empty:
                # d=2 may be the exact original relative ordering already.
                mapping=pd.read_csv(ROOT/'results/parametrized_sweep/ARM_REPRESENTATION_MAP.csv')
                rep=mapping[(mapping.ARM=='ranked_original')&(mapping.QUBITS==d)].REPRESENTATION.iloc[0]
                right=block[block.REPRESENTATION==rep].set_index('OUTER_FOLD')
            assert len(left)==len(right)==5
            for metric in ('AUROC','AUPRC','SENSITIVITY','SPECIFICITY','MCC'):
                delta=left[metric]-right[metric]
                rows.append(dict(FAMILY=family,QUBITS=d,METRIC=metric,LEFT=left.REPRESENTATION.iloc[0],
                                 RIGHT=right.REPRESENTATION.iloc[0],DELTA_MEAN=delta.mean(),DELTA_SD=delta.std(ddof=1),
                                 FOLD_DELTAS=json.dumps(delta.tolist()),FOLDS_IMPROVED=int((delta>0).sum())))
    pd.DataFrame(rows).to_csv(OUTPUT/'SAME_SET_PAIRED_ORDER.csv',index=False,lineterminator='\n')
    comparisons=[]
    for family in sorted(summaries.FAMILY.unique()):
        if family in ('rbf_median','rbf_fixed'): continue
        for control in ('rbf_median','rbf_fixed','projected_local_noentangle','projected_local_single'):
            if family==control: continue
            a=summaries[summaries.FAMILY==family].set_index('REPRESENTATION')
            b=summaries[summaries.FAMILY==control].set_index('REPRESENTATION')
            for rep in selected:
                f=folds[(folds.FAMILY==family)&(folds.REPRESENTATION==rep)].set_index('OUTER_FOLD')
                g=folds[(folds.FAMILY==control)&(folds.REPRESENTATION==rep)].set_index('OUTER_FOLD')
                delta=f.AUROC-g.AUROC
                comparisons.append(dict(FAMILY=family,CONTROL=control,REPRESENTATION=rep,
                    CANDIDATES=int(a.loc[rep,'CANDIDATES']),CONTROL_CANDIDATES=int(b.loc[rep,'CANDIDATES']),
                    AUROC_DELTA_MEAN=delta.mean(),AUROC_DELTA_SD=delta.std(ddof=1),FOLD_DELTAS=json.dumps(delta.tolist()),
                    FOLDS_IMPROVED=int((delta>0).sum()),AUPRC_DELTA_MEAN=float(a.loc[rep,'AUPRC_MEAN']-b.loc[rep,'AUPRC_MEAN'])))
    pd.DataFrame(comparisons).to_csv(OUTPUT/'CLASSICAL_CONTROL_PAIRED.csv',index=False,lineterminator='\n')
    ablation=read('parametrized_ablation','ABLATION_PAIRS.csv')
    stats=[]
    for (pair,scale),g in ablation.groupby(['PAIR','SCALE']):
        for minimum in (1,3):
            a=g[g.QUBITS>=minimum]
            stats.append(dict(PAIR=pair,SCALE=scale,MIN_D=minimum,N=len(a),CKA_MIN=a.CKA.min(),
                              CKA_MEDIAN=a.CKA.median(),CKA_MAX=a.CKA.max(),
                              MAX_ABS_DIFFERENCE_MAX=a.MAX_ABS_DIFFERENCE.max(),
                              N_EXACT_ZERO=int((a.MAX_ABS_DIFFERENCE==0).sum())))
    pd.DataFrame(stats).to_csv(OUTPUT/'ABLATION_FILTERS.csv',index=False,lineterminator='\n')
    eta=summaries[summaries.FAMILY=='projected_median'].set_index('REPRESENTATION')
    local=summaries[summaries.FAMILY=='projected_local'].set_index('REPRESENTATION')
    delta=eta.AUROC_MEAN-local.AUROC_MEAN
    cr=external[external.EVALUATION=='CR8']
    assert ((cr.TN+cr.FP)==6).all() and ((cr.TP+cr.FN)==2).all()
    anchor=read('parametrized_geometry','PAIRWISE_ANCHOR_CKA.csv')
    order=anchor[(anchor.LEFT_CONDITION==anchor.RIGHT_CONDITION)&(
        ((anchor.LEFT_REPRESENTATION=='ranked_d10')&(anchor.RIGHT_REPRESENTATION=='original_d10'))|
        ((anchor.RIGHT_REPRESENTATION=='ranked_d10')&(anchor.LEFT_REPRESENTATION=='original_d10')))]
    order.to_csv(OUTPUT/'ANCHOR_ORDER_D10.csv',index=False,lineterminator='\n')
    audit=dict(status='complete_read_only',no_training=True,bundle_condition_counts=summaries.groupby('BUNDLE').size().to_dict(),
               primary_rows=len(primary),same_set_paired_rows=len(rows),
               projected_eta_minus_local_dev=dict(mean=float(delta.mean()),median=float(delta.median()),
                   minimum=float(delta.min()),maximum=float(delta.max()),nonzero=int((delta.abs()>1e-12).sum())),
               cr8=dict(conditions=len(cr),toxic=2,nontoxic=6,conditions_with_both_detected=int((cr.TP==2).sum()),
                        fp_values_when_both_detected=sorted(cr[cr.TP==2].FP.unique().tolist())),
               post_selection_best=summaries.loc[summaries.AUROC_MEAN.idxmax(),['FAMILY','REPRESENTATION','AUROC_MEAN']].to_dict(),
               inputs_sha256=inputs)
    (OUTPUT/'AUDIT.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:v for k,v in audit.items() if k!='inputs_sha256'},indent=2))

if __name__=='__main__': main()
