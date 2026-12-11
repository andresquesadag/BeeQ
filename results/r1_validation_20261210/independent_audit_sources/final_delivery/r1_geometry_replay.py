"""Replay R1 geometry and ablations with immutable source receipts."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import pandas as pd
from .parametrized_geometry import run as geometry_run
from .parametrized_ablation import run as ablation_run

ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--jobs',type=int,default=3)
    args=p.parse_args();out=args.output_dir;out.mkdir(parents=True,exist_ok=False)
    names=['src/r1_geometry_replay.py','src/parametrized_geometry.py','src/parametrized_ablation.py',
           'src/parametrized_kernels.py','src/parametrized_sweep.py','src/parametrized_artifacts.py',
           'src/quantum_feature_maps.py','src/iqp_exploration.py','src/kernels.py','src/config.py','src/final_nested_campaign.py']
    hashes={name:sha(ROOT/name) for name in names}
    for name in names:
        dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
    (out/'SOURCE_RECEIPT.json').write_text(json.dumps(dict(source_hashes=hashes,input_sha256=sha(ROOT/'data/official/train_RDKitFixed.csv')),indent=2),encoding='utf-8',newline='\n')
    geometry_run(out/'geometry',jobs=args.jobs);ablation_run(out/'ablation',jobs=args.jobs)
    comparisons=[]
    for folder,old,files in [('geometry','parametrized_geometry',['GEOMETRY.csv','PAIRWISE_ANCHOR_CKA.csv','ARM_REPRESENTATION_MAP.csv']),
                             ('ablation','parametrized_ablation',['ABLATION_PAIRS.csv','ABLATION_DIGEST.csv'])]:
        for name in files:
            a=pd.read_csv(ROOT/'results'/old/name);b=pd.read_csv(out/folder/name)
            pd.testing.assert_frame_equal(a,b,check_exact=True)
            comparisons.append(dict(file=folder+'/'+name,rows=len(a),exact_data_match=True))
    for name,h in hashes.items():assert sha(ROOT/name)==h,name
    (out/'VALIDATION.json').write_text(json.dumps(dict(status='passed',sources_unchanged=True,comparisons=comparisons),indent=2),encoding='utf-8',newline='\n')
    pd.DataFrame([dict(file=f.relative_to(out).as_posix(),sha256=sha(f),bytes=f.stat().st_size)
                  for f in sorted(out.rglob('*')) if f.is_file()]).to_csv(out/'MANIFEST.csv',index=False,lineterminator='\n')
    print('Geometry and ablations replayed exactly with unchanged captured sources.',flush=True)

if __name__=='__main__':main()
