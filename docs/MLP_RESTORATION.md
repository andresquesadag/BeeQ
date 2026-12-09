# Restoring the balanced MLP final comparison

## Git diagnosis and scope

On 8 December 2026, `main` was checked out after preserving pending local
editorial work in a named stash. `git fetch origin --prune` and a fast-forward-only
pull confirmed that local main and origin/main were both `ba75959`.

The balanced analysis was not lost: commit
`7f4a0a7aabfcdc9240169504402dc4ff93d51456` exists on
`origin/codex/mlp-balancing-sensitivity` and the presentation backup branch,
but is not an ancestor of main. No explicit revert was found in the inspected
history. The supported diagnosis is a branch/integration gap, rather than
proof that somebody reverted the work.

This recovery starts from synchronized main on `codex/restore-balanced-mlp`.
It restores that commit's implementation, tests, immutable full and repeat
results, models, membership/fit audits and manifests. Earlier unrelated
editorial drafts remain preserved in the stash; they are not silently merged.

## One explicit final result entry point

`python -m src.paper_results` builds `results/paper_final_balanced_mlp` from
the original nested campaign for five families and
`results/mlp_sensitivity/full_20261009_v2` for MLP balanced B.

This is a deterministic assembly, not another experiment. It independently
recomputes the metric aggregations, checks OOF coverage and external decisions,
and exports the following with explicit MODEL/VARIANT identities:

- Development means/sample SD, pooled BA/MCC and confusion counts;
- all 30 outer-fold rows and all 4,272 nested OOF rows;
- all 1,086 holdout and 48 CR8 predictions and 12 external metric rows;
- a model/threshold registry, input and output hashes;
- a performance figure using the balanced folds and external scores.

`python -m src.paper_results --check` reassembles everything in a temporary
directory and compares all output bytes. Original campaigns and controls A
and unweighted MLP are preserved; the old runner retains its historical behavior
and the README now explicitly distinguishes it from the final comparison.

## Scientific identity and disagreements

MLP B repeats the original 12-candidate nested search using training-only
sample weights N_fit/(2 n_class,fit). Evaluation and scaling remain unweighted.
The same X10, molecules, frozen five outer/four inner group folds, seeds and
MCC threshold selection rule are retained. Native stopping and its limitations
are documented in the sensitivity report. A holds original selected parameters
fixed; B does not isolate only balancing. Both additional external evaluations
are retrospective, not new blind prospective tests.

The supplied presentation explicitly reports balanced MLP Development AUROC
0.679 and holdout AUROC 0.482, detecting 13/49 toxic compounds at a cost of
22 false positives. Its CR8 decisions match B: Isocycloseram recovered,
Ethiprole missed, Fluoxapiprolin and Florylpicoxamid false positives.

The supplied PDF is partially synchronized: its Table I, AUPRC 0.329,
holdout counts and CR8 decisions agree with B, but Abstract/III-B retain
holdout AUROC 0.462 from the original model. Its Figure 2 also retains the
original MLP points. Correct balanced holdout AUROC is 0.482066. We preserve
the supplied PDF unchanged as reported evidence and provide explicit errata;
we do not falsify CSVs or models to match the stale number. The Methods text
also needs its training weights and retrospective status restored.

CR8 recovers one positive while adding one false positive relative to the
original: accuracy stays 5/8, AUROC/AP decline from 0.833/0.583 to 0.583/0.367.
This is not evidence of consistently better discrimination. Historical holdout
specificity falls from 0.970 to 0.833. Only two CR8 positives preclude strong
population claims.

## Reproduction and checks

Use the pinned `requirements.txt` environment. No dependency upgrade is needed.

```powershell
python -m pytest -q
python -m src.paper_results --check
python docs/mlp_sensitivity/audit_20261105/recompute.py
python -c "from pathlib import Path; from src.mlp_sensitivity_report import validate; print(validate(Path('results/mlp_sensitivity/full_20261009_v2')))"
```

For fresh fits, use `python -m src.mlp_sensitivity --output-dir NEW_DIRECTORY`
and a second directory with `--compare-to NEW_DIRECTORY`. Existing artifacts
must not be overwritten. Historical validation already records 693 fits,
zero captured training warnings and an independent repeat of all 18 CSVs.
The restoration checks verify those retained artifacts and rescore saved models;
they do not claim another full training rerun.

Exact-byte Git attributes protect the restored sensitivity bundles and their
source campaign from line-ending conversion. In the previous commit, Git stored
LF for files whose manifests hashed the Windows CRLF bytes; Windows validation
passed but a Linux checkout could differ. This restoration stores the exact
manifest-verified historical bytes with `-text`, including the source campaign.
These are byte-preservation corrections, not changes to numerical results.
Testing a clean Git archive also exposed six existing historical log files
excluded by the generic `*.log` rule, despite being required by retained
manifests. Their original local bytes are included explicitly. The same
byte-preservation rule covers the other three manifest-tested historical bundles.

The six expanded representations in the supplied paper are outside this MLP
repair. Their results are not reconstructed from publication numbers and are
not newly validated by this commit.
