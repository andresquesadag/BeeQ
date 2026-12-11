"""Stage A: fixed-parameter geometry of the two proposed kernels over d = 1..10.

This answers question A of the proposal, "what changes at common parameters",
and is kept strictly apart from the predictive sweep in
:mod:`src.parametrized_sweep`, which answers question B and mixes encoder with
hyperparameter selection.

Scope and limits, stated up front:

* Development rows only. No holdout and no CR8 row is touched.
* The descriptor scaler is fitted on all 712 Development rows. That is a
  geometry-only convention, matching ``src/iqp_geometry_control.py``; it is not
  a predictive protocol and no number here may be read as generalization.
* Labels enter exactly one column family, the centered kernel-target alignment,
  and only through the training partition of each frozen outer fold. The
  unsupervised columns read no label at all.
* ``s = 0.125`` is the single anchor comparable with the existing
  ``results/iqp_geometry_control`` run; the whole declared scale grid is swept
  for sensitivity, and no scale is chosen here.
* For the fixed-parameter projected kernel the primary diagnostic is
  ``gamma = 1`` with ``eta = 1``; the median-heuristic width is reported beside
  it because an absolute width and a normalization are not comparable across
  ``d`` on their own.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .final_nested_campaign import EXPECTED_HASHES, frozen_outer_splits
from .kernels import center_kernel, centered_kernel_alignment, effective_rank
from .parametrized_kernels import (
    EncoderSpec,
    chain_edges,
    distance_diagnostics,
    fidelity_from_states,
    observable_features,
    pauli_observables,
    reduced_density_matrices,
    reupload_statevectors,
    squared_distances,
)
from .parametrized_sweep import (
    ARMS,
    MAX_QUBITS,
    SCALES,
    arm_features,
    dump,
    representations,
    sha,
)
from .quantum_feature_maps import iqp_zz_linear_statevectors

ROOT = Path(__file__).resolve().parents[1]
ANCHOR_SCALE = 0.125

#: Fixed-parameter geometry conditions. Names are the report's column keys.
GEOMETRY_SPECS: dict[str, EncoderSpec] = {
    "iqp_zz": EncoderSpec(family="iqp_zz", scale=ANCHOR_SCALE),
    "fidelity_reupload": EncoderSpec(
        family="fidelity_reupload", scale=ANCHOR_SCALE, layers=2, entangler=True
    ),
    "fidelity_noentangle": EncoderSpec(
        family="fidelity_noentangle", scale=ANCHOR_SCALE, layers=2, entangler=False
    ),
    "fidelity_single": EncoderSpec(
        family="fidelity_single", scale=ANCHOR_SCALE, layers=1, entangler=False
    ),
    "projected_gamma1": EncoderSpec(
        family="projected_gamma1", scale=ANCHOR_SCALE, eta=1.0, gamma=1.0
    ),
    "projected_gamma1_local": EncoderSpec(
        family="projected_gamma1_local", scale=ANCHOR_SCALE, eta=0.0, gamma=1.0
    ),
    "projected_median": EncoderSpec(
        family="projected_median", scale=ANCHOR_SCALE, eta=1.0, gamma_multiplier=1.0
    ),
    "projected_median_local": EncoderSpec(
        family="projected_median_local", scale=ANCHOR_SCALE, eta=0.0, gamma_multiplier=1.0
    ),
    "projected_median_noentangle": EncoderSpec(
        family="projected_median_noentangle",
        scale=ANCHOR_SCALE,
        eta=1.0,
        entangler=False,
    ),
    "projected_median_all_pairs": EncoderSpec(
        family="projected_median_all_pairs",
        scale=ANCHOR_SCALE,
        eta=1.0,
        edge_mode="all_pairs",
    ),
}

#: Conditions whose anchor Gram matrices are held in memory for the pairwise CKA
#: table. Restricted on purpose: all ten conditions at every representation
#: would be close to half a gigabyte of matrices alive at once.
ANCHOR_CKA_CONDITIONS = (
    "iqp_zz",
    "fidelity_reupload",
    "fidelity_noentangle",
    "projected_median",
    "projected_median_local",
)

#: Conditions whose anchor Gram matrices are archived, kept deliberately small.
ARCHIVED = ("iqp_zz", "fidelity_reupload", "projected_median")
ARCHIVED_REPRESENTATIONS = (
    "original_d10",
    "ranked_d10",
    "ranked_d06",
    "ranked_original_d06",
    "original_d06",
)


def _states(spec: EncoderSpec, values: np.ndarray) -> np.ndarray:
    if spec.family == "iqp_zz":
        return iqp_zz_linear_statevectors(
            values * spec.scale, interaction_strength=spec.interaction_strength
        )
    return reupload_statevectors(
        values,
        scale=spec.scale,
        layers=spec.layers,
        edges=spec.edges(values.shape[1]),
        entangler=spec.entangler,
    )


def _gram(spec: EncoderSpec, values: np.ndarray) -> tuple[np.ndarray, dict]:
    n_qubits = values.shape[1]
    states = _states(spec, values)
    extra: dict[str, float] = {}
    if not spec.family.startswith("projected"):
        return fidelity_from_states(states), extra
    edges = spec.edges(n_qubits)
    vector = observable_features(
        states, n_qubits=n_qubits, edges=edges, eta=spec.eta
    )
    distances = squared_distances(vector)
    measured = distance_diagnostics(distances)
    base = measured["MEDIAN_HEURISTIC_GAMMA"]
    gamma = float(spec.gamma) if spec.gamma is not None else spec.gamma_multiplier * base
    extra.update(
        measured,
        GAMMA=gamma,
        OBSERVABLE_DIMENSION=float(vector.shape[1]),
        OBSERVABLE_NORM_MEAN=float(np.linalg.norm(vector, axis=1).mean()),
    )
    return np.exp(-gamma * distances), extra


def _state_diagnostics(spec: EncoderSpec, values: np.ndarray) -> dict[str, float]:
    """Encoder-side diagnostics that do not depend on the readout or the width."""

    n_qubits = values.shape[1]
    states = _states(spec, values)
    edges = chain_edges(n_qubits)
    purity = np.empty((len(values), n_qubits))
    entropy = np.empty((len(values), n_qubits))
    for qubit in range(n_qubits):
        rho = reduced_density_matrices(states, (qubit,), n_qubits)
        purity[:, qubit] = np.einsum("nab,nba->n", rho, rho, optimize=True).real
        eigen = np.clip(np.linalg.eigvalsh(rho).real, 1e-15, None)
        entropy[:, qubit] = -(eigen * np.log2(eigen)).sum(axis=1)
    local, connected = pauli_observables(states, n_qubits=n_qubits, edges=edges)
    return {
        "MEAN_SINGLE_QUBIT_PURITY": float(purity.mean()),
        "MIN_SINGLE_QUBIT_PURITY": float(purity.min()),
        "MEAN_LOCAL_ENTROPY_BITS": float(entropy.mean()),
        "MEAN_ABS_LOCAL_EXPECTATION": float(np.abs(local).mean()),
        "MEAN_ABS_CONNECTED_CORRELATION": (
            float(np.abs(connected).mean()) if len(edges) else 0.0
        ),
        "MAX_ABS_CONNECTED_CORRELATION": (
            float(np.abs(connected).max()) if len(edges) else 0.0
        ),
        "FRACTION_CONNECTED_BELOW_1E12": (
            float((np.abs(connected) < 1e-12).mean()) if len(edges) else 1.0
        ),
    }


def _fingerprint(gram: np.ndarray) -> dict[str, float]:
    size = len(gram)
    off = gram[np.triu_indices(size, 1)]
    eigen = np.linalg.eigvalsh((gram + gram.T) / 2.0)
    centered = center_kernel(gram)
    percentiles = np.percentile(off, [1, 5, 25, 50, 75, 95, 99])
    return {
        "N": size,
        "SYMMETRY_ERROR": float(np.abs(gram - gram.T).max()),
        "DIAGONAL_ERROR": float(np.abs(np.diag(gram) - 1.0).max()),
        "MIN_EIGENVALUE": float(eigen.min()),
        "EFFECTIVE_RANK": effective_rank(gram),
        "CENTERED_EFFECTIVE_RANK": _centered_effective_rank(centered),
        "OFFDIAGONAL_MEAN": float(off.mean()),
        "OFFDIAGONAL_SD": float(off.std()),
        "OFFDIAGONAL_MIN": float(off.min()),
        "OFFDIAGONAL_MAX": float(off.max()),
        "OFFDIAGONAL_P01": float(percentiles[0]),
        "OFFDIAGONAL_P05": float(percentiles[1]),
        "OFFDIAGONAL_P25": float(percentiles[2]),
        "OFFDIAGONAL_P50": float(percentiles[3]),
        "OFFDIAGONAL_P75": float(percentiles[4]),
        "OFFDIAGONAL_P95": float(percentiles[5]),
        "OFFDIAGONAL_P99": float(percentiles[6]),
        "OFFDIAGONAL_IQR": float(percentiles[4] - percentiles[2]),
        "TOP_EIGENVALUE_SHARE": float(eigen.max() / max(eigen.clip(0).sum(), 1e-300)),
    }


def _centered_effective_rank(centered: np.ndarray) -> float:
    """Entropy-based effective rank of the centered kernel's absolute spectrum."""

    eigen = np.abs(np.linalg.eigvalsh((centered + centered.T) / 2.0))
    total = eigen.sum()
    if total <= 1e-12:
        return 0.0
    probabilities = eigen[eigen > 1e-12] / total
    return float(np.exp(-np.sum(probabilities * np.log(probabilities))))


def _target_alignment(gram: np.ndarray, labels: np.ndarray, folds) -> dict[str, float]:
    """Centered kernel-target alignment inside each outer training partition.

    Labels are read only on training rows of the frozen outer splits, so this
    column never summarizes a partition the protocol would score.
    """

    values = []
    for train_index, _ in folds:
        block = gram[np.ix_(train_index, train_index)]
        y = labels[train_index].astype(float)
        y = 2.0 * y - 1.0
        target = np.outer(y, y)
        left = center_kernel(block)
        right = center_kernel(target)
        denominator = np.linalg.norm(left, "fro") * np.linalg.norm(right, "fro")
        values.append(
            float(np.sum(left * right) / denominator) if denominator else float("nan")
        )
    return {
        "TRAIN_TARGET_ALIGNMENT_MEAN": float(np.mean(values)),
        "TRAIN_TARGET_ALIGNMENT_SD": float(np.std(values, ddof=1)),
    }


def _condition(name, spec, record, frame, labels, folds):
    with threadpool_limits(limits=1):
        features = list(record["FEATURES"])
        values = StandardScaler().fit_transform(frame.loc[:, features].to_numpy(float))
        gram, extra = _gram(spec, values)
        row = {
            "CONDITION": name,
            "REPRESENTATION": record["REPRESENTATION"],
            "QUBITS": record["QUBITS"],
            "SCALE": spec.scale,
            "STATE_DIMENSION": 2 ** record["QUBITS"],
            "EDGES": len(spec.edges(record["QUBITS"])),
            "ETA": spec.eta,
            "FEATURES": json.dumps(features),
            **_fingerprint(gram),
            **extra,
            **_state_diagnostics(spec, values),
            **_target_alignment(gram, labels, folds),
        }
        condition = name.split("@")[0]
        anchor = spec.scale == ANCHOR_SCALE
        archive = (
            anchor
            and condition in ARCHIVED
            and record["REPRESENTATION"] in ARCHIVED_REPRESENTATIONS
        )
        return (
            row,
            gram.astype(np.float32) if archive else None,
            gram.astype(np.float32)
            if anchor and condition in ANCHOR_CKA_CONDITIONS
            else None,
        )


def run(output: Path, *, jobs: int) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    start = time.time()
    frame = pd.read_csv(ROOT / "data/official/train_RDKitFixed.csv")
    if len(frame) != 712:
        raise AssertionError("Development must hold 712 rows")
    if sha(ROOT / "data/official/train_RDKitFixed.csv") != EXPECTED_HASHES[
        "train_RDKitFixed.csv"
    ]:
        raise AssertionError("Development hash does not match the frozen protocol")
    labels = frame.LABEL.to_numpy(int)
    folds = frozen_outer_splits(frame)
    unique, mapping = representations()

    tasks = []
    for name, spec in GEOMETRY_SPECS.items():
        for scale in SCALES:
            scaled_spec = replace_scale(spec, scale)
            for record in unique:
                tasks.append((f"{name}@s{scale}", scaled_spec, record))

    print(f"{len(tasks)} geometry conditions on {jobs} workers", flush=True)
    results = Parallel(n_jobs=jobs, verbose=5, batch_size=4)(
        delayed(_condition)(name, spec, record, frame, labels, folds)
        for name, spec, record in tasks
    )

    rows = [result[0] for result in results]
    archive = {
        f"{name.split('@')[0]}__{record['REPRESENTATION']}": result[1]
        for (name, _, record), result in zip(tasks, results)
        if result[1] is not None
    }
    anchors = {
        f"{name.split('@')[0]}__{record['REPRESENTATION']}": result[2]
        for (name, _, record), result in zip(tasks, results)
        if result[2] is not None
    }
    pd.DataFrame(rows).to_csv(
        output / "GEOMETRY.csv", index=False, lineterminator="\n"
    )
    pd.DataFrame(mapping).to_csv(
        output / "ARM_REPRESENTATION_MAP.csv", index=False, lineterminator="\n"
    )

    # Pairwise CKA at the anchor scale: all Grams index the same 712 IDs, so the
    # comparison is defined across conditions and across d.
    # Centering each Gram once, rather than twice per pair, turns tens of
    # thousands of 712x712 centerings into one per matrix.
    names = sorted(anchors)
    centered = {}
    for name in names:
        block = center_kernel(anchors[name].astype(float))
        centered[name] = (block, float(np.linalg.norm(block, "fro")))
    print(f"pairwise CKA over {len(names)} anchor matrices", flush=True)
    pairwise = []
    for position, left in enumerate(names):
        left_block, left_norm = centered[left]
        left_gram = anchors[left].astype(float)
        left_condition, left_representation = left.split("__")
        for right in names[position + 1 :]:
            right_block, right_norm = centered[right]
            right_condition, right_representation = right.split("__")
            denominator = left_norm * right_norm
            difference = left_gram - anchors[right].astype(float)
            pairwise.append(
                {
                    "LEFT": left,
                    "RIGHT": right,
                    "LEFT_CONDITION": left_condition,
                    "RIGHT_CONDITION": right_condition,
                    "LEFT_REPRESENTATION": left_representation,
                    "RIGHT_REPRESENTATION": right_representation,
                    "SAME_CONDITION": left_condition == right_condition,
                    "SAME_REPRESENTATION": left_representation == right_representation,
                    "CKA": (
                        float(np.sum(left_block * right_block) / denominator)
                        if denominator
                        else float("nan")
                    ),
                    "FROBENIUS_DIFFERENCE": float(np.linalg.norm(difference)),
                    "MAX_ABS_DIFFERENCE": float(np.abs(difference).max()),
                }
            )
    pd.DataFrame(pairwise).to_csv(
        output / "PAIRWISE_ANCHOR_CKA.csv", index=False, lineterminator="\n"
    )
    np.savez_compressed(
        output / "ANCHOR_GRAM_MATRICES.npz", ID=frame.ID.to_numpy(), **archive
    )

    dump(
        output / "PROTOCOL.json",
        {
            "scope": (
                "Development-only fixed-parameter geometry of the two proposed "
                "kernels over d = 1..10; not a predictive evaluation."
            ),
            "anchor_scale": ANCHOR_SCALE,
            "scales": list(SCALES),
            "scaler": "StandardScaler fitted on all 712 Development rows (geometry-only)",
            "labels_used": (
                "Only in TRAIN_TARGET_ALIGNMENT_*, and only on training rows of "
                "the frozen outer folds."
            ),
            "caveat": (
                "The descriptor ranking was observed on full Development, so "
                "every arm here encodes a retrospective hypothesis."
            ),
            "conditions": {
                name: spec.kernel_params() for name, spec in GEOMETRY_SPECS.items()
            },
            "arms": {
                arm: {str(d): list(arm_features(arm, d)) for d in range(1, MAX_QUBITS + 1)}
                for arm in ARMS
            },
            "archived_grams": sorted(archive),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "input_sha256": sha(ROOT / "data/official/train_RDKitFixed.csv"),
            "source_sha256": {
                name: sha(ROOT / name)
                for name in (
                    "src/parametrized_geometry.py",
                    "src/parametrized_kernels.py",
                    "src/parametrized_sweep.py",
                )
            },
            "elapsed_seconds": time.time() - start,
        },
    )
    pd.DataFrame(
        [
            {"file": path.name, "sha256": sha(path), "bytes": path.stat().st_size}
            for path in sorted(output.iterdir())
            if path.is_file() and path.name != "MANIFEST.csv"
        ]
    ).to_csv(output / "MANIFEST.csv", index=False, lineterminator="\n")
    print(f"complete in {time.time() - start:.1f}s", flush=True)


def replace_scale(spec: EncoderSpec, scale: float) -> EncoderSpec:
    """Same condition at another declared scale."""

    return replace(spec, scale=float(scale))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=-1)
    args = parser.parse_args()
    try:
        run(args.output_dir, jobs=args.jobs)
    except Exception as error:
        if args.output_dir.exists():
            dump(
                args.output_dir / "FAILURE.json",
                {"type": type(error).__name__, "error": str(error)},
            )
        raise


if __name__ == "__main__":
    main()
