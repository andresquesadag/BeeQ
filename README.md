# BeeQ

Auditable classical and exact-statevector quantum-kernel experiments for acute
honey-bee toxicity screening with the frozen X10 molecular representation.

This branch is intentionally narrow. It contains the official corrected data,
the code required to reproduce the recorded campaigns, tests, and immutable
campaign artifacts. Paper drafts, notebooks, deployment prototypes, and loose
exploratory runs are maintained elsewhere.

## Endpoint and representation

- `LABEL = 1`: acute LD50 <= 11 microgram a.i./bee.
- `LABEL = 0`: acute LD50 > 11 microgram a.i./bee.
- Features: the ten ordered descriptors declared in `src/config.py`.
- Structure control: frozen `STRICT_CV_FOLD` values grouped by
  `BUTINA_CLUSTER_ID`.

## Repository layout

| Path | Purpose |
| --- | --- |
| `data/official/` | Four corrected, frozen CSV inputs used by the final campaign |
| `data/reference/` | Legacy external reservation list required for the 70/20/10 split |
| `configs/` | Classical and quantum settings used by the corrected campaign runner |
| `src/` | Data validation, split generation, model implementations, kernels, and campaign runners |
| `tests/` | Data, split, metric, kernel, campaign, and artifact invariants |
| `results/campaigns/` | All completed campaign bundles and their SHA-256 manifests |
| `docs/` | Protocol, audit boundaries, and reproducibility notes |

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
```

## Reproduce the corrected 70/20/10 campaign

```powershell
.\.venv\Scripts\python.exe -m src.split_70_20_10
.\.venv\Scripts\python.exe -m src.campaign `
  --source-data data/generated/master_70_20_10_seed42
```

The generated split is ignored because it is deterministic. Its source data,
split implementation, recorded audit, and completed campaign are versioned.

## Run a new final nested campaign

This command reproduces the **historical original protocol**, whose MLP is
unweighted. For the final reported comparison with balanced MLP B, use the
entry point below. Historical campaign files are never replaced.

```powershell
.\.venv\Scripts\python.exe -m src.final_nested_campaign
```

The runner verifies official hashes, audits folds and clusters, performs nested
selection on development only, creates a verifiable freeze, and only then
evaluates the historical holdout and CR8. It also writes applicability-domain,
cluster-bootstrap, Y-randomization, figures, and SHA-256 artifacts.

Each invocation creates a new timestamped directory under
`results/campaigns/`; completed campaigns are never overwritten.

## Source-of-truth rules

- Official CSVs and `data/SHA256SUMS.csv` define input identity.
- Code and frozen settings define execution.
- Completed campaign directories are immutable.
- The historical holdout is not pristine or unseen.
- CR8 is an eight-molecule challenge, not a large validation cohort.
- Exact simulated kernels do not establish hardware quantum advantage.

See [docs/AUDITABILITY.md](docs/AUDITABILITY.md) for retained dependencies and
known historical limitations.

## Final paper/presentation results: balanced MLP B

**Current final X10 comparison:** [results/paper_final_balanced_mlp](results/paper_final_balanced_mlp).
Its MLP is `MLP_balanced_search` (B); the other five families retain the verified
original campaign outputs. Every row explicitly records its variant.

```powershell
python -m src.paper_results
python -m src.paper_results --check
```

These commands assemble and verify recorded artifacts; they do not fit models.
The output contains all six families' fold metrics, OOF/holdout/CR8 predictions,
Development summaries, external metrics, model/threshold provenance and an
updated performance plot. `MODELS.json` points to the exact balanced model.
To train afresh, use `src.mlp_sensitivity` as documented below.

Balanced B: Development AUROC 0.679; holdout AUROC **0.482**, AUPRC 0.329,
13/49 toxic detections and 22 false positives. It detects Isocycloseram, misses
Ethiprole, and falsely flags Fluoxapiprolin and Florylpicoxamid in CR8.
The final presentation agrees with these values. The supplied paper retains
the original MLP's holdout AUROC 0.462 in some passages and old Figure 2 points;
these are documented inconsistencies, not replacement targets for measured data.

See [the recovery record](docs/MLP_RESTORATION.md),
[reported paper and presentation](docs/publication/README.md), and
[paper corrections](docs/mlp_sensitivity/audit_20261105/CORRECTIONS_EN.md).

## Retrospective MLP balancing sensitivity

The original unweighted MLP and historical campaigns are retained. An additional
runner compares training sample weights at fixed original hyperparameters (A)
and under the original full nested search (B), using the same X10 rows and folds.
Use the exact historical `.venv` environment; output paths must be new:

```powershell
.\.venv\Scripts\python.exe -m src.mlp_sensitivity --smoke
.\.venv\Scripts\python.exe -m src.mlp_sensitivity `
  --output-dir results/mlp_sensitivity/NEW_FULL
.\.venv\Scripts\python.exe -m src.mlp_sensitivity `
  --output-dir results/mlp_sensitivity/NEW_REPEAT `
  --compare-to results/mlp_sensitivity/NEW_FULL
.\.venv\Scripts\python.exe -m src.mlp_sensitivity_report `
  --run results/mlp_sensitivity/NEW_REPEAT
```

The completed, independently repeated analysis is in
`results/mlp_sensitivity/full_20261009_v2/`. See
[the Spanish report](docs/mlp_sensitivity/REPORT_ES.md).
Class weighting includes the native MLP interaction with stopping accuracy and
minibatch regularization. These external evaluations are retrospective.
Canonical input line endings are pinned in `.gitattributes` so Windows checkouts
preserve the original input hashes.

## Exploratory IQP-ZZ ordering and six-descriptor study

This separate retrospective study compares the original IQP-ZZ map, a fixed
reordered ten-descriptor map and a six-descriptor map. The order/subset was
informed by the already observed Development univariate ranking; this is not
unbiased nested feature selection. No hardware or trainable kernel fit is
claimed. Original modeling campaigns remain unchanged.

```powershell
python -m src.iqp_exploration --output-dir results/iqp_exploration/NEW_RUN
python -m src.iqp_geometry_control
python -m src.iqp_exploration_report --run results/iqp_exploration/NEW_RUN
python -m pytest tests -q
```

See [the experimental protocol](docs/iqp_exploration/PROTOCOL.md),
[results](docs/iqp_exploration/RESULTADOS.md),
[independent review](docs/iqp_exploration/INDEPENDENT_REVIEW.md) and
[separate trainable-kernel research](docs/iqp_exploration/TRAINABLE_KERNELS_RESEARCH.md).

## Validated exploratory R1 kernel study

The received R1 study was reproduced in two separately executed 336-condition
campaigns, preserving the old bundles. Both numerical outputs and the selected
parameter/descriptor identities reproduce the received results. The new runs
also retain local preprocessing, fit and threshold audits, frozen final models,
source snapshots and recursive manifests.

Read the [final Spanish handoff](docs/iqp_exploration/HANDOFF_VALIDADO_FINAL_R1.md)
and [executed validation record](docs/iqp_exploration/VALIDATION_R1_INDEPENDENT.md).
The handoff distinguishes favorable and negative Development results, scale
dependence of ordering effects, numerical sensitivity of invariant controls,
unequal supplementary search budgets and the unresolved exact historical source
versions. These are retrospective exploratory results, not a quantum advantage
claim or nested feature selection.

```powershell
python -m src.parametrized_sweep --output-dir results/NEW_R1_FULL --jobs 8
python -m src.parametrized_audit --run results/NEW_R1_FULL --output results/NEW_R1_AUDIT.json
```

## Licensing

Code is MIT licensed. Dataset and descriptor redistribution rights are separate;
review `data/LICENSE` before making a public mirror or release.
