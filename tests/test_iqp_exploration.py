"""Physical and protocol controls for IQP topology/dimension exploration."""
import numpy as np
import pandas as pd
from pathlib import Path
import json
import hashlib
import pickle

from src.config import OUTER_FOLDS
from src.final_nested_campaign import frozen_outer_splits, inner_splits
from src.kernels import fidelity_kernel, rbf_kernel
from src.quantum_feature_maps import angle_product_statevectors, iqp_zz_linear_statevectors

ROOT = Path(__file__).resolve().parents[1]


def audit_run(run):
    """Independent artifact checks; callable for arbitrary completed run paths."""
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import roc_auc_score, average_precision_score, matthews_corrcoef
    run = Path(run)
    status = json.loads((run / 'STATUS.json').read_text())
    assert status['status'] == 'complete'
    config = json.loads((run / 'CONFIG.json').read_text())
    assert config['retrospective'] and not config['feature_selection_nested']
    for row in pd.read_csv(run / 'MANIFEST_SHA256.csv').itertuples():
        assert hashlib.sha256((run / row.file).read_bytes()).hexdigest() == row.sha256
    for name, value in json.loads((run / 'DEVELOPMENT_FREEZE.json').read_text())['hashes'].items():
        assert hashlib.sha256((run / name).read_bytes()).hexdigest() == value
    train = pd.read_csv(ROOT / 'data/official/train_RDKitFixed.csv')
    by_id = train.set_index('ID')
    outer = frozen_outer_splits(train)
    pre = pd.read_csv(run / 'PREPROCESSING_AUDIT.csv')
    for row in pre.itertuples():
        features = json.loads(row.FEATURES)
        assert features == config['variants'][row.VARIANT]
        tr, va = json.loads(row.TRAIN_IDS), json.loads(row.VALIDATION_IDS)
        assert len(tr) == len(set(tr)) and not set(tr) & set(va)
        if row.SCOPE == 'final_fit':
            assert set(tr) == set(train.ID) and not va
        elif row.SCOPE.startswith('final_'):
            a, b = outer[int(row.FOLD)-1]
            assert set(tr) == set(train.iloc[a].ID) and set(va) == set(train.iloc[b].ID)
        else:
            fold = int(row.SCOPE.split('_')[1])
            a, b = outer[fold-1]
            if row.SCOPE.endswith('_fit'):
                assert set(tr) == set(train.iloc[a].ID) and not va
            else:
                ia, ib = inner_splits(train, a, fold)[int(row.FOLD)-1]
                assert set(tr) == set(train.iloc[a[ia]].ID) and set(va) == set(train.iloc[a[ib]].ID)
        if va:
            assert not set(by_id.loc[tr].BUTINA_CLUSTER_ID) & set(by_id.loc[va].BUTINA_CLUSTER_ID)
        scaler = StandardScaler().fit(by_id.loc[tr, features].to_numpy(float))
        np.testing.assert_allclose(scaler.mean_, json.loads(row.SCALER_MEAN), atol=1e-12, rtol=0)
        np.testing.assert_allclose(scaler.scale_, json.loads(row.SCALER_SCALE), atol=1e-12, rtol=0)

    def check_metrics(g, expected):
        y = g.LABEL.to_numpy(int); s = g.SCORE.to_numpy(float); p = g.PRED.to_numpy(int)
        assert len(g) == g.ID.nunique() and np.isfinite(s).all() and g.THRESHOLD.nunique() == 1
        np.testing.assert_array_equal(p, s >= g.THRESHOLD.iloc[0])
        tp = int(((y == 1) & (p == 1)).sum()); fn = int(((y == 1) & (p == 0)).sum())
        tn = int(((y == 0) & (p == 0)).sum()); fp = int(((y == 0) & (p == 1)).sum())
        values = dict(AUROC=roc_auc_score(y,s), AUPRC=average_precision_score(y,s),
                      MCC=matthews_corrcoef(y,p), BALANCED_ACCURACY=(tp/(tp+fn)+tn/(tn+fp))/2,
                      SENSITIVITY=tp/(tp+fn), SPECIFICITY=tn/(tn+fp), TP=tp,FN=fn,TN=tn,FP=fp)
        for key, value in values.items():
            np.testing.assert_allclose(value, expected[key], atol=1e-13, rtol=0)
    predictions = pd.read_csv(run / 'NESTED_OOF_PREDICTIONS.csv')
    metrics = pd.read_csv(run / 'NESTED_FOLD_METRICS.csv')
    for (model, fold), group in predictions.groupby(['MODEL','OUTER_FOLD']):
        assert set(group.ID) == set(train[train.STRICT_CV_FOLD == fold].ID)
        np.testing.assert_array_equal(group.LABEL,by_id.loc[group.ID].LABEL)
        expected = metrics[(metrics.MODEL == model) & (metrics.OUTER_FOLD == fold)].iloc[0]
        check_metrics(group, expected)
    external = pd.read_csv(run / 'EXTERNAL_PREDICTIONS.csv')
    em = pd.read_csv(run / 'EXTERNAL_METRICS.csv')
    for (model, scope), group in external.groupby(['MODEL','EVALUATION']):
        assert len(group) == {'historical_holdout':181,'CR8':8}[scope]
        official_name = 'test_RDKitFixed.csv' if scope == 'historical_holdout' else 'ExternalFinal_RDKitFixed.csv'
        official = pd.read_csv(ROOT / 'data/official' / official_name).set_index('ID')
        assert set(group.ID) == set(official.index)
        np.testing.assert_array_equal(group.LABEL,official.loc[group.ID].LABEL)
        expected = em[(em.MODEL == model) & (em.EVALUATION == scope)].iloc[0]
        check_metrics(group, expected)
    th = pd.read_csv(run / 'THRESHOLD_OOF_PREDICTIONS.csv')
    for (model,scope), group in th.groupby(['MODEL','SCOPE']):
        expected_ids = set(train.ID) if scope == 'final_threshold' else set(train[train.STRICT_CV_FOLD != int(scope.split('_')[1])].ID)
        assert set(group.ID) == expected_ids and group.ID.nunique() == len(group)
        np.testing.assert_array_equal(group.LABEL,by_id.loc[group.ID].LABEL)
        y = group.LABEL.to_numpy(int); score = group.SCORE.to_numpy(float)
        candidates = np.r_[np.unique(score),np.nextafter(score.max(),np.inf)]
        def rank(t):
            p = score >= t
            tp = ((y==1)&p).sum(); fp = ((y==0)&p).sum()
            fn = ((y==1)&~p).sum(); tn = ((y==0)&~p).sum()
            denominator = float((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))**.5
            mcc = (float(tp)*tn-float(fp)*fn)/denominator if denominator else 0.
            return -mcc,-(tp/(tp+fn)+tn/(tn+fp))/2,abs(t),t
        chosen = min(candidates,key=rank)
        assert group.THRESHOLD.nunique() == 1
        np.testing.assert_allclose(chosen,group.THRESHOLD.iloc[0],atol=1e-14,rtol=0)
    # Reconstruct fidelities directly from the physics helper, without runner's
    # matrix-construction wrapper; verify that saved SVCs give saved scores.
    from threadpoolctl import threadpool_limits
    selections = json.loads((run / 'FINAL_SELECTIONS.json').read_text())
    hpo = pd.read_csv(run / 'HPO_CANDIDATES.csv')
    for (variant, scope), candidates in hpo.groupby(['VARIANT','SCOPE']):
        assert len(candidates) == 16
        winner = candidates.sort_values(['AUROC_MEAN','CANDIDATE','C'], ascending=[False,True,True]).iloc[0]
        expected_params = dict(C=float(winner.C), **json.loads(winner.PARAMS))
        if scope == 'final_hpo':
            selected = next(s for s in selections if s['MODEL'] == variant)
            assert selected['PARAMS'] == expected_params
        else:
            fold = int(scope.split('_')[1])
            selected_row = metrics[(metrics.MODEL == variant) & (metrics.OUTER_FOLD == fold)].iloc[0]
            assert json.loads(selected_row.PARAMS) == expected_params
    fits = pd.read_csv(run / 'FIT_AUDIT.csv')
    qc = pd.read_csv(run / 'KERNEL_QC.csv')
    assert (fits.FIT_STATUS == 0).all() and (fits.WARNINGS == 0).all() and qc.PASS.all()
    reference = ROOT / 'results/campaigns/BEEQ_FINAL_NESTED_STRUCT_IMPL_20260827T144143Z'
    for new,oldpath in [(predictions,'03_NESTED_CV/NESTED_OUTER_OOF_PREDICTIONS.csv'),
                        (external[external.EVALUATION == 'historical_holdout'],'05_HOLDOUT/HOLDOUT_PREDICTIONS.csv'),
                        (external[external.EVALUATION == 'CR8'],'06_EXTERNAL_CR8/CR8_PREDICTIONS.csv')]:
        saved = new[new.MODEL == 'original10'].sort_values('ID')
        old = pd.read_csv(reference / oldpath)
        old = old[old.MODEL == 'quantum_iqp_zz_linear'].sort_values('ID')
        np.testing.assert_array_equal(saved.ID,old.ID)
        np.testing.assert_allclose(saved.SCORE,old.SCORE,atol=1e-10,rtol=0)
        np.testing.assert_allclose(saved.THRESHOLD,old.THRESHOLD,atol=1e-10,rtol=0)
        np.testing.assert_array_equal(saved.PRED,old.PRED)
    rescored = 0
    with threadpool_limits(limits=1):
        for selected in selections:
            bundle = pickle.loads((run / selected['ARTIFACT']).read_bytes())
            assert bundle.classifier.class_weight == 'balanced'
            assert bundle.classifier.random_state == config['seed']
            assert bundle.classifier.fit_status_ == 0
            assert bundle.threshold == selected['THRESHOLD']
            params = selected['PARAMS']; features = selected['FEATURES']
            states = iqp_zz_linear_statevectors(bundle.train_scaled * params['feature_scale'],
                                               interaction_strength=params['interaction_strength'])
            reference_gram = np.load(run / (selected['MODEL'] + '_GRAM.npy'))
            np.testing.assert_allclose(fidelity_kernel(states), reference_gram, atol=2e-14, rtol=0)
            for evaluation, filename in [('historical_holdout','test_RDKitFixed.csv'),('CR8','ExternalFinal_RDKitFixed.csv')]:
                frame = pd.read_csv(ROOT / 'data/official' / filename)
                transformed = bundle.scaler.transform(frame[features].to_numpy(float))
                external_states = iqp_zz_linear_statevectors(transformed * params['feature_scale'],
                                                            interaction_strength=params['interaction_strength'])
                scores = bundle.classifier.decision_function(fidelity_kernel(external_states, states))
                saved = external[(external.MODEL == selected['MODEL']) & (external.EVALUATION == evaluation)].set_index('ID').loc[frame.ID]
                np.testing.assert_allclose(scores, saved.SCORE, atol=1e-10, rtol=0)
                np.testing.assert_array_equal(scores >= bundle.threshold, saved.PRED)
                rescored += len(frame)
    return dict(preprocessing_rows=len(pre), nested_prediction_rows=len(predictions),
                external_prediction_rows=len(external), metric_rows=len(metrics)+len(em),
                threshold_pools=th.groupby(['MODEL','SCOPE']).ngroups, independently_rescored_external=rescored,
                hpo_scope_winners_verified=hpo.groupby(['VARIANT','SCOPE']).ngroups, fits_verified=len(fits))


def inputs():
    return np.random.default_rng(7803).normal(size=(19, 10)) * 0.35


def gram(x, strength=1.0):
    return fidelity_kernel(iqp_zz_linear_statevectors(x, interaction_strength=strength))


def test_product_and_isotropic_rbf_are_permutation_controls():
    x = inputs()
    order = [7, 0, 3, 4, 2, 9, 5, 1, 6, 8]
    np.testing.assert_allclose(
        fidelity_kernel(angle_product_statevectors(x)),
        fidelity_kernel(angle_product_statevectors(x[:, order])), atol=2e-15, rtol=0)
    np.testing.assert_allclose(rbf_kernel(x, gamma=.3), rbf_kernel(x[:, order], gamma=.3), atol=2e-15, rtol=0)


def test_iqp_chain_reversal_is_relabelling_not_a_new_kernel():
    x = inputs()
    np.testing.assert_allclose(gram(x), gram(x[:, ::-1]), atol=2e-15, rtol=0)


def test_nonautomorphism_changes_iqp_only_when_zz_is_present():
    x = inputs()
    order = [7, 0, 3, 4, 2, 9, 5, 1, 6, 8]
    assert np.max(np.abs(gram(x) - gram(x[:, order]))) > 1e-4
    np.testing.assert_allclose(gram(x, 0), gram(x[:, order], 0), atol=2e-15, rtol=0)


def test_six_qubits_are_normalized_fidelity_psd_with_consistent_cross_kernel():
    x = inputs()[:, :6]
    states = iqp_zz_linear_statevectors(x)
    assert states.shape == (19, 64)
    np.testing.assert_allclose(np.linalg.norm(states, axis=1), 1, atol=1e-15, rtol=0)
    kernel = fidelity_kernel(states)
    np.testing.assert_allclose(kernel, kernel.T, atol=1e-15, rtol=0)
    np.testing.assert_allclose(np.diag(kernel), 1, atol=1e-15, rtol=0)
    assert np.linalg.eigvalsh(kernel).min() > -1e-12
    np.testing.assert_allclose(fidelity_kernel(states[:11], states[11:]), kernel[:11, 11:], atol=1e-15, rtol=0)


def test_original_outer_and_inner_cluster_memberships_are_reusable():
    train = pd.read_csv(ROOT / 'data/official/train_RDKitFixed.csv')
    outer = frozen_outer_splits(train)
    seen = []
    for fold, (tr, va) in zip(OUTER_FOLDS, outer):
        assert set(train.iloc[va].STRICT_CV_FOLD) == {fold}
        assert not set(train.iloc[tr].BUTINA_CLUSTER_ID) & set(train.iloc[va].BUTINA_CLUSTER_ID)
        assert len(tr) + len(va) == len(train)
        inner = inner_splits(train, tr, fold)
        assert len(inner) == 4
        covered = []
        for local_tr, local_va in inner:
            assert not set(train.iloc[tr[local_tr]].BUTINA_CLUSTER_ID) & set(train.iloc[tr[local_va]].BUTINA_CLUSTER_ID)
            assert set(local_tr) | set(local_va) == set(range(len(tr)))
            covered.extend(local_va)
        assert sorted(covered) == list(range(len(tr)))
        seen.extend(va)
    assert sorted(seen) == list(range(len(train)))


def test_completed_iqp_bundle_has_audited_metrics_local_scaling_and_thresholds():
    result = audit_run(ROOT / 'results/iqp_exploration/full_20261208_repeat')
    assert result['nested_prediction_rows'] == 2136
    assert result['external_prediction_rows'] == result['independently_rescored_external'] == 567
    assert result['threshold_pools'] == result['hpo_scope_winners_verified'] == 18
    assert result['fits_verified'] == 1293
