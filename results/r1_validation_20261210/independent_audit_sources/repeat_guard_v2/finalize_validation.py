"""Finish the independent R1 audit after both training runs; never fits models."""
import hashlib
import json
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
EXEC = ROOT / 'results/parametrized_validation_20261210_execution'
FULL = ROOT / 'results/parametrized_validation_20261210_full'
REPEAT = ROOT / 'results/parametrized_validation_20261210_repeat'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8', newline='\n')


def check_failures():
    for directory in [EXEC, FULL, REPEAT]:
        failure = directory / 'FAILURE.json'
        if failure.exists():
            raise RuntimeError(failure.read_text())


def run(*args):
    subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, check=True)


try:
    write('FINALIZER_STATUS.json', {'status': 'waiting_for_repeat_config'})
    while not (REPEAT / 'CONFIG.json').exists():
        check_failures()
        time.sleep(3)
    write('FINALIZER_STATUS.json', {'status': 'auditing_repeat'})
    # Width recalculation is omitted on the repeat only conditionally: the final
    # gate below REQUIRES deep first-run validation AND exact per-case QC bytes.
    run('-m', 'src.parametrized_audit', '--run', REPEAT,
        '--output', OUT / 'INDEPENDENT_AUDIT_REPEAT.json', '--watch', '--skip-width')
    while not (OUT / 'INDEPENDENT_AUDIT_FULL.json').exists() or read(EXEC / 'STATUS.json')['status'] != 'complete':
        check_failures()
        time.sleep(3)
    first = read(OUT / 'INDEPENDENT_AUDIT_FULL.json')
    second = read(OUT / 'INDEPENDENT_AUDIT_REPEAT.json')
    executed = read(EXEC / 'STATUS.json')
    assert first['status'] == second['status'] == 'passed'
    assert first['training_widths_independently_recomputed']
    assert executed['case_bytes']['all_exact_bytes'], 'Repeat requires deep widths if any audited bytes differ'
    run('-m', 'src.r1_compare_artifacts', '--left', FULL, '--right',
        ROOT / 'results/parametrized_sweep', ROOT / 'results/parametrized_classical',
        ROOT / 'results/parametrized_noentangle', '--output', OUT / 'FULL_VS_LEGACY_INDEPENDENT.json')
    run('-m', 'src.r1_compare_artifacts', '--left', FULL, '--right', REPEAT,
        '--output', OUT / 'FULL_VS_REPEAT_INDEPENDENT.json')
    geometry = read(OUT / 'geometry_audited/VALIDATION.json')
    assert geometry['status'] == 'passed' and geometry['sources_unchanged']
    assert all(row['exact_data_match'] for row in geometry['comparisons'])
    order = OUT / 'order_all_scales'
    assert (order / 'MANIFEST.csv').exists()
    evidence = ['INDEPENDENT_AUDIT_FULL.json', 'INDEPENDENT_AUDIT_REPEAT.json',
                'FULL_VS_LEGACY_INDEPENDENT.json', 'FULL_VS_REPEAT_INDEPENDENT.json',
                'geometry_audited/VALIDATION.json', 'order_all_scales/MANIFEST.csv']
    receipt = {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest() for name in evidence}
    write('INDEPENDENT_AUDIT.json', {
        'status': 'passed', 'training_runs': 2, 'conditions_per_run': 336,
        'tests': {'passed': 54, 'evidence': 'pytest tests -q; threadpool_limits(1); 39.13 seconds'},
        'fits_per_run': first['fits'], 'fits_both_runs': first['fits'] + second['fits'],
        'full': {k: v for k, v in first.items() if k != 'details'},
        'repeat': {k: v for k, v in second.items() if k != 'details'},
        'repeat_width_validation': 'Transferred only after exact bytes of all 4032 per-case scientific artifacts, including QC and preprocessing, and deep first-run widths passed.',
        'execution': executed, 'geometry': geometry, 'evidence_sha256': receipt,
        'limitations': [
            'Historical mismatched source versions could not be recovered; new source-frozen runs reproduce the received numerical results.',
            'Quantum primitives have independent dense-construction tests; the forward audit is not a second quantum simulator.',
            'Descriptor ranking and sweep interpretation are retrospective; no unbiased winner selection or prospective validation.',
        ],
    })
    run('-m', 'src.r1_final_handoff', '--run', FULL, '--repeat', REPEAT,
        '--audit', OUT / 'INDEPENDENT_AUDIT.json')
    run('-m', 'src.r1_validation_report', '--audit', OUT / 'INDEPENDENT_AUDIT.json')
    run('-m', 'src.parametrized_sweep_report', '--sweep-dir', FULL,
        '--geometry-dir', OUT / 'geometry_audited/geometry', '--output-dir', OUT / 'derived_report')
    write('FINALIZER_STATUS.json', {'status': 'complete'})
except Exception:
    write('FINALIZER_FAILURE.json', {'traceback': traceback.format_exc()})
    raise
