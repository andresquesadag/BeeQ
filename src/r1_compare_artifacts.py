"""Compare scientific R1 payloads, including parameter/feature identities."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd

FILES={
 'NESTED_SUMMARY':['FAMILY','REPRESENTATION'],
 'NESTED_FOLD_METRICS':['FAMILY','REPRESENTATION','OUTER_FOLD'],
 'NESTED_OOF_PREDICTIONS':['FAMILY','REPRESENTATION','ID'],
 'EXTERNAL_METRICS':['FAMILY','REPRESENTATION','EVALUATION'],
 'EXTERNAL_PREDICTIONS':['FAMILY','REPRESENTATION','EVALUATION','ID'],
 'SELECTED_PARAMS':['FAMILY','REPRESENTATION','SCOPE'],
 'HPO_CANDIDATES':['FAMILY','REPRESENTATION','SCOPE','CANDIDATE','C']}

def canonical(v):
    if pd.isna(v):return '<missing>'
    s=str(v)
    if s.startswith(('[','{')):
        try:return json.dumps(json.loads(s),sort_keys=True,separators=(',',':'))
        except (ValueError,TypeError):pass
    return s

def compare(left,rights,output):
    left=Path(left);rights=[Path(v) for v in rights];output=Path(output)
    result=[]
    for name,keys in FILES.items():
        a=pd.read_csv(left/f'{name}.csv');b=pd.concat([pd.read_csv(r/f'{name}.csv') for r in rights],ignore_index=True)
        assert not a.duplicated(keys).any() and not b.duplicated(keys).any(),name
        a=a.set_index(keys).sort_index();b=b.set_index(keys).sort_index()
        assert a.index.equals(b.index),name
        for col in sorted(set(a.columns)&set(b.columns)):
            if pd.api.types.is_numeric_dtype(a[col]) and pd.api.types.is_numeric_dtype(b[col]):
                av=a[col].to_numpy(float);bv=b[col].to_numpy(float)
                same_nan=np.array_equal(np.isnan(av),np.isnan(bv));f=np.isfinite(av)&np.isfinite(bv)
                error=float(np.max(abs(av[f]-bv[f]))) if f.any() else 0.
                ok=bool(same_nan and error<=1e-12)
                result.append(dict(FILE=name,COLUMN=col,ROWS=len(a),KIND='numeric',MAX_ERROR=error,PASS=ok))
            else:
                matches=a[col].map(canonical).to_numpy()==b[col].map(canonical).to_numpy()
                result.append(dict(FILE=name,COLUMN=col,ROWS=len(a),KIND='identity',MISMATCHES=int((~matches).sum()),PASS=bool(matches.all())))
    output.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(result).to_csv(output.with_suffix('.csv'),index=False,lineterminator='\n')
    payload=dict(status='passed' if all(r['PASS'] for r in result) else 'failed',left=str(left),right=[str(v) for v in rights],
                 compared_columns=len(result),numeric_tolerance=1e-12,
                 max_numeric_error=max(r.get('MAX_ERROR',0) for r in result),
                 categorical_mismatches=sum(r.get('MISMATCHES',0) for r in result),
                 scope='Common scientific columns only; new audit-only columns are validated separately.')
    output.write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8',newline='\n')
    assert payload['status']=='passed',payload
    return payload

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--left',type=Path,required=True)
    p.add_argument('--right',type=Path,nargs='+',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(compare(a.left,a.right,a.output),indent=2))
