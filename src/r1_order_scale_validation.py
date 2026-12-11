"""Read-only scientific check: same-feature ordering effects at every R1 scale.

No model fitting or hyperparameter/threshold selection. The comparisons extend
the old anchor-only CKA table; they do not constitute new predictive conditions.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from .config import X10_FEATURES
from .iqp_exploration import RANKED_FEATURES
from .parametrized_kernels import EncoderSpec,kernel_matrices

ROOT=Path(__file__).resolve().parents[1]

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def cka(a,b):
    a=a-a.mean(0)[None,:]-a.mean(1)[:,None]+a.mean()
    b=b-b.mean(0)[None,:]-b.mean(1)[:,None]+b.mean()
    return float(np.sum(a*b)/np.sqrt(np.sum(a*a)*np.sum(b*b)))

def run(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    inputs=ROOT/'data/official/train_RDKitFixed.csv'
    dependencies=[Path(__file__),ROOT/'src/parametrized_kernels.py',ROOT/'src/quantum_feature_maps.py',ROOT/'src/iqp_exploration.py',ROOT/'src/config.py']
    hashes={p.relative_to(ROOT).as_posix():sha(p) for p in dependencies}
    frame=pd.read_csv(inputs);rows=[]
    families=['iqp_zz','fidelity_reupload','fidelity_noentangle','projected_median','projected_local']
    with threadpool_limits(limits=1):
        for d in range(1,11):
            features=tuple(RANKED_FEATURES[:d]); original=tuple(v for v in X10_FEATURES if v in features)
            z=StandardScaler().fit_transform(frame[list(original)].to_numpy(float))
            index=[original.index(v) for v in features]
            for s in [.125,.25,.5,1.]:
                for family in families:
                    spec=EncoderSpec(family=family,scale=s,layers=2,
                         entangler=family!='fidelity_noentangle',eta=0. if family=='projected_local' else 1.)
                    a=kernel_matrices(spec,z,None)[0]
                    b=kernel_matrices(spec,z[:,index],None)[0]
                    value=cka(a,b)
                    assert np.isfinite(value) and -.00000001<=value<=1.00000001
                    if d<=2 or family=='fidelity_noentangle':
                        np.testing.assert_allclose(a,b,atol=1e-12,rtol=0)
                    rows.append(dict(FAMILY=family,QUBITS=d,SCALE=s,LEFT='ranked_original',RIGHT='ranked',
                         CKA=value,MAX_ABS_DIFFERENCE=float(abs(a-b).max()),
                         RELATIVE_FROBENIUS_DELTA=float(np.linalg.norm(a-b)/np.linalg.norm(a))))
            print(f'Completed d={d}: {len(rows)} same-feature comparisons',flush=True)
    for p in dependencies: assert sha(p)==hashes[p.relative_to(ROOT).as_posix()],str(p)
    pd.DataFrame(rows).to_csv(out/'ORDER_BY_SCALE.csv',index=False,lineterminator='\n')
    (out/'PROVENANCE.json').write_text(json.dumps(dict(n=712,input_sha256=sha(inputs),source_hashes=hashes,
         labels_used=False,models_fitted=0,scope='Post hoc Development geometry; median widths use only this diagnostic Development reference, never an evaluation fold.'),indent=2)+'\n',encoding='utf-8',newline='\n')
    pd.DataFrame([dict(file=p.name,sha256=sha(p)) for p in sorted(out.iterdir())]).to_csv(out/'MANIFEST.csv',index=False,lineterminator='\n')
    print(pd.DataFrame(rows).groupby(['FAMILY','SCALE']).CKA.min().to_string(),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-dir',type=Path,required=True)
    run(p.parse_args().output_dir)
