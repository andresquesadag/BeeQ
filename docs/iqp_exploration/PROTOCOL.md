# Exploratory IQP-ZZ order and six-descriptor experiment

Started from synchronized, merged main `fea74e0` on branch
`codex/iqp-order-six-exploration`. The user authorized agents and actual experiments.

The three predictive conditions are original ten-descriptor IQP-ZZ, ten
descriptors reordered by the presentation's descriptive univariate ranking,
and the first six descriptors in that ranked order. No new classical model,
Product kernel, hardware or noisy quantum execution is part of this experiment.

Fixed ranked order: n_OP, MolLogP, NumHDonors, NumRotatableBonds, TPSA_SP,
sasa002_frac_polar_hetero_only, NumAromaticRings, MolWt, nHalogen,
LiPHEX_prediction. The six-descriptor hypothesis uses the first six.

This is a deliberately post hoc hypothesis. The graph in slide 15 uses
Development-wide univariate AUROC, not conditional importance. Fixing those
orders here avoids a further search over permutations but does not erase that
prior exposure: the nested evaluation estimates must remain exploratory,
not be advertised as unbiased validation of feature selection. Both external
sets were already observed. No external labels may select models or thresholds.

Native IQP-ZZ uses one data-dependent phase per descriptor and adjacent ZZ
interactions on an open chain. The first slot has no intrinsic importance
privilege; endpoints have one neighbor and interior slots two. Reordering
therefore changes the interaction graph. Reducing to six also changes available
information, graph edges and Hilbert dimension; any performance difference
cannot be attributed solely to qubit count. Whole-chain reversal is an
isomorphism and should preserve the fidelity kernel.

All molecules, frozen five outer and four inner cluster folds, local scaling,
original scale/C grid and mean-inner-AUROC selection rule are retained. Each
condition gets its own inner-OOF MCC threshold, with the existing tie rules.
Final selection/thresholds use only Development before external scoring.
Original IQP results must be reproduced before interpreting new conditions.

A separate fixed-scale Development geometry diagnostic uses the original
selected scale 0.125 and ZZ strength 1 for all conditions. An additional,
untrained same-six-original-order matrix helps distinguish order from subset
effects. The diagnostic reports actual Gram changes, CKA, spectral effective
rank and edge identities; it does not establish predictive or quantum advantage.

Agent responsibilities: experiment runner/results; independent tests/audit;
primary-agent geometry/control synthesis; separate literature research on
trainable kernels. The latter is a proposal, not an executed learning experiment.

Completed runs: `results/iqp_exploration/full_20261208` and the authoritative
`full_20261208_repeat`, preceded by successful smoke `smoke_20261208_v3`.
Two initial smoke attempts failed original-score reproduction. The cause was
C/F array layout affecting floating-point scaler reductions and consequently
SVC fitting; retaining the historical C-contiguous outer-training layout
resolved it before complete runs. Failed scratch outputs are retained locally
under `tmp`, not advertised as completed campaigns. Both complete runs contain
1,293 fits with zero captured warnings and match all 19 scientific artifacts.

## R1 sweep and its audited replay

This file also serves as the baseline protocol reference in R1 configurations.
The broader family/representation grids and their training-only width rule are
specified in `PROTOCOL_R1_PARAMETRIZED.md` and in each run's self-contained
`CONFIG.json`. R1 is not the three-condition IQP experiment above. Its audited
replay adds persistent models, local preprocessing and threshold OOF records,
per-condition Development freezes and captured source files. The final evidence
and corrections are indexed in `HANDOFF_VALIDADO_FINAL_R1.md`; no historical
numeric result or source hash is silently replaced.
