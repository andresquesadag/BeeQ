"""Build the final X10 comparison with the explicitly identified balanced MLP B.

This is an artifact assembly, never training or selection. Historical campaigns
and the unweighted/A sensitivity controls remain immutable and separate.
"""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from .final_nested_campaign import classification_metrics

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT/'results/campaigns/BEEQ_FINAL_NESTED_STRUCT_IMPL_20260827T144143Z'
BALANCED = ROOT/'results/mlp_sensitivity/full_20261009_v2'
DEFAULT_OUTPUT = ROOT/'results/paper_final_balanced_mlp'
MODELS = ['random_forest','logistic','quantum_angle_product','quantum_iqp_zz_linear','rbf_matched','mlp']
LABELS = ['Random Forest','Logistic Regression','Product QK','IQP-ZZ QK','Matched RBF','MLP balanced B']

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    inputs={}
    def read(base,name):
        p=base/name
        inputs[p.relative_to(ROOT).as_posix()]=sha(p)
        return pd.read_csv(p)
    def combine(original,balanced):
        a=original[original.MODEL!='mlp'].copy()
        a['VARIANT']='original'
        b=balanced[balanced.MODEL=='MLP_balanced_search'].copy()
        b['MODEL']='mlp'; b['VARIANT']='balanced_search_B'
        result=pd.concat([a,b],ignore_index=True)
        assert set(result.MODEL)==set(MODELS)
        return result
    folds=combine(read(ORIGINAL,'03_NESTED_CV/NESTED_FOLD_METRICS.csv'),read(BALANCED,'NESTED_FOLD_METRICS.csv'))
    nested=combine(read(ORIGINAL,'03_NESTED_CV/NESTED_OUTER_OOF_PREDICTIONS.csv'),read(BALANCED,'NESTED_OOF_PREDICTIONS.csv'))
    ext=read(BALANCED,'EXTERNAL_PREDICTIONS.csv')
    holdout=combine(read(ORIGINAL,'05_HOLDOUT/HOLDOUT_PREDICTIONS.csv'),ext[ext.EVALUATION=='historical_holdout'])
    cr8=combine(read(ORIGINAL,'06_EXTERNAL_CR8/CR8_PREDICTIONS.csv'),ext[ext.EVALUATION=='CR8'])
    external=[]; development=[]
    for model in MODELS:
        p=nested[nested.MODEL==model]
        assert len(p)==712 and p.ID.nunique()==712
        np.testing.assert_array_equal(p.PRED,p.SCORE>=p.THRESHOLD)
        f=folds[folds.MODEL==model]
        assert set(f.OUTER_FOLD)=={1,2,3,4,5}
        for fold,g in p.groupby('OUTER_FOLD'):
            row=f[f.OUTER_FOLD==fold].iloc[0]
            got=classification_metrics(g.LABEL.to_numpy(int),g.SCORE.to_numpy(),float(g.THRESHOLD.iloc[0]))
            for key,value in got.items():
                np.testing.assert_allclose(value,row[key.upper()],atol=1e-12,rtol=0)
        y=p.LABEL.to_numpy(int); pred=p.PRED.to_numpy(int)
        tp=int(((y==1)&(pred==1)).sum()); fn=int(((y==1)&(pred==0)).sum())
        tn=int(((y==0)&(pred==0)).sum()); fp=int(((y==0)&(pred==1)).sum())
        denominator=float((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))**.5
        development.append(dict(MODEL=model,VARIANT=p.VARIANT.iloc[0],AUROC_mean=f.AUROC.mean(),AUROC_sd=f.AUROC.std(ddof=1),
                                AUPRC_mean=f.AUPRC.mean(),AUPRC_sd=f.AUPRC.std(ddof=1),
                                POOLED_BA=(tp/(tp+fn)+tn/(tn+fp))/2,
                                POOLED_MCC=(tp*tn-fp*fn)/denominator if denominator else 0,
                                TP=tp,FN=fn,TN=tn,FP=fp))
        for evaluation,frame,n in [('historical_holdout',holdout,181),('CR8',cr8,8)]:
            g=frame[frame.MODEL==model]
            assert len(g)==n and g.ID.nunique()==n and g.THRESHOLD.nunique()==1
            np.testing.assert_array_equal(g.PRED,g.SCORE>=g.THRESHOLD)
            metrics=classification_metrics(g.LABEL.to_numpy(int),g.SCORE.to_numpy(),float(g.THRESHOLD.iloc[0]))
            external.append(dict(MODEL=model,VARIANT=g.VARIANT.iloc[0],EVALUATION=evaluation,
                                 THRESHOLD=float(g.THRESHOLD.iloc[0]),**{k.upper():v for k,v in metrics.items()}))
    dev=pd.DataFrame(development); external=pd.DataFrame(external)
    # These constraints catch accidentally importing the unweighted baseline.
    b=external[(external.MODEL=='mlp')&(external.EVALUATION=='historical_holdout')].iloc[0]
    assert (b.TP,b.FP)==(13,22) and abs(b.AUROC-.48206555349412494)<1e-14
    bc=cr8[cr8.MODEL=='mlp'].set_index('name')
    assert tuple(bc.loc[['Isocycloseram','Ethiprole','Fluoxapiprolin','Florylpicoxamid'],'PRED'])==(1,0,1,1)
    for name,frame in [('DEVELOPMENT_SUMMARY',dev),('NESTED_FOLD_METRICS',folds),('NESTED_OOF_PREDICTIONS',nested),
                       ('EXTERNAL_METRICS',external),('HOLDOUT_PREDICTIONS',holdout),('CR8_PREDICTIONS',cr8)]:
        frame.to_csv(output/(name+'.csv'),index=False,lineterminator='\n')
    selection=read(ORIGINAL,'04_FINAL_SELECTION/FINAL_THRESHOLDS.csv')
    final_path=BALANCED/'FINAL_SELECTIONS.json'
    inputs[final_path.relative_to(ROOT).as_posix()]=sha(final_path)
    final=next(s for s in json.loads(final_path.read_text()) if s['variant']=='MLP_balanced_search')
    models={m:{'source_campaign':ORIGINAL.relative_to(ROOT).as_posix(),
               'threshold':float(selection[selection.MODEL==m].THRESHOLD.iloc[0]),'variant':'original'} for m in MODELS if m!='mlp'}
    models['mlp']={'artifact':(BALANCED/final['artifact']).relative_to(ROOT).as_posix(),
                   'sha256':final['artifact_sha256'],'threshold':final['threshold'],'params':final['params'],
                   'variant':'balanced_search_B','retrospective':True}
    (output/'MODELS.json').write_text(json.dumps(models,indent=2)+'\n',encoding='utf-8',newline='\n')
    fig,axes=plt.subplots(1,2,figsize=(11,4.6),layout='constrained')
    for ax,metric in zip(axes,['AUROC','AUPRC']):
        for i,model in enumerate(MODELS):
            f=folds[folds.MODEL==model][metric]
            h=external[(external.MODEL==model)&(external.EVALUATION=='historical_holdout')][metric].iloc[0]
            ax.scatter(f,np.full(len(f),i),s=18,color='#b97f17',alpha=.8)
            ax.errorbar(f.mean(),i,xerr=f.std(ddof=1),fmt='o',mfc='white',mec='#173b50',ecolor='#173b50',capsize=3)
            ax.scatter([h],[i],marker='x',s=55,color='#b2463a',zorder=4)
        ax.set(yticks=range(6),yticklabels=LABELS,xlabel=metric,xlim=(.25,.95))
        ax.invert_yaxis(); ax.grid(axis='x',alpha=.2)
        if metric=='AUROC': ax.axvline(.5,color='gray',ls=':',lw=1)
    fig.suptitle('Final X10 comparison: balanced MLP B; retrospective extension')
    fig.get_layout_engine().set(rect=(0,.08,1,.90))
    fig.legend(handles=[Line2D([],[],marker='o',ls='',color='#b97f17',label='Outer fold'),
                        Line2D([],[],marker='o',mfc='white',color='#173b50',label='Mean +/- sample SD'),
                        Line2D([],[],marker='x',ls='',color='#b2463a',label='Historical holdout')],
               loc='lower center',ncol=3,frameon=False)
    fig.savefig(output/'PERFORMANCE.png',dpi=180)
    plt.close(fig)
    (output/'PROVENANCE.json').write_text(json.dumps({'assembly_only':True,'inputs':inputs,
        'mlp_variant':'MLP_balanced_search','historical_campaigns_unchanged':True,
        'warning':'Paper holdout AUROC 0.462 belongs to the original MLP; balanced B is 0.482066.'},indent=2)+'\n',encoding='utf-8',newline='\n')
    manifest=[dict(file=p.name,sha256=sha(p)) for p in sorted(output.iterdir()) if p.is_file() and p.name!='MANIFEST.csv']
    pd.DataFrame(manifest).to_csv(output/'MANIFEST.csv',index=False,lineterminator='\n')
    return dev,external

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--check',action='store_true',help='Reassemble into a temporary directory and compare all bytes')
    args=parser.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            build(tmp)
            expected={p.name for p in Path(tmp).iterdir()}
            actual={p.name for p in args.output_dir.iterdir()}
            assert expected==actual, (expected,actual)
            for name in expected:
                assert sha(Path(tmp)/name)==sha(args.output_dir/name),name
        print('All final-result artifacts reproduced exactly; no training performed.')
    else:
        build(args.output_dir)
        print(f'Final results written to {args.output_dir}')

if __name__=='__main__':
    main()
