"""Matched-pair ablation geometry across the whole declared scale grid.

Stage A reports one fingerprint per condition, which cannot answer "how much
does this one circuit element change the kernel". This module forms the matched
pairs directly, over every scale and every representation, so the two central
hypotheses of the proposal can be tested on the geometry alone:

* **Hypothesis 2, non-commuting mixing.** ``fidelity_reupload`` against
  ``fidelity_noentangle`` isolates the intermediate ``C_E`` layer: identical
  loads, identical scale, the entangler the only difference. If the pair stays
  aligned over the whole scale grid, the extra interaction is not reaching the
  overlap, whatever the entanglement entropy says.
* **Hypothesis 3, correlation readout.** ``projected`` at ``eta = 1`` against
  ``eta = 0`` isolates the connected-correlation block of ``v`` at a common
  width, so a difference cannot be a bandwidth artefact.
* Two further pairs for context: one data load against two, and the chain edge
  set against all pairs.

Development rows only, labels untouched, nothing fitted and nothing selected.
The scaler is fitted on all 712 rows, the same geometry-only convention as
Stage A.
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .final_nested_campaign import EXPECTED_HASHES
from .kernels import centered_kernel_alignment, effective_rank
from .parametrized_geometry import _gram
from .parametrized_kernels import EncoderSpec
from .parametrized_sweep import SCALES, dump, representations, sha

ROOT = Path(__file__).resolve().parents[1]

#: Matched pairs: (name, question, left spec, right spec). Only one declared
#: element differs inside each pair.
PAIRS: tuple[tuple[str, str, EncoderSpec, EncoderSpec], ...] = (
    (
        "entangler",
        "Does the intermediate CZ layer reach the fidelity overlap?",
        EncoderSpec(family="fidelity_reupload", scale=0.0, layers=2, entangler=True),
        EncoderSpec(family="fidelity_noentangle", scale=0.0, layers=2, entangler=False),
    ),
    (
        "reupload_depth",
        "Does the second data load change the fidelity?",
        EncoderSpec(family="fidelity_reupload", scale=0.0, layers=2, entangler=True),
        EncoderSpec(family="fidelity_single", scale=0.0, layers=1, entangler=False),
    ),
    (
        "correlation_readout",
        "Does the connected-correlation block change the projected kernel?",
        EncoderSpec(family="projected_eta1", scale=0.0, eta=1.0, gamma=1.0),
        EncoderSpec(family="projected_eta0", scale=0.0, eta=0.0, gamma=1.0),
    ),
    (
        "edge_set",
        "Does reading all pairs instead of chain edges change the readout?",
        EncoderSpec(
            family="projected_all_pairs", scale=0.0, eta=1.0, gamma=1.0, edge_mode="all_pairs"
        ),
        EncoderSpec(family="projected_chain", scale=0.0, eta=1.0, gamma=1.0),
    ),
    (
        "projected_vs_fidelity",
        "How far is the observable readout from the full-state overlap?",
        EncoderSpec(family="projected_eta1", scale=0.0, eta=1.0, gamma=1.0),
        EncoderSpec(family="fidelity_reupload", scale=0.0, layers=2, entangler=True),
    ),
)


def _one(name, question, left_spec, right_spec, scale, record, frame):
    with threadpool_limits(limits=1):
        features = list(record["FEATURES"])
        n_qubits = record["QUBITS"]
        values = StandardScaler().fit_transform(frame.loc[:, features].to_numpy(float))
        left, left_extra = _gram(replace(left_spec, scale=scale), values)
        right, right_extra = _gram(replace(right_spec, scale=scale), values)
        difference = left - right
        return {
            "PAIR": name,
            "QUESTION": question,
            "LEFT": left_spec.family,
            "RIGHT": right_spec.family,
            "REPRESENTATION": record["REPRESENTATION"],
            "QUBITS": n_qubits,
            "SCALE": float(scale),
            "EDGES": len(left_spec.edges(n_qubits)),
            "CKA": centered_kernel_alignment(left, right),
            "MAX_ABS_DIFFERENCE": float(np.abs(difference).max()),
            "FROBENIUS_DIFFERENCE": float(np.linalg.norm(difference)),
            "RELATIVE_FROBENIUS_DIFFERENCE": float(
                np.linalg.norm(difference) / np.linalg.norm(left)
            ),
            "LEFT_EFFECTIVE_RANK": effective_rank(left),
            "RIGHT_EFFECTIVE_RANK": effective_rank(right),
            "LEFT_OFFDIAGONAL_SD": float(
                left[np.triu_indices(len(left), 1)].std()
            ),
            "RIGHT_OFFDIAGONAL_SD": float(
                right[np.triu_indices(len(right), 1)].std()
            ),
            "LEFT_GAMMA": left_extra.get("GAMMA", float("nan")),
            "RIGHT_GAMMA": right_extra.get("GAMMA", float("nan")),
        }


def run(output: Path, *, jobs: int) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    start = time.time()
    frame = pd.read_csv(ROOT / "data/official/train_RDKitFixed.csv")
    if sha(ROOT / "data/official/train_RDKitFixed.csv") != EXPECTED_HASHES[
        "train_RDKitFixed.csv"
    ]:
        raise AssertionError("Development hash does not match the frozen protocol")
    unique, _ = representations()

    tasks = [
        (name, question, left, right, scale, record)
        for name, question, left, right in PAIRS
        for scale in SCALES
        for record in unique
    ]
    print(f"{len(tasks)} matched-pair comparisons on {jobs} workers", flush=True)
    rows = Parallel(n_jobs=jobs, verbose=5, batch_size=4)(
        delayed(_one)(name, question, left, right, scale, record, frame)
        for name, question, left, right, scale, record in tasks
    )
    table = pd.DataFrame(rows)
    table.to_csv(output / "ABLATION_PAIRS.csv", index=False, lineterminator="\n")

    digest = (
        table.groupby(["PAIR", "SCALE"])[
            ["CKA", "MAX_ABS_DIFFERENCE", "RELATIVE_FROBENIUS_DIFFERENCE"]
        ]
        .agg(["min", "median", "max"])
        .reset_index()
    )
    digest.columns = [
        "_".join(part for part in column if part).upper()
        for column in digest.columns.to_flat_index()
    ]
    digest.to_csv(output / "ABLATION_DIGEST.csv", index=False, lineterminator="\n")

    dump(
        output / "PROTOCOL.json",
        {
            "scope": (
                "Matched-pair Development geometry over the declared scale grid; "
                "nothing is fitted, selected or scored."
            ),
            "scaler": "StandardScaler fitted on all 712 Development rows (geometry-only)",
            "labels_used": "none",
            "pairs": [
                {
                    "pair": name,
                    "question": question,
                    "left": left.kernel_params(),
                    "right": right.kernel_params(),
                }
                for name, question, left, right in PAIRS
            ],
            "scales": list(SCALES),
            "representations": len(unique),
            "comparisons": len(tasks),
            "note": (
                "A pair that stays aligned over the whole scale grid shows that "
                "the ablated element is not reaching the kernel. It does not "
                "show the element is absent from the state."
            ),
            "input_sha256": sha(ROOT / "data/official/train_RDKitFixed.csv"),
            "source_sha256": sha(ROOT / "src/parametrized_ablation.py"),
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
    print(digest.to_string(index=False), flush=True)
    print(f"complete in {time.time() - start:.1f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "results/parametrized_ablation"
    )
    parser.add_argument("--jobs", type=int, default=-1)
    args = parser.parse_args()
    run(args.output_dir, jobs=args.jobs)


if __name__ == "__main__":
    main()
