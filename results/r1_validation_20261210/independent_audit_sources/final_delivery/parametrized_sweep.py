"""Parametrized d = 1..10 sweep of the two proposed kernels under the frozen protocol.

Protocol revision R1 of ``docs/iqp_exploration/PROTOCOL.md``. The frozen IQP
protocol covered three IQP-ZZ conditions; this module keeps every split, model,
selection and threshold rule of that protocol unchanged and widens only the
encoder family and the qubit count:

* 5 frozen outer folds from ``STRICT_CV_FOLD``, 4 inner ``StratifiedGroupKFold``
  splits on ``BUTINA_CLUSTER_ID``;
* ``SVC(kernel='precomputed', class_weight='balanced')``;
* selection by mean inner-fold AUROC, ties broken by candidate then C;
* threshold from the inner out-of-fold scores by the MCC / balanced-accuracy
  tie rule;
* ``StandardScaler`` and the projected kernel's median-heuristic width fitted on
  the training partition of each fit only;
* the historical holdout and CR8 are scored strictly after the Development
  freeze and select nothing.

Three representation arms per qubit count ``d``:

``original``       first ``d`` descriptors of ``X10_FEATURES``;
``ranked``         first ``d`` descriptors of the retrospective ranked order;
``ranked_original``the ranked prefix's descriptor SET, restored to its original
                   relative order, so a set change and an order change can be
                   told apart at every ``d``.

Duplicate endpoints are recorded, never fitted twice: at ``d = 10`` the
``ranked_original`` arm is the ``original`` arm, and at ``d = 1`` it is the
``ranked`` arm.

Every estimate here is exploratory and retrospective. The descriptor ranking and
both external sets were observed before this sweep was designed, so nothing in
this module may be read as a confirmatory result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import pickle
import shutil
import subprocess
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from joblib import Parallel, delayed
from sklearn.metrics import (
    balanced_accuracy_score,
    confusion_matrix,
    matthews_corrcoef,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

from .config import X10_FEATURES
from .final_nested_campaign import (
    EXPECTED_HASHES,
    QUANTUM_CONFIG,
    SEED,
    classification_metrics,
    frozen_outer_splits,
    inner_splits,
    prediction_rows,
)
from .iqp_exploration import RANKED_FEATURES, threshold as select_threshold
from .kernels import centered_kernel_alignment, effective_rank
from .parametrized_artifacts import FrozenParametrizedKernel
from .parametrized_kernels import (
    EncoderSpec,
    distance_diagnostics,
    kernel_matrices,
    observable_features,
    reupload_statevectors,
    squared_distances,
)

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_REVISION = "R1-parametrized-two-kernel-sweep"
SCALES = tuple(float(value) for value in QUANTUM_CONFIG["feature_scales"])
C_VALUES = tuple(float(value) for value in QUANTUM_CONFIG["c_values"])
MAX_QUBITS = len(X10_FEATURES)

#: Declared family grids. Every family keeps the historical four C values, so
#: the candidate count is ``len(specs) * 4``.
FAMILY_SPECS: dict[str, tuple[EncoderSpec, ...]] = {
    # Reference family: the published encoder, now swept over d.
    "iqp_zz": tuple(
        EncoderSpec(family="iqp_zz", scale=s, interaction_strength=1.0) for s in SCALES
    ),
    # Kernel 1 and its two declared controls.
    "fidelity_reupload": tuple(
        EncoderSpec(family="fidelity_reupload", scale=s, layers=2, entangler=True)
        for s in SCALES
    ),
    "fidelity_noentangle": tuple(
        EncoderSpec(family="fidelity_noentangle", scale=s, layers=2, entangler=False)
        for s in SCALES
    ),
    "fidelity_single": tuple(
        EncoderSpec(family="fidelity_single", scale=s, layers=1, entangler=False)
        for s in SCALES
    ),
    # Kernel 2, budget-matched primary: width from the training median heuristic.
    "projected_median": tuple(
        EncoderSpec(family="projected_median", scale=s, eta=1.0, gamma_multiplier=1.0)
        for s in SCALES
    ),
    # Kernel 2 readout ablation: local observables only, same encoder.
    "projected_local": tuple(
        EncoderSpec(family="projected_local", scale=s, eta=0.0, gamma_multiplier=1.0)
        for s in SCALES
    ),
    # Larger-budget width grids, reported separately and never budget-matched.
    "projected_grid_absolute": tuple(
        EncoderSpec(family="projected_grid_absolute", scale=s, eta=1.0, gamma=g)
        for s in SCALES
        for g in (0.1, 1.0, 10.0)
    ),
    "projected_grid_median": tuple(
        EncoderSpec(family="projected_grid_median", scale=s, eta=1.0, gamma_multiplier=m)
        for s in SCALES
        for m in (0.5, 1.0, 2.0)
    ),
    # Does any entangling content survive in the projected readout? With the
    # entangler off the state is a product, so every local expectation is a
    # function of its own descriptor alone and the kernel is a classical
    # trigonometric RBF. If these match the entangled projected families, the
    # readout's margin owes nothing to the circuit's two-qubit structure.
    "projected_local_noentangle": tuple(
        EncoderSpec(
            family="projected_local_noentangle",
            scale=s,
            layers=2,
            entangler=False,
            eta=0.0,
        )
        for s in SCALES
    ),
    "projected_local_single": tuple(
        EncoderSpec(
            family="projected_local_single",
            scale=s,
            layers=1,
            entangler=False,
            eta=0.0,
        )
        for s in SCALES
    ),
    # Purely classical controls. The projected kernel's advantage could come
    # from the quantum state or from its training-only width rule; these two
    # separate those. `rbf_median` applies the identical median heuristic
    # straight to the standardized descriptors, so if it matches
    # `projected_median` then the width rule is what helps, not the circuit.
    # It has no scale parameter, because the median heuristic makes it exactly
    # scale invariant, so its 16 candidates come from four width multipliers.
    "rbf_median": tuple(
        EncoderSpec(family="rbf_median", scale=1.0, gamma_multiplier=m)
        for m in (0.25, 0.5, 1.0, 2.0)
    ),
    # The historical fixed-width classical reference grid.
    "rbf_fixed": tuple(
        EncoderSpec(family="rbf_fixed", scale=1.0, gamma=g)
        for g in QUANTUM_CONFIG["rbf_gamma"]
    ),
}

PRIMARY_FAMILIES = ("iqp_zz", "fidelity_reupload", "projected_median")


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path: Path, obj) -> None:
    Path(path).write_text(
        json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def arm_features(arm: str, n_qubits: int) -> tuple[str, ...]:
    """Descriptor order for one arm at one qubit count."""

    if not 1 <= n_qubits <= MAX_QUBITS:
        raise ValueError(f"n_qubits must be 1..{MAX_QUBITS}")
    if arm == "original":
        return tuple(X10_FEATURES[:n_qubits])
    if arm == "ranked":
        return tuple(RANKED_FEATURES[:n_qubits])
    if arm == "ranked_original":
        chosen = set(RANKED_FEATURES[:n_qubits])
        return tuple(f for f in X10_FEATURES if f in chosen)
    raise ValueError(f"unknown arm: {arm}")


ARMS = ("original", "ranked", "ranked_original")


def representations() -> tuple[list[dict], list[dict]]:
    """Unique descriptor orders plus the arm table that maps onto them.

    Returns ``(unique, mapping)``. ``unique`` holds one record per distinct
    descriptor order, so a duplicated endpoint is fitted exactly once;
    ``mapping`` records every ``(arm, d)`` cell and which representation and
    earlier arm it coincides with.
    """

    unique: list[dict] = []
    mapping: list[dict] = []
    by_features: dict[tuple[str, ...], dict] = {}
    for n_qubits in range(1, MAX_QUBITS + 1):
        for arm in ARMS:
            features = arm_features(arm, n_qubits)
            existing = by_features.get(features)
            if existing is None:
                record = {
                    "REPRESENTATION": f"{arm}_d{n_qubits:02d}",
                    "FIRST_ARM": arm,
                    "QUBITS": n_qubits,
                    "FEATURES": list(features),
                }
                by_features[features] = record
                unique.append(record)
                existing = record
            mapping.append(
                {
                    "ARM": arm,
                    "QUBITS": n_qubits,
                    "REPRESENTATION": existing["REPRESENTATION"],
                    "DUPLICATE_OF_ARM": (
                        existing["FIRST_ARM"] if existing["FIRST_ARM"] != arm else ""
                    ),
                    "FEATURES": json.dumps(list(features)),
                }
            )
    return unique, mapping


def _state_key(spec: EncoderSpec) -> tuple:
    """Specs sharing this key share their statevectors and observable summary."""

    return (
        spec.family.split("_")[0],
        spec.scale,
        spec.layers,
        spec.entangler,
        spec.edge_mode,
        spec.eta,
        spec.interaction_strength,
    )


def grouped_matrices(
    specs: tuple[EncoderSpec, ...], train: np.ndarray, evaluate: np.ndarray | None
):
    """Gram and cross matrices for several specs, sharing all reusable work.

    Statevectors and the observable summary are built once per distinct encoder;
    only the Gaussian width varies inside a group, and it only reshapes an
    already computed squared-distance matrix.
    """

    groups: dict[tuple, list[tuple[int, EncoderSpec]]] = {}
    for index, spec in enumerate(specs):
        groups.setdefault(_state_key(spec), []).append((index, spec))

    for members in groups.values():
        head = members[0][1]
        if not head.family.startswith("projected"):
            for index, spec in members:
                gram, cross, diagnostics = kernel_matrices(spec, train, evaluate)
                yield index, spec, gram, cross, diagnostics
            continue

        n_qubits = train.shape[1]
        edges = head.edges(n_qubits)
        states = reupload_statevectors(
            train,
            scale=head.scale,
            layers=head.layers,
            edges=edges,
            entangler=head.entangler,
        )
        train_v = observable_features(
            states, n_qubits=n_qubits, edges=edges, eta=head.eta
        )
        train_d2 = squared_distances(train_v)
        measured = distance_diagnostics(train_d2)
        base = measured["MEDIAN_HEURISTIC_GAMMA"]
        cross_d2 = None
        if evaluate is not None:
            other = reupload_statevectors(
                evaluate,
                scale=head.scale,
                layers=head.layers,
                edges=edges,
                entangler=head.entangler,
            )
            cross_d2 = squared_distances(
                observable_features(
                    other, n_qubits=n_qubits, edges=edges, eta=head.eta
                ),
                train_v,
            )
        for index, spec in members:
            gamma = (
                float(spec.gamma)
                if spec.gamma is not None
                else float(spec.gamma_multiplier) * base
            )
            diagnostics = {
                **measured,
                "gamma": gamma,
                "observable_dimension": float(train_v.shape[1]),
            }
            yield index, spec, np.exp(-gamma * train_d2), (
                None if cross_d2 is None else np.exp(-gamma * cross_d2)
            ), diagnostics


class ConditionRunner:
    """One (family, representation) cell of the sweep."""

    def __init__(self, family: str, representation: dict):
        self.family = family
        self.representation = representation["REPRESENTATION"]
        self.features = tuple(representation["FEATURES"])
        self.n_qubits = representation["QUBITS"]
        self.specs = tuple(FAMILY_SPECS[family])
        self.qc: list[dict] = []
        self.candidates: list[dict] = []
        self.selections: list[dict] = []
        self.warnings: list[str] = []
        self.preprocessing: list[dict] = []
        self.fit_audit: list[dict] = []
        self.threshold_predictions: list[dict] = []
        self.scope = ''
        self.fold = ''

    # -- plumbing ---------------------------------------------------------
    def _tag(self, **extra) -> dict:
        return {
            "FAMILY": self.family,
            "REPRESENTATION": self.representation,
            "QUBITS": self.n_qubits,
            **extra,
        }

    def _scaled(self, frame, train_index, evaluate_index, scope='', fold='all'):
        self.scope, self.fold = scope, str(fold)
        a=frame.iloc[train_index]
        b=None if evaluate_index is None else frame.iloc[evaluate_index]
        if b is not None:
            assert not (set(a.ID)&set(b.ID)), 'molecule leakage'
            assert not (set(a.BUTINA_CLUSTER_ID)&set(b.BUTINA_CLUSTER_ID)), 'cluster leakage'
        values = frame[list(self.features)].to_numpy(float)
        scaler = StandardScaler().fit(values[train_index])
        if not np.isfinite(scaler.mean_).all():
            raise AssertionError("scaler must be finite")
        train = scaler.transform(values[train_index])
        evaluate = (
            None
            if evaluate_index is None
            else scaler.transform(values[evaluate_index])
        )
        self.preprocessing.append(self._tag(SCOPE=scope,FOLD=str(fold),FEATURES=json.dumps(self.features),
            TRAIN_IDS=json.dumps(a.ID.astype(int).tolist()),
            VALIDATION_IDS=json.dumps([] if b is None else b.ID.astype(int).tolist()),
            SCALER_MEAN=json.dumps(scaler.mean_.tolist()),SCALER_SCALE=json.dumps(scaler.scale_.tolist()),
            SCALER_VAR=json.dumps(scaler.var_.tolist()),SCALER_N_SAMPLES=int(scaler.n_samples_seen_),
            N_TRAIN=len(a),N_VALIDATION=0 if b is None else len(b)))
        return scaler, train, evaluate

    def _qc(self, gram, spec, diagnostics, scope, fold) -> None:
        eigen = np.linalg.eigvalsh((gram + gram.T) / 2.0)
        row = self._tag(
            SCOPE=scope,
            FOLD=str(fold),
            PARAMS=json.dumps(spec.kernel_params(), sort_keys=True),
            N=len(gram),
            SYMMETRY_ERROR=float(abs(gram - gram.T).max()),
            DIAGONAL_ERROR=float(abs(np.diag(gram) - 1.0).max()),
            MIN_EIGENVALUE=float(eigen.min()),
            MAX_OFFDIAGONAL=float(gram[np.triu_indices(len(gram), 1)].max()),
            OFFDIAGONAL_MEAN=float(gram[np.triu_indices(len(gram), 1)].mean()),
            OFFDIAGONAL_SD=float(gram[np.triu_indices(len(gram), 1)].std()),
            EFFECTIVE_RANK=effective_rank(gram),
            GAMMA=diagnostics.get("gamma", float("nan")),
            MEDIAN_HEURISTIC_GAMMA=diagnostics.get(
                "MEDIAN_HEURISTIC_GAMMA", float("nan")
            ),
            TIED_PAIR_FRACTION=diagnostics.get("TIED_PAIR_FRACTION", float("nan")),
            USED_SEPARATED_MEDIAN_FALLBACK=diagnostics.get(
                "USED_SEPARATED_MEDIAN_FALLBACK", float("nan")
            ),
            OBSERVABLE_DIMENSION=diagnostics.get(
                "observable_dimension", float("nan")
            ),
        )
        row["PASS"] = bool(
            row["SYMMETRY_ERROR"] < 1e-10
            and row["DIAGONAL_ERROR"] < 1e-10
            and row["MIN_EIGENVALUE"] >= -1e-8
            and np.isfinite(gram).all()
        )
        if not row["PASS"]:
            raise AssertionError(f"kernel QC failed: {row}")
        self.qc.append(row)

    def _fit(self, gram, labels, c_value):
        classifier = SVC(
            C=float(c_value),
            kernel="precomputed",
            class_weight="balanced",
            random_state=SEED,
        )
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            classifier.fit(gram, labels)
        self.warnings.extend(str(item.message) for item in captured)
        self.fit_audit.append(self._tag(SCOPE=self.scope,FOLD=self.fold,C=float(c_value),SEED=SEED,
            N_TRAIN=len(labels),NEGATIVE=int((labels==0).sum()),POSITIVE=int((labels==1).sum()),
            CLASS_WEIGHT='balanced',CLASS_WEIGHTS=json.dumps(classifier.class_weight_.tolist()),
            FIT_STATUS=int(classifier.fit_status_),N_ITER=json.dumps(classifier.n_iter_.tolist()),
            PARAMS=self.qc[-1]['PARAMS'],REALIZED_GAMMA=self.qc[-1]['GAMMA'],
            WARNINGS=json.dumps([str(item.message) for item in captured])))
        if classifier.fit_status_ != 0:
            raise AssertionError("SVC did not converge")
        return classifier

    # -- protocol steps ---------------------------------------------------
    def search(self, frame, splits, scope):
        """Mean inner-fold AUROC over the declared candidate grid."""

        labels = frame.LABEL.to_numpy(int)
        scores: dict[tuple[int, float], list[float]] = {
            (index, c): [] for index in range(len(self.specs)) for c in C_VALUES
        }
        for fold, (train_index, validation_index) in enumerate(splits, 1):
            _, train, evaluate = self._scaled(frame, train_index, validation_index, scope, fold)
            for index, spec, gram, cross, diagnostics in grouped_matrices(
                self.specs, train, evaluate
            ):
                self._qc(gram, spec, diagnostics, scope, fold)
                for c_value in C_VALUES:
                    classifier = self._fit(gram, labels[train_index], c_value)
                    scores[(index, c_value)].append(
                        float(
                            roc_auc_score(
                                labels[validation_index],
                                classifier.decision_function(cross),
                            )
                        )
                    )
        ranked = sorted(
            (
                (float(np.mean(values)), float(np.std(values, ddof=1)), index, c)
                for (index, c), values in scores.items()
            ),
            key=lambda row: (-row[0], row[2], row[3]),
        )
        for mean, sd, index, c_value in ranked:
            self.candidates.append(
                self._tag(
                    SCOPE=scope,
                    CANDIDATE=index,
                    C=c_value,
                    PARAMS=json.dumps(
                        self.specs[index].kernel_params(), sort_keys=True
                    ),
                    AUROC_MEAN=mean,
                    AUROC_SD=sd,
                    AUROC_FOLDS=json.dumps(scores[(index, c_value)]),
                )
            )
        mean, sd, index, c_value = ranked[0]
        return self.specs[index], float(c_value), mean, sd

    def inner_oof_threshold(self, frame, splits, spec, c_value, scope):
        labels = frame.LABEL.to_numpy(int)
        scores = np.full(len(frame), np.nan)
        for fold, (train_index, validation_index) in enumerate(splits, 1):
            _, train, evaluate = self._scaled(frame, train_index, validation_index, scope, fold)
            gram, cross, diagnostics = kernel_matrices(spec, train, evaluate)
            self._qc(gram, spec, diagnostics, scope, fold)
            classifier = self._fit(gram, labels[train_index], c_value)
            scores[validation_index] = classifier.decision_function(cross)
        if not np.isfinite(scores).all():
            raise AssertionError("inner out-of-fold scores must be complete")
        cut=float(select_threshold(labels, scores))
        self.threshold_predictions.extend(self._tag(SCOPE=scope,**{k:v for k,v in row.items() if k!='name'}) for row in
            prediction_rows(frame,self.representation,scope,scores,cut))
        return cut, scores

    def fit_frozen(self, frame, spec, c_value, scope):
        """Fit on every row of ``frame``, returning the pieces needed to score."""

        scaler, train, _ = self._scaled(frame, np.arange(len(frame)), None, scope, 'all')
        gram, _, diagnostics = kernel_matrices(spec, train, None)
        self._qc(gram, spec, diagnostics, scope, "all")
        classifier = self._fit(gram, frame.LABEL.to_numpy(int), c_value)
        return scaler, train, classifier, gram, diagnostics

    def score(self, scaler, train, classifier, spec, frame):
        values = scaler.transform(frame[list(self.features)].to_numpy(float))
        _, cross, _ = kernel_matrices(spec, train, values)
        return classifier.decision_function(cross)


def run_condition(family: str, representation: dict, train, holdout, cr8, outer, audit_dir=None):
    """Full nested CV plus post-freeze external scoring for one condition."""

    runner = ConditionRunner(family, representation)
    fold_rows: list[dict] = []
    oof_rows: list[dict] = []
    external_rows: list[dict] = []
    external_predictions: list[dict] = []

    for fold, (train_index, validation_index) in enumerate(outer, 1):
        inner_frame = train.iloc[train_index].reset_index(drop=True)
        validation = train.iloc[validation_index]
        splits = inner_splits(train, train_index, fold)
        spec, c_value, mean, sd = runner.search(
            inner_frame, splits, f"outer_{fold}_hpo"
        )
        cut, _ = runner.inner_oof_threshold(
            inner_frame, splits, spec, c_value, f"outer_{fold}_threshold"
        )
        scaler, scaled, classifier, _, diagnostics = runner.fit_frozen(
            inner_frame, spec, c_value, f"outer_{fold}_fit"
        )
        scores = runner.score(scaler, scaled, classifier, spec, validation)
        metrics = classification_metrics(
            validation.LABEL.to_numpy(int), scores, cut
        )
        fold_rows.append(
            runner._tag(
                OUTER_FOLD=fold,
                N_TRAIN=len(inner_frame),
                N_VALIDATION=len(validation),
                INNER_AUROC_MEAN=mean,
                INNER_AUROC_SD=sd,
                THRESHOLD=cut,
                C=c_value,
                PARAMS=json.dumps(spec.kernel_params(), sort_keys=True),
                REALIZED_GAMMA=diagnostics.get("gamma", float("nan")),
                **{key.upper(): value for key, value in metrics.items()},
            )
        )
        runner.selections.append(
            runner._tag(
                SCOPE=f"outer_{fold}",
                C=c_value,
                PARAMS=json.dumps(spec.kernel_params(), sort_keys=True),
                THRESHOLD=cut,
                INNER_AUROC_MEAN=mean,
                INNER_AUROC_SD=sd,
                **{
                    key.upper(): value
                    for key, value in diagnostics.items()
                },
            )
        )
        oof_rows.extend(
            dict(FAMILY=family, REPRESENTATION=runner.representation, **row)
            for row in prediction_rows(
                validation, runner.representation, fold, scores, cut
            )
        )

    # Development-wide selection, then the frozen artifact scored externally.
    spec, c_value, mean, sd = runner.search(train, outer, "final_hpo")
    cut, _ = runner.inner_oof_threshold(train, outer, spec, c_value, "final_threshold")
    scaler, scaled, classifier, gram, diagnostics = runner.fit_frozen(
        train, spec, c_value, "final_fit"
    )
    runner.selections.append(
        runner._tag(
            SCOPE="final",
            C=c_value,
            PARAMS=json.dumps(spec.kernel_params(), sort_keys=True),
            THRESHOLD=cut,
            INNER_AUROC_MEAN=mean,
            INNER_AUROC_SD=sd,
            **{key.upper(): value for key, value in diagnostics.items()},
        )
    )
    # Persistent model, full Development-only audit, then a byte freeze before
    # either external score vector is computed. No algorithm/grid/layout changes.
    audit_dir=None if audit_dir is None else Path(audit_dir)
    frozen_hashes={}
    if audit_dir is not None:
        audit_dir.mkdir(parents=True,exist_ok=False)
        model=FrozenParametrizedKernel(tuple(runner.features),scaler,scaled,classifier,spec,cut,
                                      diagnostics.get('gamma'))
        (audit_dir/'model.pkl').write_bytes(pickle.dumps(model,protocol=pickle.HIGHEST_PROTOCOL))
        for name, records in [('PREPROCESSING_AUDIT',runner.preprocessing),('FIT_AUDIT',runner.fit_audit),
            ('THRESHOLD_OOF_PREDICTIONS',runner.threshold_predictions),('HPO_CANDIDATES',runner.candidates),
            ('SELECTED_PARAMS',runner.selections),('KERNEL_QC',runner.qc),
            ('NESTED_FOLD_METRICS',fold_rows),('NESTED_OOF_PREDICTIONS',oof_rows)]:
            pd.DataFrame(records).to_csv(audit_dir/f'{name}.csv',index=False,lineterminator='\n')
        dump(audit_dir/'FINAL_MODEL.json',dict(FAMILY=family,REPRESENTATION=runner.representation,
             FEATURES=list(runner.features),PARAMS=spec.kernel_params(),C=c_value,THRESHOLD=cut,
             REALIZED_GAMMA=diagnostics.get('gamma'),MODEL_SHA256=sha(audit_dir/'model.pkl'),
             N_TRAIN=len(train),SEED=SEED))
        frozen_hashes={p.name:sha(p) for p in sorted(audit_dir.iterdir()) if p.is_file()}
        dump(audit_dir/'DEVELOPMENT_FREEZE.json',dict(status='frozen',utc=datetime.now(timezone.utc).isoformat(),
             retrospective=True,external_inputs_loaded_for_validation=True,
             external_used_for_selection=False,hashes=frozen_hashes))
    for evaluation, frame in (("historical_holdout", holdout), ("CR8", cr8)):
        scores = runner.score(scaler, scaled, classifier, spec, frame)
        metrics = classification_metrics(frame.LABEL.to_numpy(int), scores, cut)
        external_rows.append(
            runner._tag(
                EVALUATION=evaluation,
                THRESHOLD=cut,
                C=c_value,
                PARAMS=json.dumps(spec.kernel_params(), sort_keys=True),
                **{key.upper(): value for key, value in metrics.items()},
            )
        )
        external_predictions.extend(
            dict(FAMILY=family, REPRESENTATION=runner.representation, EVALUATION=evaluation, **row)
            for row in prediction_rows(
                frame, runner.representation, evaluation, scores, cut
            )
        )
    if audit_dir is not None:
        assert all(sha(audit_dir/name)==expected for name,expected in frozen_hashes.items())
        restored=pickle.loads((audit_dir/'model.pkl').read_bytes())
        errors=[]
        for evaluation,frame in [('historical_holdout',holdout),('CR8',cr8)]:
            expected=np.array([r['SCORE'] for r in external_predictions if r['EVALUATION']==evaluation])
            actual=restored.decision_function(frame)
            error=float(np.max(abs(expected-actual)))
            np.testing.assert_allclose(expected,actual,atol=1e-12,rtol=0)
            errors.append(dict(EVALUATION=evaluation,MAX_SCORE_ERROR=error))
        dump(audit_dir/'POSTFREEZE_AUDIT.json',dict(frozen_files_unchanged=True,reloaded_scores=errors))
        pd.DataFrame(external_rows).to_csv(audit_dir/'EXTERNAL_METRICS.csv',index=False,lineterminator='\n')
        pd.DataFrame(external_predictions).to_csv(audit_dir/'EXTERNAL_PREDICTIONS.csv',index=False,lineterminator='\n')
        pd.DataFrame([dict(file=p.name,sha256=sha(p),bytes=p.stat().st_size) for p in sorted(audit_dir.iterdir())
                      if p.is_file()]).to_csv(audit_dir/'MANIFEST_SHA256.csv',index=False,lineterminator='\n')

    pooled = pd.DataFrame(oof_rows)
    truth = pooled.LABEL.to_numpy(int)
    predicted = pooled.PRED.to_numpy(int)
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[0, 1]).ravel()
    folds = pd.DataFrame(fold_rows)
    summary = runner._tag(
        FEATURES=json.dumps(list(runner.features)),
        AUROC_MEAN=float(folds.AUROC.mean()),
        AUROC_SD=float(folds.AUROC.std(ddof=1)),
        AUPRC_MEAN=float(folds.AUPRC.mean()),
        AUPRC_SD=float(folds.AUPRC.std(ddof=1)),
        POOLED_AUROC=float(roc_auc_score(truth, pooled.SCORE.to_numpy(float))),
        POOLED_BA=float(balanced_accuracy_score(truth, predicted)),
        POOLED_MCC=float(matthews_corrcoef(truth, predicted)),
        SENSITIVITY=float(tp / (tp + fn)) if tp + fn else float("nan"),
        SPECIFICITY=float(tn / (tn + fp)) if tn + fp else float("nan"),
        TP=int(tp),
        TN=int(tn),
        FP=int(fp),
        FN=int(fn),
        FINAL_C=c_value,
        FINAL_PARAMS=json.dumps(spec.kernel_params(), sort_keys=True),
        FINAL_THRESHOLD=cut,
        FINAL_EFFECTIVE_RANK=effective_rank(gram),
        CANDIDATES=len(runner.specs) * len(C_VALUES),
    )
    # Only the primary families ship their selected-model Gram back, as float32,
    # so cross-condition CKA stays affordable: all 8 families at float64 would
    # be roughly a gigabyte of matrices held at once for a diagnostic table.
    return {
        "summary": summary,
        "folds": fold_rows,
        "oof": oof_rows,
        "external": external_rows,
        "external_predictions": external_predictions,
        "candidates": runner.candidates,
        "selections": runner.selections,
        "qc": runner.qc,
        "warnings": runner.warnings,
        "final_gram": (
            gram.astype(np.float32) if family in PRIMARY_FAMILIES else None
        ),
    }


def _worker(family, representation, train, holdout, cr8, output=None):
    with threadpool_limits(limits=1):
        outer = frozen_outer_splits(train)
        audit_dir=None if output is None else Path(output)/'conditions'/f"{family}__{representation['REPRESENTATION']}"
        return run_condition(family, representation, train, holdout, cr8, outer, audit_dir)


def run(output: Path, *, families: tuple[str, ...], qubits: tuple[int, ...], jobs: int):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    start = time.time()

    train = pd.read_csv(ROOT / "data/official/train_RDKitFixed.csv")
    holdout = pd.read_csv(ROOT / "data/official/test_RDKitFixed.csv")
    cr8 = pd.read_csv(ROOT / "data/official/ExternalFinal_RDKitFixed.csv")
    if len(train) != 712:
        raise AssertionError("Development must hold 712 rows")
    input_hashes = {
        name: sha(ROOT / "data/official" / name) for name in EXPECTED_HASHES
    }
    if input_hashes != EXPECTED_HASHES:
        raise AssertionError("input data hashes do not match the frozen protocol")
    if set(holdout.BUTINA_CLUSTER_ID) & set(train.BUTINA_CLUSTER_ID):
        raise AssertionError("holdout shares a Butina cluster with Development")

    unique, mapping = representations()
    unique = [record for record in unique if record["QUBITS"] in qubits]
    mapping = [row for row in mapping if row["QUBITS"] in qubits]

    config = {
        "protocol_revision": PROTOCOL_REVISION,
        "protocol_source": "docs/iqp_exploration/PROTOCOL.md",
        "retrospective": True,
        "feature_selection_nested": False,
        "external_used_for_selection": False,
        "note": (
            "Exploratory parametrized sweep. The descriptor ranking and both "
            "external sets were observed before this design, so no estimate "
            "here is confirmatory."
        ),
        "seed": SEED,
        "scales": list(SCALES),
        "c_values": list(C_VALUES),
        "arms": {
            arm: {
                str(d): list(arm_features(arm, d)) for d in sorted(qubits)
            }
            for arm in ARMS
        },
        "families": {
            name: {
                "candidates": len(FAMILY_SPECS[name]) * len(C_VALUES),
                "specs": [spec.kernel_params() for spec in FAMILY_SPECS[name]],
            }
            for name in families
        },
        "primary_families": list(PRIMARY_FAMILIES),
        "qubits": sorted(qubits),
        "unique_representations": len(unique),
        "conditions": len(families) * len(unique),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "sklearn": sklearn.__version__,
        "input_hashes": input_hashes,
        "source_hashes": {
            name: sha(ROOT / name)
            for name in (
                "src/parametrized_kernels.py",
                "src/parametrized_sweep.py",
                "src/quantum_feature_maps.py",
                "src/final_nested_campaign.py",
                "src/iqp_exploration.py",
                "src/kernels.py",
                "src/config.py",
                "src/parametrized_artifacts.py",
            )
        },
    }
    dump(output / "CONFIG.json", config)
    for name,expected in config['source_hashes'].items():
        snapshot=output/'sources'/name
        snapshot.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,snapshot)
        assert sha(snapshot)==expected
    dump(output/'GIT_STATE.json',dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True).splitlines()))
    dump(output / "STATUS.json", {"status": "running"})
    pd.DataFrame(mapping).to_csv(
        output / "ARM_REPRESENTATION_MAP.csv", index=False, lineterminator="\n"
    )
    pd.DataFrame(
        [
            {
                "REPRESENTATION": record["REPRESENTATION"],
                "FIRST_ARM": record["FIRST_ARM"],
                "QUBITS": record["QUBITS"],
                "STATE_DIMENSION": 2 ** record["QUBITS"],
                "FEATURES": json.dumps(record["FEATURES"]),
            }
            for record in unique
        ]
    ).to_csv(output / "REPRESENTATIONS.csv", index=False, lineterminator="\n")

    tasks = [(family, record) for family in families for record in unique]
    print(
        f"{len(tasks)} conditions over {len(unique)} representations "
        f"and {len(families)} families on {jobs} workers",
        flush=True,
    )
    results = Parallel(n_jobs=jobs, verbose=10, batch_size=1)(
        delayed(_worker)(family, record, train, holdout, cr8, output)
        for family, record in tasks
    )

    summaries, folds, oof, external, external_predictions = [], [], [], [], []
    candidates, selections, qc, captured = [], [], [], []
    grams: dict[str, np.ndarray] = {}
    for (family, record), result in zip(tasks, results):
        summaries.append(result["summary"])
        folds.extend(result["folds"])
        oof.extend(result["oof"])
        external.extend(result["external"])
        external_predictions.extend(result["external_predictions"])
        candidates.extend(result["candidates"])
        selections.extend(result["selections"])
        qc.extend(result["qc"])
        captured.extend(result["warnings"])
        if result["final_gram"] is not None:
            grams[f"{family}__{record['REPRESENTATION']}"] = result["final_gram"]

    for name, rows in (
        ("NESTED_SUMMARY", summaries),
        ("NESTED_FOLD_METRICS", folds),
        ("NESTED_OOF_PREDICTIONS", oof),
        ("EXTERNAL_METRICS", external),
        ("EXTERNAL_PREDICTIONS", external_predictions),
        ("HPO_CANDIDATES", candidates),
        ("SELECTED_PARAMS", selections),
        ("KERNEL_QC", qc),
    ):
        pd.DataFrame(rows).to_csv(
            output / f"{name}.csv", index=False, lineterminator="\n"
        )

    for family in families:
        for record in unique:
            rows = [
                row
                for row in oof
                if row["FAMILY"] == family
                and row["REPRESENTATION"] == record["REPRESENTATION"]
            ]
            if len(rows) != 712 or len({row["ID"] for row in rows}) != 712:
                raise AssertionError(
                    f"out-of-fold coverage incomplete for {family}/{record['REPRESENTATION']}"
                )

    # Selected-model geometry, question B of the proposal: this mixes encoder
    # and hyperparameter selection, so it is not an order effect on its own.
    # The matrices themselves are not archived here; Stage A stores the
    # fixed-parameter geometry, which is the comparable one.
    names = sorted(grams)
    pairwise = []
    for position, left in enumerate(names):
        left_gram = grams[left].astype(float)
        for right in names[position + 1 :]:
            right_gram = grams[right].astype(float)
            pairwise.append(
                {
                    "LEFT": left,
                    "RIGHT": right,
                    "CKA": centered_kernel_alignment(left_gram, right_gram),
                    "FROBENIUS_DIFFERENCE": float(
                        np.linalg.norm(left_gram - right_gram)
                    ),
                    "MAX_ABS_DIFFERENCE": float(np.abs(left_gram - right_gram).max()),
                }
            )
    pd.DataFrame(pairwise).to_csv(
        output / "SELECTED_MODEL_PAIRWISE_GEOMETRY.csv",
        index=False,
        lineterminator="\n",
    )

    dump(
        output / "STATUS.json",
        {
            "status": "complete",
            "elapsed_seconds": time.time() - start,
            "conditions": len(tasks),
            "warnings": sorted(set(captured)),
            "utc": datetime.now(timezone.utc).isoformat(),
            "scope": (
                "Nested CV plus post-freeze holdout and CR8 scoring for every "
                "family x representation cell; no external row selected anything."
            ),
        },
    )
    pd.DataFrame(
        [
            {"file": path.relative_to(output).as_posix(), "sha256": sha(path), "bytes": path.stat().st_size}
            for path in sorted(output.rglob('*'))
            if path.is_file() and path != output / "MANIFEST_SHA256.csv"
        ]
    ).to_csv(output / "MANIFEST_SHA256.csv", index=False, lineterminator="\n")
    print(f"complete in {time.time() - start:.1f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--families", nargs="*", default=sorted(FAMILY_SPECS))
    parser.add_argument("--max-qubits", type=int, default=MAX_QUBITS)
    parser.add_argument("--min-qubits", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=-1)
    args = parser.parse_args()
    unknown = set(args.families) - set(FAMILY_SPECS)
    if unknown:
        raise SystemExit(f"unknown families: {sorted(unknown)}")
    qubits = tuple(range(args.min_qubits, args.max_qubits + 1))
    try:
        run(
            args.output_dir,
            families=tuple(args.families),
            qubits=qubits,
            jobs=args.jobs,
        )
    except Exception as error:
        if args.output_dir.exists():
            dump(
                args.output_dir / "FAILURE.json",
                {"type": type(error).__name__, "error": str(error)},
            )
        raise


if __name__ == "__main__":
    main()
