# Protocol revision R1: parametrized two-kernel sweep over d = 1..10

Revision of [`PROTOCOL.md`](PROTOCOL.md), which covered exactly three IQP-ZZ
conditions. This revision implements
[`PROPUESTA_GEOMETRIA_DOS_KERNELS.md`](PROPUESTA_GEOMETRIA_DOS_KERNELS.md) and
widens the encoder family and the qubit count. It preserves the splits, SVC
classifier, selection rule and threshold rule while adding encoder families.
The received text claimed prior agreement with a co-author; that agreement
could not be verified from the repository and is not used as validation evidence.

The received version is preserved in
`results/r1_validation_20261210/received_snapshot`. The completed validation
record and final interpretation are documented separately in
[`VALIDATION_R1_INDEPENDENT.md`](VALIDATION_R1_INDEPENDENT.md) and
[`HANDOFF_VALIDADO_FINAL_R1.md`](HANDOFF_VALIDADO_FINAL_R1.md); these become
authoritative only after the recorded audit passes. Historical source hashes
that differ from available files remain unresolved, even when newly archived
executions reproduce the numerical outputs.

## What is unchanged

Five frozen outer folds from `STRICT_CV_FOLD`; four inner
`StratifiedGroupKFold` splits on `BUTINA_CLUSTER_ID`;
`SVC(kernel='precomputed', class_weight='balanced')`; the historical scale grid
`{0.125, 0.25, 0.5, 1.0}` and `C` grid `{0.1, 1, 10, 100}`; selection by mean
inner-fold AUROC with ties broken by candidate index then `C`; one inner-OOF
threshold per condition under the existing MCC / balanced-accuracy tie rule;
`StandardScaler` fitted inside the training partition of every fit. The
historical holdout and CR8 are scored only after the Development selection is
fixed, and select nothing: not encoder, descriptor set, order, scale, width,
seed or threshold.

Before interpreting any new condition, the IQP-ZZ family must reproduce the
three published conditions. It does: `original_d10`, `ranked_d10` and
`ranked_d06` return 0.712991 ± 0.105589, 0.723018 ± 0.113685 and
0.657965 ± 0.088189 mean outer AUROC, with effective ranks 3.156, 3.161 and
2.022, matching
[`results/iqp_exploration/full_20261208_repeat`](../../results/iqp_exploration/full_20261208_repeat).

## What is new

### Two kernels, as frozen mappings

**K_F, fidelity with re-uploading and a non-commuting intermediate entangler.**
Per qubit the load is `RZ(s z_i) RY(s z_i)` acting on `|0>`, giving amplitudes
`[exp(-i s z_i / 2) cos(s z_i / 2), exp(+i s z_i / 2) sin(s z_i / 2)]`.
`E_s(z)` is the tensor product of those loads, `C_E` the open-chain product of
`CZ` on adjacent descriptor positions, and
`|psi(z)> = E_s(z) C_E E_s(z) |0>^{⊗d}` with operators applied right to left.
`K_F = |<psi(z)|psi(z')>|^2`. No trainable parameters. Qubit `i` carries the
descriptor at position `i` of the arm's order, in the little-endian convention
of `iqp_zz_linear_statevectors`.

**K_P, projected observables with pair correlations.** `m_i^a = <sigma_i^a>` for
all three local Paulis per qubit, `c_ij^ab = <sigma_i^a sigma_j^b> - m_i^a m_j^b`
for all nine combinations per open-chain edge,
`v(z) = [m / sqrt(3 d), sqrt(eta) c_E / sqrt(9 |E|)]`, and
`K_P = exp(-gamma ||v(z) - v(z')||^2)`. `eta = 1` is primary, `eta = 0` the
local-only control. At `d = 1` the edge set is empty, the correlation block is
the empty vector and is omitted, `v` is the three normalized local
expectations, and `eta` has no effect.

### Width, and why it is not a fixed number

The declared primary width is the training-only median heuristic, computed on
the training partition of each individual fit — inner folds and the OOF
threshold construction included — and then applied unchanged to the partition
being scored. This keeps K_P at **16 candidates**, budget-matched to K_F and to
IQP-ZZ, which is why it is the primary arm rather than a larger grid.

The frozen rule, agreed with the co-author:

1. Over unordered training pairs `i < j`, let `D` hold the squared distances
   `||v_i - v_j||^2`, and let `tol = 1e-9 * mean(D)`.
2. A pair with `d^2 <= tol` counts as **coincident**. The tolerance is
   relative, not exact: `|a|^2 + |b|^2 - 2 a.b` cancels catastrophically for
   equal rows and returns about `1e-16` rather than `0`, so an exact test for
   zero reads float noise as real separation.
3. If `median(D) > tol`, `gamma = 1 / median(D)`.
4. Otherwise `gamma = 1 / median(D_{>tol})`, over the separated pairs only.
5. Record `TIED_PAIR_FRACTION`, `TIE_TOLERANCE` and
   `USED_SEPARATED_MEDIAN_FALLBACK` for every fit.
6. Raise if no pair is separated beyond tolerance.

Step 2 is not a detail. Implemented with an exact zero test, the rule returned
`gamma ≈ 9e15` on the `ranked` arm at `d = 1` and collapsed K_P to the
identity, while reporting a tied-pair fraction of 0.011 instead of the true
0.779. `tests/test_parametrized_kernels.py` carries that regression.

Two larger-budget width arms are reported separately at **48 candidates** and
are never described as budget-matched: `projected_grid_absolute` with
`gamma ∈ {0.1, 1, 10}` as the co-author specified, and
`projected_grid_median` with `gamma ∈ {0.5, 1, 2} ×` the median heuristic.
Both are needed because the block normalization makes `||v - v'||^2` small:
on Development at `s = 0.125` its median is about 0.03, so the absolute grid
sits in a near-constant-kernel regime and is expected to be dominated by width
rather than by the encoder. Recording both is the only way to tell a width
artefact from an encoder effect, which the proposal explicitly demands.

### Three representation arms at every d

| Arm | Descriptor order at qubit count `d` |
|---|---|
| `original` | first `d` of `X10_FEATURES` |
| `ranked` | first `d` of the retrospective ranked order |
| `ranked_original` | the `ranked` prefix's descriptor **set**, restored to its original relative order |

`ranked_original` generalizes the existing `same6_original_order` diagnostic to
every `d`, so a change of descriptor **set** and a change of **order** can be
told apart at each qubit count rather than only at six.

Duplicate endpoints are recorded in `ARM_REPRESENTATION_MAP.csv` and fitted
exactly once: at `d = 10` `ranked_original` is the `original` arm, and at
`d = 1` it is the `ranked` arm, where order cannot matter. 30 arm cells reduce
to 28 distinct descriptor orders.

### Families

| Family | Role | Candidates |
|---|---|---:|
| `iqp_zz` | published reference encoder, now swept over `d` | 16 |
| `fidelity_reupload` | K_F, `L = 2`, CZ chain | 16 |
| `fidelity_noentangle` | K_F control: both loads, no CZ | 16 |
| `fidelity_single` | K_F control: one load, separable reference of this encoder | 16 |
| `projected_median` | K_P primary, `eta = 1`, median-heuristic width | 16 |
| `projected_local` | K_P readout ablation, `eta = 0` | 16 |
| `projected_grid_absolute` | larger budget, `gamma ∈ {0.1, 1, 10}` | 48 |
| `projected_grid_median` | larger budget, `gamma ∈ {0.5, 1, 2} ×` median | 48 |
| `projected_local_noentangle` | control: projected readout, `L=2`, entangler off | 16 |
| `projected_local_single` | control: projected readout, `L=1`, entangler off | 16 |
| `rbf_median` | classical control: the same width rule on the standardized descriptors | 16 |
| `rbf_fixed` | classical control: the historical fixed-width grid | 16 |

The two no-entangler projected families isolate whether any two-qubit content
survives in the readout that carries the only holdout margin of the study. With
the entangler off the state is a product, so each local expectation is a
function of its own descriptor alone and the kernel reduces to a classical
trigonometric RBF of the same dimension `3d`. They hold the representation
dimension fixed and remove only the entanglement, which neither the descriptor
RBF nor the family comparison can do. Results in
`results/parametrized_noentangle`.

The two classical controls were added after the first pass, because the
projected kernel's margin could come from the quantum state or from its
training-only width rule and the two are separable. `rbf_median` applies the
identical median heuristic straight to the standardized descriptors, with no
state and no circuit. With that width rule the kernel is **exactly invariant to
the feature scale**, since the scale cancels between the distances and the
width, so it carries no scale parameter and its 16 candidates come from four
width multipliers `{0.25, 0.5, 1, 2}` times four `C` values. Both controls run
under the identical nested protocol, in
`results/parametrized_classical`. Without them the study cannot say whether any
result is about quantum states at all.

`fidelity_single` is the separable reference **of this encoder** and must not be
confused with the historical Product/RY kernel: the `RZ` phases do not cancel
in the per-qubit overlap, so the two differ.

## Two stages, deliberately separated

**Stage A, `src/parametrized_geometry.py`** answers "what changes at common
parameters". Development rows only; the descriptor scaler is fitted on all 712
rows, which is a geometry-only convention matching
`src/iqp_geometry_control.py` and is not a predictive protocol. `s = 0.125` is
the single anchor comparable with `results/iqp_geometry_control`; the whole
scale grid is swept for sensitivity and no scale is chosen here. Labels enter
one column family only, the centered kernel-target alignment, and only on
training rows of the frozen outer folds.

**Stage B, `src/parametrized_sweep.py`** answers "what geometry the selected
model produces", under the unchanged nested protocol. That contrast mixes
architecture with hyperparameter selection and is not an order effect on its
own.

## Verification required before interpretation

Implemented in `tests/test_parametrized_kernels.py`, 24 checks, all passing:

* both encoders verified against an independent dense `kron` construction built
  from a separately stated bit convention, for `L ∈ {1, 2, 3}`, with and
  without the entangler, on the chain and on all pairs;
* every family finite, symmetric, unit-diagonal, PSD, and `K_F ∈ [0, 1]`;
* cross-kernel rows equal to the corresponding Gram rows;
* connected correlators exactly zero for a product-state encoder without CZ;
* `eta = 0` ignores the pair block, and the local block is unchanged by `eta`;
* chain reversal preserves both kernels, confirming that relabeling is not a
  source of diversity;
* `C_E` applied only as a trailing common layer cancels in `K_F`, reproducing
  the separable kernel — the degenerate design the proposal rules out;
* `r` non-interacting copies send `K_F` to `K_F^r`, and one cross-copy edge
  breaks that identity;
* an uncoupled, data-independent ancilla leaves `K_F` unchanged;
* the median heuristic reads only the matrix it is handed;
* the width rule's tie test is numerical, not exact, and does not collapse the
  kernel to the identity on a discrete descriptor;
* the width rule raises when no pair is separated;
* the `iqp_zz` family reproduces the historical feature map exactly.

The received narrative describes two earlier defects as having been found
and fixed. The archived source versions needed to reconstruct that historical
sequence were not recovered during validation. The current tests check the
corrected behavior; they do not establish when or by whom it was corrected.
The reported defects, both invisible to the published kernels, were:

* **Bit convention.** The product-state fast path built qubits
  least-significant-first while the gate application and the CZ diagonal
  assumed little-endian, so qubit `i` was not in bit `i`. The existing
  `angle_product` and `iqp_zz` kernels are invariant to that relabeling and
  never exposed it; K_F and K_P are not. Caught by the dense-`kron` comparison.
* **Exact-zero tie test.** Described under the width rule above. Caught by the
  `ranked` arm at `d = 1` failing outright, then by the regression test.

## Descriptor discreteness, and what it does to the small-d arms

The ranked order was chosen post hoc using full-Development univariate AUROC.
Its first descriptor, `n_OP`, has only five distinct values across the 712
Development molecules, and 624 of them share one value, so 77.9% of its
unordered pairs tie. Measured tied-pair fractions on Development: `n_OP` 0.779,
`NumHDonors` 0.359, `nHalogen` 0.340, `NumAromaticRings` 0.295,
`NumRotatableBonds` 0.100, `MolLogP` 0.000.

Consequently, small-`d` comparisons confound descriptor identity and
discreteness with representation size and circuit order. Tie diagnostics are
reported beside the predictive curves — per-descriptor distinct-value counts
and tied-pair fractions, and each arm's coincident-pair fraction in the K_P
observable vectors — and every such comparison is read as exploratory, never as
an isolated qubit-count effect or an isolated order effect. During nested
evaluation every tie diagnostic is computed from the training partition only;
the full-Development statistic quoted above sets no model parameter.

Arms `ranked` and `ranked_original` remain the matched-set order comparison and
are unaffected by this, since they hold the descriptor set fixed.

## Standing limits

Every estimate produced under this revision is exploratory and retrospective.
The descriptor ranking was read off full-Development univariate AUROC and both
external sets were observed before this design, so no number here is
confirmatory, and a reused holdout or CR8 evaluation does not become
confirmatory by being reused. Two CR8 positives support no population
inference. A non-zero `c` is not a test of entanglement, not a statistical
association between dataset columns, and not a toxicological interaction. A
larger effective rank is not better generalization. These circuits are not
claimed to be classically hard: fixed-depth chains may well admit efficient
tensor-network contraction.
