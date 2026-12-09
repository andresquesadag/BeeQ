# Reported publication inputs and MLP errata

`presentation.html` and `reported_paper.pdf` preserve the user-supplied final
presentation and paper byte for byte. They are evidence of the reported
versions, not regenerated or numerically corrected outputs. Their SHA-256
values are recorded in `INPUTS_SHA256.csv`.

The presentation uses balanced MLP B (Development AUROC 0.679, historical
holdout AUROC 0.482, 13 true positives and 22 false positives). The PDF retains
some original-MLP numbers and an old plot. See
[`../MLP_RESTORATION.md`](../MLP_RESTORATION.md) and
[`../mlp_sensitivity/audit_20261105/CORRECTIONS_EN.md`](../mlp_sensitivity/audit_20261105/CORRECTIONS_EN.md).

Canonical machine-readable final results and the corrected performance plot:
[`../../results/paper_final_balanced_mlp`](../../results/paper_final_balanced_mlp).
Original, fixed-parameter A and retuned B controls remain separately identified
in [`../../results/mlp_sensitivity/full_20261009_v2`](../../results/mlp_sensitivity/full_20261009_v2).

The full manuscript source matching the supplied PDF was not provided; an
unrelated reconstructed draft is deliberately not substituted for it.
