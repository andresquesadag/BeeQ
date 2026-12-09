"""Development-only, fixed-bandwidth IQP order/subset geometry diagnostic."""
from pathlib import Path
import json
import hashlib
from itertools import combinations
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from .config import X10_FEATURES
from .quantum_feature_maps import iqp_zz_linear_statevectors

ROOT=Path(__file__).resolve().parents[1]
RANKED=('n_OP','MolLogP','NumHDonors','NumRotatableBonds','TPSA_SP',
        'sasa002_frac_polar_hetero_only','NumAromaticRings','MolWt','nHalogen','LiPHEX_prediction')

def centered(k):
    return k-k.mean(0)[None,:]-k.mean(1)[:,None]+k.mean()

def main():
    out=ROOT/'results/iqp_geometry_control'
    out.mkdir(parents=True,exist_ok=True)
    frame=pd.read_csv(ROOT/'data/official/train_RDKitFixed.csv')
    orders={'original10':tuple(X10_FEATURES),'reordered10':RANKED,'ranked6':RANKED[:6],
            'same6_original_order':tuple(f for f in X10_FEATURES if f in RANKED[:6])}
    matrices={}; stats=[]; edges=[]
    with threadpool_limits(limits=1):
        for name,features in orders.items():
            z=StandardScaler().fit_transform(frame.loc[:,features].to_numpy(float))
            states=iqp_zz_linear_statevectors(z*.125,interaction_strength=1.)
            k=np.abs(states@states.conj().T)**2
            assert np.max(abs(k-k.T))<1e-12 and np.max(abs(np.diag(k)-1))<1e-12
            eig=np.linalg.eigvalsh(k)
            assert eig.min()>-1e-8
            probabilities=np.maximum(eig,0)/eig.clip(min=0).sum()
            p=probabilities[probabilities>0]
            eff=float(np.exp(-(p*np.log(p)).sum()))
            off=k[np.triu_indices(len(k),1)]
            stats.append(dict(VARIANT=name,QUBITS=len(features),STATE_DIMENSION=states.shape[1],
                              SCALE=.125,INTERACTION_STRENGTH=1,EFFECTIVE_RANK=eff,
                              MIN_EIGENVALUE=eig.min(),OFFDIAGONAL_MEAN=off.mean(),OFFDIAGONAL_SD=off.std()))
            matrices[name]=k
            edges.extend(dict(VARIANT=name,LEFT=a,RIGHT=b) for a,b in zip(features,features[1:]))
        rows=[]
        for a,b in combinations(matrices,2):
            x=centered(matrices[a]); y=centered(matrices[b])
            rows.append(dict(LEFT=a,RIGHT=b,CKA=np.sum(x*y)/np.sqrt(np.sum(x*x)*np.sum(y*y)),
                             RELATIVE_FROBENIUS_DELTA=np.linalg.norm(matrices[a]-matrices[b])/np.linalg.norm(matrices[a]),
                             MAX_ABSOLUTE_DELTA=np.max(abs(matrices[a]-matrices[b]))))
    pd.DataFrame(stats).to_csv(out/'GEOMETRY.csv',index=False)
    pd.DataFrame(rows).to_csv(out/'PAIRWISE.csv',index=False)
    pd.DataFrame(edges).to_csv(out/'EDGES.csv',index=False)
    np.savez_compressed(out/'GRAM_MATRICES.npz',ID=frame.ID.to_numpy(),**matrices)
    (out/'PROTOCOL.json').write_text(json.dumps(dict(features=orders,n=712,scale=.125,interaction_strength=1.,
        input_sha256=hashlib.sha256((ROOT/'data/official/train_RDKitFixed.csv').read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope='Post hoc Development geometry, not predictive evaluation; no labels read by this script.',
        caveat='Scale is historical supervised-selected; fixed feature ranking was observed on full Development.',
        same6_original_order='Untrained diagnostic only: separates order effect within the same selected subset.'),indent=2),encoding='utf-8',newline='\n')
    pd.DataFrame([dict(file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                  for p in sorted(out.iterdir()) if p.name!='MANIFEST.csv']).to_csv(out/'MANIFEST.csv',index=False,lineterminator='\n')
    print(pd.DataFrame(rows).to_string(index=False))

if __name__=='__main__':
    main()
