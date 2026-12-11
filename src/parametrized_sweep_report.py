"""Derived tables, figures and the written report for the parametrized sweep.

Reads only the artifacts produced by :mod:`src.parametrized_sweep` and
:mod:`src.parametrized_geometry`; it fits nothing and selects nothing. Every
contrast it forms is paired on the frozen outer folds, so a delta compares two
conditions on identical validation rows.

Deliberately absent: p-values and confidence statements. With five frozen
folds, 712 Development molecules clustered by Butina scaffold and two CR8
positives, a paired fold delta is a description of this run, not an inference
about a population.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .config import X10_FEATURES
from .final_nested_campaign import frozen_outer_splits
from .iqp_exploration import RANKED_FEATURES
from .parametrized_sweep import ARMS, PRIMARY_FAMILIES, arm_features, sha

ROOT = Path(__file__).resolve().parents[1]
MATPLOTLIB_BACKEND = "Agg"


def _markdown(frame: pd.DataFrame, digits: int = 4) -> str:
    formatted = frame.copy()
    for column in formatted.columns:
        if pd.api.types.is_float_dtype(formatted[column]):
            formatted[column] = formatted[column].map(lambda v: f"{v:.{digits}f}")
    header = "| " + " | ".join(str(c) for c in formatted.columns) + " |"
    rule = "|" + "|".join("---" for _ in formatted.columns) + "|"
    rows = [
        "| " + " | ".join(str(v) for v in record) + " |"
        for record in formatted.itertuples(index=False)
    ]
    return "\n".join([header, rule, *rows])


def arm_table(mapping: pd.DataFrame) -> pd.DataFrame:
    """(arm, d) -> representation, with duplicate endpoints marked."""

    return mapping[["ARM", "QUBITS", "REPRESENTATION", "DUPLICATE_OF_ARM"]].copy()


def per_arm_metrics(
    summary: pd.DataFrame, folds: pd.DataFrame, mapping: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expand representation-keyed results back onto the three arms."""

    keys = mapping[["ARM", "QUBITS", "REPRESENTATION"]]
    arm_summary = keys.merge(
        summary.drop(columns=["QUBITS"]), on="REPRESENTATION", how="left"
    )
    arm_folds = keys.merge(
        folds.drop(columns=["QUBITS"]), on="REPRESENTATION", how="left"
    )
    return arm_summary, arm_folds


def paired_contrasts(arm_folds: pd.DataFrame, metric: str = "AUROC") -> pd.DataFrame:
    """Paired per-fold deltas for the contrasts the proposal asks for.

    Three paired pipeline contrasts. Hyperparameters are selected separately;
    these contrasts do not isolate a physical gate at fixed parameters:

    ``order``   ``ranked`` minus ``ranked_original`` at the same ``d`` and
                family: identical descriptor SET, different position in the
                chain. This is the cleanest order-only contrast available.
    ``set``     ``ranked_original`` minus ``original`` at the same ``d`` and
                family: both in original relative order, different SET and
                consequently different induced descriptor-neighbor graph.
    ``family``  a family minus ``iqp_zz`` at the same arm and ``d``: same
                representation, different encoder or readout.
    """

    rows = []
    indexed = arm_folds.set_index(
        ["FAMILY", "ARM", "QUBITS", "OUTER_FOLD"]
    ).sort_index()
    # Which representation each (arm, d) resolves to, so a duplicated endpoint
    # is flagged by identity rather than by its deltas happening to vanish.
    resolved = {
        (row.ARM, row.QUBITS): row.REPRESENTATION
        for row in arm_folds[["ARM", "QUBITS", "REPRESENTATION"]]
        .drop_duplicates()
        .itertuples()
    }

    def series(family, arm, qubits):
        try:
            block = indexed.loc[(family, arm, qubits)]
        except KeyError:
            return None
        return block[metric].astype(float)

    families = sorted(arm_folds.FAMILY.unique())
    qubit_values = sorted(arm_folds.QUBITS.unique())

    for family in families:
        for qubits in qubit_values:
            for kind, left_arm, right_arm in (
                ("order", "ranked", "ranked_original"),
                ("set", "ranked_original", "original"),
            ):
                left = series(family, left_arm, qubits)
                right = series(family, right_arm, qubits)
                if left is None or right is None:
                    continue
                delta = (left - right).to_numpy(float)
                rows.append(
                    {
                        "CONTRAST": kind,
                        "METRIC": metric,
                        "FAMILY": family,
                        "QUBITS": qubits,
                        "LEFT": left_arm,
                        "RIGHT": right_arm,
                        "IDENTICAL_CONDITION": resolved[(left_arm, qubits)]
                        == resolved[(right_arm, qubits)],
                        "DELTA_MEAN": float(delta.mean()),
                        "DELTA_SD": float(delta.std(ddof=1)),
                        "DELTA_MIN": float(delta.min()),
                        "DELTA_MAX": float(delta.max()),
                        "FOLDS_IMPROVED": int((delta > 0).sum()),
                        "FOLDS": int(len(delta)),
                    }
                )
        for arm in ARMS:
            for qubits in qubit_values:
                if family == "iqp_zz":
                    continue
                left = series(family, arm, qubits)
                right = series("iqp_zz", arm, qubits)
                if left is None or right is None:
                    continue
                delta = (left - right).to_numpy(float)
                rows.append(
                    {
                        "CONTRAST": "family",
                        "METRIC": metric,
                        "FAMILY": family,
                        "QUBITS": qubits,
                        "LEFT": f"{family}/{arm}",
                        "RIGHT": f"iqp_zz/{arm}",
                        "IDENTICAL_CONDITION": False,
                        "DELTA_MEAN": float(delta.mean()),
                        "DELTA_SD": float(delta.std(ddof=1)),
                        "DELTA_MIN": float(delta.min()),
                        "DELTA_MAX": float(delta.max()),
                        "FOLDS_IMPROVED": int((delta > 0).sum()),
                        "FOLDS": int(len(delta)),
                    }
                )
    return pd.DataFrame(rows)


def descriptor_discreteness(frame: pd.DataFrame, folds) -> pd.DataFrame:
    """Per-descriptor tie diagnostics, computed inside each training partition.

    A descriptor with few distinct values ties a large share of molecule pairs
    exactly. That matters for reading the small-``d`` curves: an arm whose first
    descriptor is nearly constant is informationally thinner, independently of
    qubit count and of chain order. Computed per outer-fold training partition,
    so the full-Development statistic never sets any model parameter.
    """

    rows = []
    for descriptor in X10_FEATURES:
        values = frame[descriptor].to_numpy(float)
        for fold, (train_index, _) in enumerate(folds, 1):
            block = values[train_index]
            _, counts = np.unique(block, return_counts=True)
            tied = int((counts * (counts - 1) // 2).sum())
            total = len(block) * (len(block) - 1) // 2
            rows.append(
                {
                    "DESCRIPTOR": descriptor,
                    "OUTER_FOLD": fold,
                    "N_TRAIN": len(block),
                    "DISTINCT_VALUES": int(len(counts)),
                    "LARGEST_TIE_GROUP": int(counts.max()),
                    "TIED_PAIR_FRACTION": tied / total,
                    "ORIGINAL_POSITION": X10_FEATURES.index(descriptor) + 1,
                    "RANKED_POSITION": RANKED_FEATURES.index(descriptor) + 1,
                }
            )
    return pd.DataFrame(rows)


def arm_discreteness(discreteness: pd.DataFrame) -> pd.DataFrame:
    """Tie diagnostics of the descriptor each arm puts first, and of its prefix."""

    averaged = (
        discreteness.groupby("DESCRIPTOR")[["DISTINCT_VALUES", "TIED_PAIR_FRACTION"]]
        .mean()
        .to_dict("index")
    )
    rows = []
    for arm in ARMS:
        for qubits in range(1, len(X10_FEATURES) + 1):
            features = arm_features(arm, qubits)
            rows.append(
                {
                    "ARM": arm,
                    "QUBITS": qubits,
                    "FIRST_DESCRIPTOR": features[0],
                    "FIRST_TIED_PAIR_FRACTION": averaged[features[0]][
                        "TIED_PAIR_FRACTION"
                    ],
                    "MEAN_TIED_PAIR_FRACTION": float(
                        np.mean(
                            [averaged[f]["TIED_PAIR_FRACTION"] for f in features]
                        )
                    ),
                    "MAX_TIED_PAIR_FRACTION": float(
                        max(averaged[f]["TIED_PAIR_FRACTION"] for f in features)
                    ),
                    "MEAN_DISTINCT_VALUES": float(
                        np.mean([averaged[f]["DISTINCT_VALUES"] for f in features])
                    ),
                }
            )
    return pd.DataFrame(rows)


def qubit_curves(arm_summary: pd.DataFrame) -> pd.DataFrame:
    """Family x arm x d table of the headline Development metrics."""

    columns = [
        "FAMILY",
        "ARM",
        "QUBITS",
        "AUROC_MEAN",
        "AUROC_SD",
        "AUPRC_MEAN",
        "POOLED_MCC",
        "SENSITIVITY",
        "SPECIFICITY",
        "FINAL_EFFECTIVE_RANK",
        "CANDIDATES",
    ]
    return arm_summary[columns].sort_values(["FAMILY", "ARM", "QUBITS"])


def figure(
    arm_summary: pd.DataFrame,
    geometry: pd.DataFrame,
    external: pd.DataFrame,
    contrasts: pd.DataFrame,
    by_arm: pd.DataFrame,
    output: Path,
):
    import matplotlib

    matplotlib.use(MATPLOTLIB_BACKEND)
    import matplotlib.pyplot as plt

    families = [f for f in PRIMARY_FAMILIES if f in set(arm_summary.FAMILY)]
    fig, axes = plt.subplots(2, 3, figsize=(18.5, 9.5))
    styles = {"original": "-o", "ranked": "--s", "ranked_original": ":^"}

    panel = axes[0, 0]
    for family in families:
        for arm in ARMS:
            block = arm_summary[
                (arm_summary.FAMILY == family) & (arm_summary.ARM == arm)
            ].sort_values("QUBITS")
            if block.empty:
                continue
            panel.plot(
                block.QUBITS,
                block.AUROC_MEAN,
                styles[arm],
                label=f"{family} / {arm}",
                markersize=4,
                linewidth=1.2,
            )
    panel.set_xlabel("qubits d")
    panel.set_ylabel("mean outer-fold AUROC")
    panel.set_title("A. Development discrimination vs qubit count")
    panel.grid(alpha=0.3)
    panel.legend(fontsize=6, ncol=2)

    panel = axes[0, 1]
    for family in families:
        block = (
            arm_summary[arm_summary.FAMILY == family]
            .groupby("QUBITS")["FINAL_EFFECTIVE_RANK"]
            .mean()
        )
        panel.plot(block.index, block.values, "-o", label=family, markersize=4)
    panel.set_xlabel("qubits d")
    panel.set_ylabel("effective rank of the selected Gram")
    panel.set_yscale("log")
    panel.set_title("B. Spectral diversity of the selected model")
    panel.grid(alpha=0.3)
    panel.legend(fontsize=7)

    panel = axes[0, 2]
    for arm in ARMS:
        block = by_arm[by_arm.ARM == arm].sort_values("QUBITS")
        panel.plot(
            block.QUBITS,
            block.MEAN_TIED_PAIR_FRACTION,
            styles[arm],
            label=f"{arm} (prefix mean)",
            markersize=4,
        )
    panel.set_xlabel("qubits d")
    panel.set_ylabel("tied-pair fraction of the prefix")
    panel.set_title("C. Descriptor discreteness per arm")
    panel.grid(alpha=0.3)
    panel.legend(fontsize=7)

    panel = axes[1, 0]
    anchor = geometry[np.isclose(geometry.SCALE, 0.125)]
    for condition in sorted(anchor.CONDITION.unique()):
        block = (
            anchor[anchor.CONDITION == condition]
            .groupby("QUBITS")["OFFDIAGONAL_SD"]
            .mean()
        )
        panel.plot(block.index, block.values, "-o", label=condition.split("@")[0], markersize=3)
    panel.set_xlabel("qubits d")
    panel.set_ylabel("off-diagonal SD at s = 0.125")
    panel.set_title("D. Fixed-parameter similarity contrast")
    panel.grid(alpha=0.3)
    panel.legend(fontsize=6, ncol=2)

    panel = axes[1, 1]
    holdout = external[external.EVALUATION == "historical_holdout"]
    for family in families:
        block = (
            holdout[holdout.FAMILY == family].groupby("QUBITS")["AUROC"].mean()
        )
        panel.plot(block.index, block.values, "-o", label=family, markersize=4)
    panel.axhline(0.5, color="grey", linewidth=0.8, linestyle="--")
    panel.set_xlabel("qubits d")
    panel.set_ylabel("holdout AUROC")
    panel.set_title("E. Historical holdout, retrospective reuse only")
    panel.grid(alpha=0.3)
    panel.legend(fontsize=7)

    panel = axes[1, 2]
    order = contrasts[
        (contrasts.CONTRAST == "order")
        & (contrasts.METRIC == "AUROC")
        & (~contrasts.IDENTICAL_CONDITION)
    ]
    for family in families:
        block = order[order.FAMILY == family].sort_values("QUBITS")
        if block.empty:
            continue
        panel.errorbar(
            block.QUBITS,
            block.DELTA_MEAN,
            yerr=block.DELTA_SD,
            fmt="-o",
            capsize=2,
            markersize=4,
            label=family,
            linewidth=1.1,
        )
    panel.axhline(0.0, color="grey", linewidth=0.8)
    panel.set_xlabel("qubits d")
    panel.set_ylabel("paired AUROC delta, ranked - ranked_original")
    panel.set_title("F. Matched-set order contrast: mean +/- fold SD")
    panel.grid(alpha=0.3)
    panel.legend(fontsize=7)

    fig.suptitle(
        "BeeQ parametrized two-kernel sweep: exploratory, retrospective; "
        "external sets selected nothing",
        fontsize=10,
    )
    fig.tight_layout()
    fig.savefig(output / "SWEEP_OVERVIEW.png", dpi=170)
    plt.close(fig)


def run(sweep: Path, geometry_dir: Path, output: Path) -> None:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    summary = pd.read_csv(sweep / "NESTED_SUMMARY.csv")
    folds = pd.read_csv(sweep / "NESTED_FOLD_METRICS.csv")
    external = pd.read_csv(sweep / "EXTERNAL_METRICS.csv")
    mapping = pd.read_csv(sweep / "ARM_REPRESENTATION_MAP.csv")
    geometry = pd.read_csv(geometry_dir / "GEOMETRY.csv")
    development = pd.read_csv(ROOT / "data/official/train_RDKitFixed.csv")
    discreteness = descriptor_discreteness(
        development, frozen_outer_splits(development)
    )
    by_arm = arm_discreteness(discreteness)

    arm_summary, arm_folds = per_arm_metrics(summary, folds, mapping)
    arm_external = mapping[["ARM", "QUBITS", "REPRESENTATION"]].merge(
        external.drop(columns=["QUBITS"]), on="REPRESENTATION", how="left"
    )

    curves = qubit_curves(arm_summary)
    contrasts = pd.concat(
        [paired_contrasts(arm_folds, metric) for metric in ("AUROC", "AUPRC", "MCC")],
        ignore_index=True,
    )

    for name, frame in (
        ("ARM_QUBIT_CURVES", curves),
        ("PAIRED_CONTRASTS", contrasts),
        ("ARM_EXTERNAL_METRICS", arm_external),
        ("ARM_NESTED_SUMMARY", arm_summary),
        ("DESCRIPTOR_DISCRETENESS", discreteness),
        ("ARM_DISCRETENESS", by_arm),
    ):
        frame.to_csv(output / f"{name}.csv", index=False, lineterminator="\n")

    figure(arm_summary, geometry, arm_external, contrasts, by_arm, output)

    manifest = pd.DataFrame(
        [
            {"file": path.name, "sha256": sha(path), "bytes": path.stat().st_size}
            for path in sorted(output.iterdir())
            if path.is_file() and path.name != "MANIFEST.csv"
        ]
    )
    manifest.to_csv(output / "MANIFEST.csv", index=False, lineterminator="\n")
    print(f"wrote {len(manifest)} derived artifacts to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sweep-dir", type=Path, default=ROOT / "results/parametrized_sweep")
    parser.add_argument(
        "--geometry-dir", type=Path, default=ROOT / "results/parametrized_geometry"
    )
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "results/parametrized_report"
    )
    args = parser.parse_args()
    run(args.sweep_dir, args.geometry_dir, args.output_dir)


if __name__ == "__main__":
    main()
