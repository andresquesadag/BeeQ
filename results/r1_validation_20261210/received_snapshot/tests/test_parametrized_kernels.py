"""Independent checks of the two parametrized BeeQ kernel candidates.

Every circuit assertion is verified against a brute-force dense construction
built from an independent convention statement, not against the module's own
reshaping algebra.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.parametrized_kernels import (
    PAULI,
    EncoderSpec,
    all_pair_edges,
    chain_edges,
    fidelity_from_states,
    kernel_matrices,
    median_gamma,
    observable_features,
    pauli_observables,
    reupload_statevectors,
    squared_distances,
)
from src.quantum_feature_maps import angle_product_statevectors


def _load_gate(angle: float) -> np.ndarray:
    """RZ(angle) RY(angle) as a dense 2x2 matrix."""

    half = angle / 2.0
    ry = np.array(
        [[np.cos(half), -np.sin(half)], [np.sin(half), np.cos(half)]], dtype=complex
    )
    rz = np.diag([np.exp(-1j * half), np.exp(1j * half)]).astype(complex)
    return rz @ ry


def _dense_operator(single: list[np.ndarray]) -> np.ndarray:
    """Tensor product for the little-endian basis index sum_i b_i 2**i.

    Flat index ``x`` reshaped C-order into ``(2,) * d`` puts qubit ``d-1`` on the
    leading axis, so the dense operator is ``kron(U_{d-1}, ..., U_0)``.
    """

    operator = np.array([[1.0]], dtype=complex)
    for matrix in reversed(single):
        operator = np.kron(operator, matrix)
    return operator


def _dense_cz(n_qubits: int, edges: tuple[tuple[int, int], ...]) -> np.ndarray:
    dimension = 1 << n_qubits
    basis = np.arange(dimension)
    parity = np.zeros(dimension, dtype=int)
    for left, right in edges:
        parity += ((basis >> left) & 1) * ((basis >> right) & 1)
    return np.diag(1.0 - 2.0 * (parity % 2)).astype(complex)


def _dense_reupload(
    row: np.ndarray,
    *,
    scale: float,
    layers: int,
    edges: tuple[tuple[int, int], ...],
    entangler: bool,
) -> np.ndarray:
    n_qubits = len(row)
    load = _dense_operator([_load_gate(scale * value) for value in row])
    cz = _dense_cz(n_qubits, edges)
    state = np.zeros(1 << n_qubits, dtype=complex)
    state[0] = 1.0
    state = load @ state
    for _ in range(layers - 1):
        if entangler:
            state = cz @ state
        state = load @ state
    return state


def _dense_pauli(axis: str, qubit: int, n_qubits: int) -> np.ndarray:
    single = [np.eye(2, dtype=complex) for _ in range(n_qubits)]
    single[qubit] = PAULI[axis]
    return _dense_operator(single)


@pytest.fixture
def sample() -> np.ndarray:
    generator = np.random.default_rng(20261208)
    return generator.normal(size=(7, 4))


def test_reupload_matches_dense_construction(sample):
    edges = chain_edges(sample.shape[1])
    for layers in (1, 2, 3):
        for entangler in (True, False):
            states = reupload_statevectors(
                sample, scale=0.7, layers=layers, edges=edges, entangler=entangler
            )
            expected = np.stack(
                [
                    _dense_reupload(
                        row,
                        scale=0.7,
                        layers=layers,
                        edges=edges,
                        entangler=entangler,
                    )
                    for row in sample
                ]
            )
            assert np.allclose(states, expected, atol=1e-12)


def test_reupload_matches_dense_on_all_pairs(sample):
    edges = all_pair_edges(sample.shape[1])
    states = reupload_statevectors(sample, scale=0.4, layers=2, edges=edges)
    expected = np.stack(
        [
            _dense_reupload(row, scale=0.4, layers=2, edges=edges, entangler=True)
            for row in sample
        ]
    )
    assert np.allclose(states, expected, atol=1e-12)


def test_single_load_is_separable_and_matches_angle_product_kernel(sample):
    """One load with no entangler is a product state over the qubits.

    Its fidelity factorizes per qubit, and the RZ phases do NOT cancel: each
    factor is ``|e^{i d} cos cos' + e^{-i d} sin sin'|^2`` with
    ``d = (theta - theta')/2``. That is strictly different from the historical
    RY-only product kernel, which is the point of keeping both as separate
    references. Comparing kernels rather than amplitudes also keeps the check
    free of any basis-ordering convention.
    """

    states = reupload_statevectors(sample, scale=0.5, layers=1)
    factorized = np.ones((len(sample), len(sample)))
    ry_only = np.ones((len(sample), len(sample)))
    for qubit in range(sample.shape[1]):
        half = 0.5 * sample[:, qubit] / 2.0
        cos, sin = np.cos(half), np.sin(half)
        delta = half[:, None] - half[None, :]
        overlap = np.exp(1j * delta) * np.outer(cos, cos) + np.exp(
            -1j * delta
        ) * np.outer(sin, sin)
        factorized *= np.abs(overlap) ** 2
        ry_only *= (np.outer(cos, cos) + np.outer(sin, sin)) ** 2
    assert np.allclose(fidelity_from_states(states), factorized, atol=1e-12)
    product = angle_product_statevectors(sample * 0.5)
    assert np.allclose(fidelity_from_states(product), ry_only, atol=1e-12)
    assert np.abs(factorized - ry_only).max() > 1e-3
    edges = chain_edges(sample.shape[1])
    _, connected = pauli_observables(
        states, n_qubits=sample.shape[1], edges=edges
    )
    assert np.abs(connected).max() < 1e-12


def test_final_common_entangler_cancels_in_fidelity(sample):
    """C_E applied after the only load leaves K_F equal to the separable kernel.

    This is the degenerate design the proposal rules out: the entangler has to
    sit between two data loads to reach the overlap at all.
    """

    n_qubits = sample.shape[1]
    product = reupload_statevectors(sample, scale=0.6, layers=1)
    signs = np.diag(_dense_cz(n_qubits, chain_edges(n_qubits))).real
    trailing = product * signs[None, :]
    assert np.allclose(
        fidelity_from_states(trailing), fidelity_from_states(product), atol=1e-12
    )


def test_two_loads_with_entangler_differ_from_separable(sample):
    separable = fidelity_from_states(
        reupload_statevectors(sample, scale=0.6, layers=2, entangler=False)
    )
    mixed = fidelity_from_states(
        reupload_statevectors(sample, scale=0.6, layers=2, entangler=True)
    )
    assert np.abs(mixed - separable).max() > 1e-3


def test_chain_reversal_is_a_relabeling(sample):
    """Reversing the descriptor order reverses the chain, so K_F is preserved."""

    forward = fidelity_from_states(
        reupload_statevectors(sample, scale=0.9, layers=2)
    )
    reversed_kernel = fidelity_from_states(
        reupload_statevectors(sample[:, ::-1], scale=0.9, layers=2)
    )
    assert np.allclose(forward, reversed_kernel, atol=1e-12)


def test_projected_kernel_is_invariant_under_chain_reversal(sample):
    n_qubits = sample.shape[1]
    edges = chain_edges(n_qubits)
    forward = observable_features(
        reupload_statevectors(sample, scale=0.9, layers=2),
        n_qubits=n_qubits,
        edges=edges,
    )
    backward = observable_features(
        reupload_statevectors(sample[:, ::-1], scale=0.9, layers=2),
        n_qubits=n_qubits,
        edges=edges,
    )
    assert np.allclose(
        squared_distances(forward), squared_distances(backward), atol=1e-10
    )


def test_pauli_observables_match_dense_expectations(sample):
    n_qubits = sample.shape[1]
    edges = chain_edges(n_qubits)
    states = reupload_statevectors(sample, scale=0.8, layers=2, edges=edges)
    local, connected = pauli_observables(states, n_qubits=n_qubits, edges=edges)
    axes = ("X", "Y", "Z")
    for index, axis in enumerate(axes):
        for qubit in range(n_qubits):
            operator = _dense_pauli(axis, qubit, n_qubits)
            expected = np.einsum(
                "ni,ij,nj->n", states.conj(), operator, states
            ).real
            assert np.allclose(local[:, qubit, index], expected, atol=1e-12)
    for position, (left, right) in enumerate(edges):
        for a, first in enumerate(axes):
            for b, second in enumerate(axes):
                operator = _dense_pauli(first, left, n_qubits) @ _dense_pauli(
                    second, right, n_qubits
                )
                joint = np.einsum(
                    "ni,ij,nj->n", states.conj(), operator, states
                ).real
                expected = joint - local[:, left, a] * local[:, right, b]
                assert np.allclose(connected[:, position, a, b], expected, atol=1e-12)


def test_observable_block_normalization_and_eta(sample):
    n_qubits = sample.shape[1]
    edges = chain_edges(n_qubits)
    states = reupload_statevectors(sample, scale=0.8, layers=2, edges=edges)
    local_only = observable_features(
        states, n_qubits=n_qubits, edges=edges, eta=0.0
    )
    both = observable_features(states, n_qubits=n_qubits, edges=edges, eta=1.0)
    assert local_only.shape[1] == 3 * n_qubits
    assert both.shape[1] == 3 * n_qubits + 9 * len(edges)
    assert np.allclose(both[:, : 3 * n_qubits], local_only, atol=1e-12)
    # Each block is bounded by construction, so widths stay comparable over d.
    assert np.linalg.norm(local_only, axis=1).max() <= 1.0 + 1e-9


def test_single_qubit_has_no_edges_and_stays_usable():
    values = np.linspace(-2.0, 2.0, 9).reshape(-1, 1)
    assert chain_edges(1) == ()
    states = reupload_statevectors(values, scale=0.5, layers=2)
    assert states.shape == (9, 2)
    vector = observable_features(states, n_qubits=1, edges=(), eta=1.0)
    assert vector.shape == (9, 3)
    gram, cross, diagnostics = kernel_matrices(
        EncoderSpec(family="projected", scale=0.5), values, values[:3]
    )
    assert gram.shape == (9, 9) and cross.shape == (3, 9)
    assert diagnostics["observable_dimension"] == 3.0


@pytest.mark.parametrize(
    "spec",
    [
        EncoderSpec(family="iqp_zz", scale=0.25),
        EncoderSpec(family="fidelity_reupload", scale=0.25),
        EncoderSpec(family="fidelity_noentangle", scale=0.25, entangler=False),
        EncoderSpec(family="fidelity_single", scale=0.25, layers=1),
        EncoderSpec(family="projected_grid", scale=0.25, gamma_multiplier=2.0),
        EncoderSpec(family="projected_local", scale=0.25, eta=0.0),
    ],
)
def test_every_family_is_psd_symmetric_and_bounded(spec, sample):
    gram, cross, _ = kernel_matrices(spec, sample, sample[:3])
    assert np.isfinite(gram).all() and np.isfinite(cross).all()
    assert np.abs(gram - gram.T).max() < 1e-12
    assert np.abs(np.diag(gram) - 1.0).max() < 1e-10
    assert np.linalg.eigvalsh((gram + gram.T) / 2.0).min() > -1e-9
    assert gram.min() >= -1e-12 and gram.max() <= 1.0 + 1e-12
    assert cross.shape == (3, len(sample))
    # Cross rows reproduce the Gram rows of the same points.
    assert np.allclose(cross, gram[:3, :], atol=1e-10)


def test_median_gamma_uses_training_only_and_is_positive(sample):
    states = reupload_statevectors(sample, scale=0.3, layers=2)
    vector = observable_features(
        states, n_qubits=sample.shape[1], edges=chain_edges(sample.shape[1])
    )
    distances = squared_distances(vector)
    gamma = median_gamma(distances)
    assert gamma > 0
    upper = distances[np.triu_indices(len(distances), 1)]
    assert np.isclose(gamma, 1.0 / np.median(upper))
    # Appending rows to the matrix must change the heuristic, proving it is not
    # computed from anything outside the matrix it is handed.
    assert median_gamma(distances[:4, :4]) != gamma


def test_width_rule_handles_a_discrete_descriptor():
    """A descriptor with few distinct values ties most pairs exactly.

    ``n_OP`` is the real case: 624 of 712 Development molecules share one value,
    so 78% of pairs are coincident and the plain median squared distance is
    exactly zero. The declared rule falls back to the median of the strictly
    positive distances and records that it did.
    """

    from src.parametrized_kernels import distance_diagnostics

    values = np.zeros((40, 1))
    values[:5, 0] = 1.0  # 87.5% of rows identical, so most pairs tie
    states = reupload_statevectors(values, scale=0.5, layers=2)
    vector = observable_features(states, n_qubits=1, edges=(), eta=1.0)
    distances = squared_distances(vector)
    measured = distance_diagnostics(distances)
    assert measured["MEDIAN_SQUARED_DISTANCE"] == 0.0
    assert measured["TIED_PAIR_FRACTION"] > 0.5
    assert measured["USED_SEPARATED_MEDIAN_FALLBACK"] == 1.0
    assert measured["MEDIAN_HEURISTIC_GAMMA"] == pytest.approx(
        1.0 / measured["SEPARATED_MEDIAN_SQUARED_DISTANCE"]
    )
    gram, _, diagnostics = kernel_matrices(
        EncoderSpec(family="projected", scale=0.5), values
    )
    assert np.linalg.eigvalsh(gram).min() > -1e-9
    assert diagnostics["USED_SEPARATED_MEDIAN_FALLBACK"] == 1.0


def test_tie_test_is_numerical_not_exact():
    """Equal rows give squared distances near 1e-16, not exactly zero.

    ``|a|^2 + |b|^2 - 2 a.b`` cancels catastrophically for equal rows. An exact
    test for zero therefore reads float noise as a real separation, takes its
    median, and returns a width of order 1e16, which collapses the kernel to the
    identity for near-duplicate molecules. This is the regression that the
    real ``n_OP`` arm exposed.
    """

    from src.parametrized_kernels import distance_diagnostics

    # Four coincident blocks, 90% of pairs tied, with the one-ulp residue the
    # real data showed instead of exact zeros.
    groups = np.repeat(np.arange(4), [34, 3, 2, 1])
    distances = (groups[:, None] != groups[None, :]).astype(float) * 0.18
    noise = 1.1102230246251565e-16
    tied_mask = (groups[:, None] == groups[None, :]) & ~np.eye(len(groups), dtype=bool)
    distances[tied_mask] = noise
    upper = distances[np.triu_indices(len(distances), 1)]
    assert (upper > 0).all(), "no pair is exactly zero, only noise-level"
    assert np.median(upper) == noise, "the plain median sits on the noise floor"

    measured = distance_diagnostics(distances)
    assert measured["TIED_PAIR_FRACTION"] > 0.5
    assert measured["USED_SEPARATED_MEDIAN_FALLBACK"] == 1.0
    assert measured["SEPARATED_MEDIAN_SQUARED_DISTANCE"] == pytest.approx(0.18)
    # An exact test for zero would have returned a width near 1e16 here.
    assert measured["MEDIAN_HEURISTIC_GAMMA"] == pytest.approx(1.0 / 0.18)
    gram = np.exp(-measured["MEDIAN_HEURISTIC_GAMMA"] * distances)
    assert np.abs(gram - np.eye(len(groups))).max() > 0.5, (
        "width must not collapse the kernel to the identity"
    )


def test_width_rule_raises_when_every_pair_is_coincident():
    from src.parametrized_kernels import distance_diagnostics

    values = np.full((12, 1), 0.3)
    states = reupload_statevectors(values, scale=0.5, layers=2)
    vector = observable_features(states, n_qubits=1, edges=(), eta=1.0)
    with pytest.raises(ValueError, match="coincident"):
        distance_diagnostics(squared_distances(vector))


def test_iqp_family_reproduces_historical_feature_map(sample):
    from src.quantum_feature_maps import iqp_zz_linear_statevectors

    spec = EncoderSpec(family="iqp_zz", scale=0.125, interaction_strength=1.0)
    gram, _, _ = kernel_matrices(spec, sample)
    states = iqp_zz_linear_statevectors(sample * 0.125, interaction_strength=1.0)
    expected = np.abs(states @ states.conj().T) ** 2
    assert np.allclose(gram, expected, atol=1e-12)


def test_independent_copies_raise_the_fidelity_to_a_power(sample):
    """Section 9: r non-interacting copies of the encoder send K to K**r.

    Duplicating descriptors onto more qubits without any cross-copy edge buys
    no new information, it only sharpens existing similarities. Adding one edge
    between the copies breaks the identity, which is the point of the check.
    """

    width = sample.shape[1]
    single = fidelity_from_states(
        reupload_statevectors(sample, scale=0.6, layers=2, edges=chain_edges(width))
    )
    doubled = np.hstack([sample, sample])
    within = chain_edges(width) + tuple(
        (left + width, right + width) for left, right in chain_edges(width)
    )
    copies = fidelity_from_states(
        reupload_statevectors(doubled, scale=0.6, layers=2, edges=within)
    )
    assert np.allclose(copies, single**2, atol=1e-12)
    coupled = fidelity_from_states(
        reupload_statevectors(
            doubled, scale=0.6, layers=2, edges=within + ((width - 1, width),)
        )
    )
    assert np.abs(coupled - single**2).max() > 1e-6


def test_separable_constant_ancilla_leaves_fidelity_unchanged(sample):
    """Section 9: an uncoupled, data-independent ancilla cannot change K_F."""

    width = sample.shape[1]
    edges = chain_edges(width)
    base = fidelity_from_states(
        reupload_statevectors(sample, scale=0.7, layers=2, edges=edges)
    )
    padded = np.hstack([sample, np.zeros((len(sample), 1))])
    with_ancilla = fidelity_from_states(
        reupload_statevectors(padded, scale=0.7, layers=2, edges=edges)
    )
    assert np.allclose(base, with_ancilla, atol=1e-12)


def test_all_pairs_differs_from_chain_for_projected(sample):
    chain = kernel_matrices(
        EncoderSpec(family="projected", scale=0.8, edge_mode="chain"), sample
    )[0]
    pairs = kernel_matrices(
        EncoderSpec(family="projected", scale=0.8, edge_mode="all_pairs"), sample
    )[0]
    assert np.abs(chain - pairs).max() > 1e-6
