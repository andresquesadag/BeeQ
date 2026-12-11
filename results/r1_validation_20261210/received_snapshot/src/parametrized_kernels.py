"""Parametrized statevector encoders for the two proposed BeeQ kernels.

Implements, as exact NumPy statevector simulations with no trainable
parameters, the two candidate similarity functions described in
``docs/iqp_exploration/PROPUESTA_GEOMETRIA_DOS_KERNELS.md``:

K_F  Fidelity with data re-uploading and a non-commuting intermediate
     entangler::

         E_s(z) = kron_i RZ(s z_i) RY(s z_i)
         C_E    = prod_{(i,j) in E} CZ_ij
         |psi>  = E_s(z) C_E E_s(z) |0...0>        (L = 2 loads)
         K_F    = |<psi(z)|psi(z')>|^2

K_P  Projected kernel on local Pauli expectations plus connected pair
     correlations on the declared edge set::

         m_i^a      = <sigma_i^a>
         c_ij^ab    = <sigma_i^a sigma_j^b> - m_i^a m_j^b
         v(z)       = [ m / sqrt(3 d) , sqrt(eta) c_E / sqrt(9 |E|) ]
         K_P        = exp(-gamma ||v(z) - v(z')||^2)

Both are positive semidefinite by construction: K_F is a Gram matrix of
rank-one projectors, K_P is a Gaussian kernel on a fixed real vector.

Bit convention matches :func:`src.quantum_feature_maps.iqp_zz_linear_statevectors`:
basis index ``x`` carries qubit ``i`` in bit ``i`` (little endian), and qubit
``i`` holds the descriptor at position ``i`` of the declared feature order.

Nothing here reads labels. Scaling of ``z`` is the caller's responsibility and
must be fitted on training rows only.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

PAULI = {
    "X": np.array([[0.0, 1.0], [1.0, 0.0]], dtype=complex),
    "Y": np.array([[0.0, -1.0j], [1.0j, 0.0]], dtype=complex),
    "Z": np.array([[1.0, 0.0], [0.0, -1.0]], dtype=complex),
}
PAULI_AXES = ("X", "Y", "Z")


def chain_edges(n_qubits: int) -> tuple[tuple[int, int], ...]:
    """Open nearest-neighbour chain in the declared descriptor order."""

    if n_qubits < 1:
        raise ValueError("n_qubits must be at least 1")
    return tuple((i, i + 1) for i in range(n_qubits - 1))


def all_pair_edges(n_qubits: int) -> tuple[tuple[int, int], ...]:
    """Complete pair set, used only as a declared diagnostic."""

    if n_qubits < 1:
        raise ValueError("n_qubits must be at least 1")
    return tuple(
        (i, j) for i in range(n_qubits) for j in range(i + 1, n_qubits)
    )


def _validate(features: np.ndarray) -> np.ndarray:
    values = np.asarray(features, dtype=float)
    if values.ndim != 2 or values.shape[1] < 1:
        raise ValueError("features must have shape (samples, qubits)")
    if not np.isfinite(values).all():
        raise ValueError("features must be finite")
    return values


def _validate_edges(
    edges: tuple[tuple[int, int], ...], n_qubits: int
) -> tuple[tuple[int, int], ...]:
    checked = []
    for left, right in edges:
        a, b = int(left), int(right)
        if not (0 <= a < n_qubits and 0 <= b < n_qubits):
            raise ValueError(f"edge ({a}, {b}) outside 0..{n_qubits - 1}")
        if a == b:
            raise ValueError("self-edges are not allowed")
        checked.append((min(a, b), max(a, b)))
    if len(set(checked)) != len(checked):
        raise ValueError("duplicate edges are not allowed")
    return tuple(checked)


@lru_cache(maxsize=64)
def _cz_signs(n_qubits: int, edges: tuple[tuple[int, int], ...]) -> np.ndarray:
    """Diagonal of prod CZ_ij over the basis, as +-1 floats."""

    dimension = 1 << n_qubits
    basis = np.arange(dimension, dtype=np.int64)
    parity = np.zeros(dimension, dtype=np.int64)
    for left, right in edges:
        parity += ((basis >> left) & 1) * ((basis >> right) & 1)
    return (1.0 - 2.0 * (parity & 1)).astype(float)


def _load_matrices(angles: np.ndarray) -> np.ndarray:
    """Per-sample, per-qubit 2x2 matrices for RZ(theta) RY(theta)."""

    half = angles / 2.0
    cos, sin = np.cos(half), np.sin(half)
    phase_minus = np.exp(-1j * half)
    phase_plus = np.exp(1j * half)
    matrices = np.empty(angles.shape + (2, 2), dtype=complex)
    matrices[..., 0, 0] = phase_minus * cos
    matrices[..., 0, 1] = -phase_minus * sin
    matrices[..., 1, 0] = phase_plus * sin
    matrices[..., 1, 1] = phase_plus * cos
    return matrices


def _apply_single_qubit(
    state: np.ndarray, matrices: np.ndarray, qubit: int, n_qubits: int
) -> np.ndarray:
    """Apply per-sample 2x2 matrices on ``qubit`` of a batch of statevectors."""

    samples = state.shape[0]
    low = 1 << qubit
    high = 1 << (n_qubits - qubit - 1)
    block = state.reshape(samples, high, 2, low)
    updated = np.einsum("nij,nhjl->nhil", matrices, block, optimize=True)
    return updated.reshape(samples, 1 << n_qubits)


def reupload_statevectors(
    features: np.ndarray,
    *,
    scale: float,
    layers: int = 2,
    edges: tuple[tuple[int, int], ...] | None = None,
    entangler: bool = True,
) -> np.ndarray:
    """Exact statevectors of ``E_s(z) [C_E E_s(z)]^(layers-1) |0>``.

    Operators act right to left: the first data load hits ``|0...0>``, every
    later load is preceded by the entangler when ``entangler`` is true.
    ``layers=1`` is the separable reference of this encoder, ``entangler=False``
    keeps every load but removes all two-qubit interaction.
    """

    values = _validate(features)
    if layers < 1:
        raise ValueError("layers must be at least 1")
    n_qubits = values.shape[1]
    edge_set = chain_edges(n_qubits) if edges is None else _validate_edges(edges, n_qubits)
    angles = float(scale) * values

    # First load on |0...0> is the product state, built without gate algebra.
    # Qubits are appended most significant first, because the factor added last
    # becomes the fastest-varying index: that places qubit i in bit i, the
    # little-endian convention _apply_single_qubit and _cz_signs both assume.
    matrices = _load_matrices(angles)
    state = np.ones((len(values), 1), dtype=complex)
    for qubit in reversed(range(n_qubits)):
        column = matrices[:, qubit, :, 0]
        state = (state[:, :, None] * column[:, None, :]).reshape(len(values), -1)

    if layers > 1 and entangler and edge_set:
        signs = _cz_signs(n_qubits, edge_set)
    else:
        signs = None

    for _ in range(layers - 1):
        if signs is not None:
            state = state * signs[None, :]
        for qubit in range(n_qubits):
            state = _apply_single_qubit(state, matrices[:, qubit], qubit, n_qubits)

    norms = np.linalg.norm(state, axis=1)
    if not np.allclose(norms, 1.0, atol=1e-10):
        raise AssertionError("statevectors must stay normalized")
    return state


def _isolate(state: np.ndarray, qubits: tuple[int, ...], n_qubits: int) -> np.ndarray:
    """Move ``qubits`` to the front, returning shape (samples, 2**k, rest)."""

    samples = state.shape[0]
    tensor = state.reshape((samples,) + (2,) * n_qubits)
    # Axis 1 is the most significant bit, so qubit i sits on axis n_qubits - i.
    sources = [n_qubits - q for q in qubits]
    targets = list(range(1, len(qubits) + 1))
    moved = np.moveaxis(tensor, sources, targets)
    return moved.reshape(samples, 1 << len(qubits), -1)


def reduced_density_matrices(
    states: np.ndarray, qubits: tuple[int, ...], n_qubits: int
) -> np.ndarray:
    """Reduced density matrices on ``qubits`` for a batch of statevectors."""

    block = _isolate(states, qubits, n_qubits)
    return np.einsum("nar,nbr->nab", block, block.conj(), optimize=True)


def _expectation(rho: np.ndarray, operator: np.ndarray) -> np.ndarray:
    values = np.einsum("nab,ba->n", rho, operator, optimize=True)
    maximum = float(np.abs(values.imag).max()) if len(values) else 0.0
    if maximum > 1e-8:
        raise AssertionError(f"expectation has imaginary part {maximum}")
    return values.real


def pauli_observables(
    states: np.ndarray,
    *,
    n_qubits: int,
    edges: tuple[tuple[int, int], ...],
) -> tuple[np.ndarray, np.ndarray]:
    """Local expectations and connected pair correlations.

    Returns ``(m, c)`` with ``m`` of shape ``(samples, n_qubits, 3)`` and ``c``
    of shape ``(samples, len(edges), 3, 3)`` indexed by ``PAULI_AXES``.
    """

    array = np.asarray(states, dtype=complex)
    if array.ndim != 2 or array.shape[1] != 1 << n_qubits:
        raise ValueError("states must have shape (samples, 2**n_qubits)")
    samples = array.shape[0]

    local = np.empty((samples, n_qubits, 3), dtype=float)
    for qubit in range(n_qubits):
        rho = reduced_density_matrices(array, (qubit,), n_qubits)
        for index, axis in enumerate(PAULI_AXES):
            local[:, qubit, index] = _expectation(rho, PAULI[axis])

    connected = np.empty((samples, len(edges), 3, 3), dtype=float)
    for position, (left, right) in enumerate(edges):
        rho = reduced_density_matrices(array, (left, right), n_qubits)
        for a, first in enumerate(PAULI_AXES):
            for b, second in enumerate(PAULI_AXES):
                joint = _expectation(rho, np.kron(PAULI[first], PAULI[second]))
                connected[:, position, a, b] = (
                    joint - local[:, left, a] * local[:, right, b]
                )
    return local, connected


def observable_features(
    states: np.ndarray,
    *,
    n_qubits: int,
    edges: tuple[tuple[int, int], ...],
    eta: float = 1.0,
) -> np.ndarray:
    """Block-normalized real summary ``v(z)`` of the projected kernel.

    The local block is divided by ``sqrt(3 d)`` and the correlation block by
    ``sqrt(9 |E|)``, so that adding observables does not by itself change the
    effective Gaussian width. ``eta=0`` drops the correlation block, which is
    exactly equivalent to keeping it multiplied by zero.
    """

    if eta < 0:
        raise ValueError("eta must be non-negative")
    local, connected = pauli_observables(states, n_qubits=n_qubits, edges=edges)
    samples = local.shape[0]
    blocks = [local.reshape(samples, -1) / np.sqrt(3.0 * n_qubits)]
    if eta > 0 and len(edges):
        blocks.append(
            np.sqrt(eta)
            * connected.reshape(samples, -1)
            / np.sqrt(9.0 * len(edges))
        )
    return np.concatenate(blocks, axis=1)


def squared_distances(left: np.ndarray, right: np.ndarray | None = None) -> np.ndarray:
    """Pairwise squared Euclidean distances, clipped at zero."""

    a = np.asarray(left, dtype=float)
    b = a if right is None else np.asarray(right, dtype=float)
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != b.shape[1]:
        raise ValueError("inputs must be 2D with matching width")
    distances = (
        np.sum(a**2, axis=1)[:, None]
        + np.sum(b**2, axis=1)[None, :]
        - 2.0 * a @ b.T
    )
    np.maximum(distances, 0.0, out=distances)
    if right is None:
        np.fill_diagonal(distances, 0.0)
        distances = (distances + distances.T) / 2.0
    return distances


#: Relative tolerance below which two training rows count as coincident. The
#: squared-distance identity ``|a|^2 + |b|^2 - 2 a.b`` loses all significant
#: digits for genuinely equal rows and returns values around 1e-16 instead of
#: exactly zero, so an exact test for zero would read float noise as a real
#: separation and hand back an astronomically large width.
TIE_RELATIVE_TOLERANCE = 1e-9


def distance_diagnostics(train_distances: np.ndarray) -> dict[str, float]:
    """Training-only summary of a squared-distance matrix, plus the width rule.

    Uses the strictly upper triangle, so no validation, holdout or external row
    and no label takes part.

    A pair counts as coincident when its squared distance falls at or below
    ``TIE_RELATIVE_TOLERANCE`` times the mean squared distance. Discrete
    descriptors can push ``TIED_PAIR_FRACTION`` past one half, which makes the
    plain median a tie and the usual heuristic undefined. The declared rule is
    then to take the median of the distances above tolerance and record that it
    was used; a summary with no separated pair at all is genuinely degenerate
    and raises.
    """

    matrix = np.asarray(train_distances, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("expected a square training distance matrix")
    if matrix.shape[0] < 2:
        raise ValueError("median heuristic needs at least two training rows")
    upper = matrix[np.triu_indices(matrix.shape[0], 1)]
    if not np.isfinite(upper).all():
        raise ValueError("training squared distances must be finite")
    mean = float(upper.mean())
    tolerance = TIE_RELATIVE_TOLERANCE * mean
    if not np.isfinite(mean) or mean <= 0:
        raise ValueError(
            "every training pair is coincident under the observable summary, "
            "so no Gaussian width is defined"
        )
    plain = float(np.median(upper))
    separated = upper[upper > tolerance]
    if separated.size == 0:
        raise ValueError(
            "no training pair is separated beyond numerical tolerance under "
            "the observable summary, so no Gaussian width is defined"
        )
    fallback = plain <= tolerance
    reference = float(np.median(separated)) if fallback else plain
    return {
        "MEDIAN_SQUARED_DISTANCE": plain,
        "MEAN_SQUARED_DISTANCE": mean,
        "TIE_TOLERANCE": tolerance,
        "TIED_PAIR_FRACTION": float((upper <= tolerance).mean()),
        "SEPARATED_MEDIAN_SQUARED_DISTANCE": float(np.median(separated)),
        "WIDTH_REFERENCE_SQUARED_DISTANCE": reference,
        "USED_SEPARATED_MEDIAN_FALLBACK": float(fallback),
        "MEDIAN_HEURISTIC_GAMMA": 1.0 / reference,
    }


def median_gamma(train_distances: np.ndarray) -> float:
    """Training-only median heuristic for the Gaussian width.

    ``1 / median(d^2)`` over training pairs, with the declared positive-median
    fallback described in :func:`distance_diagnostics`.
    """

    return distance_diagnostics(train_distances)["MEDIAN_HEURISTIC_GAMMA"]


def fidelity_from_states(
    states: np.ndarray, other: np.ndarray | None = None
) -> np.ndarray:
    """``|<psi|psi'>|^2`` for batches of already normalized statevectors."""

    left = np.asarray(states, dtype=complex)
    right = left if other is None else np.asarray(other, dtype=complex)
    if left.shape[1] != right.shape[1]:
        raise ValueError("statevector dimensions must match")
    kernel = np.abs(left @ right.conj().T) ** 2
    return np.clip(kernel.real, 0.0, 1.0)


@dataclass(frozen=True)
class EncoderSpec:
    """Frozen description of one encoder plus readout.

    ``family`` selects the similarity function, every other field is a declared
    mapping parameter. The Gaussian width is set one of two declared ways:
    ``gamma`` fixes it absolutely, and ``gamma`` left at ``None`` takes
    ``gamma_multiplier`` times the per-training-partition median heuristic. Both
    routes read training rows only, never validation, holdout, external rows or
    labels.
    """

    family: str
    scale: float
    layers: int = 2
    entangler: bool = True
    edge_mode: str = "chain"
    eta: float = 1.0
    gamma: float | None = None
    gamma_multiplier: float = 1.0
    interaction_strength: float = 1.0

    def __post_init__(self) -> None:
        if self.gamma is not None and float(self.gamma) <= 0:
            raise ValueError("gamma must be positive when fixed absolutely")
        if float(self.gamma_multiplier) <= 0:
            raise ValueError("gamma_multiplier must be positive")

    def edges(self, n_qubits: int) -> tuple[tuple[int, int], ...]:
        if self.edge_mode == "chain":
            return chain_edges(n_qubits)
        if self.edge_mode == "all_pairs":
            return all_pair_edges(n_qubits)
        raise ValueError(f"unknown edge_mode: {self.edge_mode}")

    def kernel_params(self) -> dict[str, float | int | str]:
        """Parameters that identify this kernel, for audit tables."""

        if self.family.startswith("rbf"):
            return {
                "family": self.family,
                "gamma_mode": "fixed" if self.gamma is not None else "median_heuristic",
                "gamma_fixed": None if self.gamma is None else float(self.gamma),
                "gamma_multiplier": float(self.gamma_multiplier),
            }
        if self.family == "iqp_zz":
            return {
                "family": self.family,
                "feature_scale": float(self.scale),
                "interaction_strength": float(self.interaction_strength),
            }
        if self.family.startswith("fidelity"):
            return {
                "family": self.family,
                "feature_scale": float(self.scale),
                "layers": int(self.layers),
                "entangler": bool(self.entangler),
                "edge_mode": self.edge_mode,
            }
        if self.family.startswith("projected"):
            return {
                "family": self.family,
                "feature_scale": float(self.scale),
                "layers": int(self.layers),
                "entangler": bool(self.entangler),
                "edge_mode": self.edge_mode,
                "eta": float(self.eta),
                "gamma_mode": "fixed" if self.gamma is not None else "median_heuristic",
                "gamma_fixed": None if self.gamma is None else float(self.gamma),
                "gamma_multiplier": float(self.gamma_multiplier),
            }
        raise ValueError(f"unknown family: {self.family}")


def _iqp_states(
    values: np.ndarray, *, scale: float, interaction_strength: float
) -> np.ndarray:
    from .quantum_feature_maps import iqp_zz_linear_statevectors

    return iqp_zz_linear_statevectors(
        values * float(scale), interaction_strength=float(interaction_strength)
    )


def kernel_matrices(
    spec: EncoderSpec,
    train: np.ndarray,
    evaluate: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray | None, dict[str, float]]:
    """Training Gram and optional cross-kernel for one encoder spec.

    Returns ``(gram, cross, diagnostics)``. ``diagnostics`` carries the realized
    Gaussian width for the projected families, which is derived from ``train``
    only.
    """

    left = _validate(train)
    n_qubits = left.shape[1]
    right = None if evaluate is None else _validate(evaluate)
    if right is not None and right.shape[1] != n_qubits:
        raise ValueError("train and evaluate must share the descriptor count")
    diagnostics: dict[str, float] = {}

    if spec.family.startswith("rbf"):
        # Purely classical control: the same width rule, applied straight to the
        # standardized descriptors, with no state and no circuit. With the
        # median heuristic this kernel is exactly invariant to the feature
        # scale, because the scale cancels between the distances and the width,
        # so it carries no `scale` parameter at all.
        train_d2 = squared_distances(left)
        measured = distance_diagnostics(train_d2)
        base = measured["MEDIAN_HEURISTIC_GAMMA"]
        gamma = (
            float(spec.gamma)
            if spec.gamma is not None
            else float(spec.gamma_multiplier) * base
        )
        diagnostics.update(measured)
        diagnostics["gamma"] = gamma
        diagnostics["observable_dimension"] = float(left.shape[1])
        cross = (
            None
            if right is None
            else np.exp(-gamma * squared_distances(right, left))
        )
        return np.exp(-gamma * train_d2), cross, diagnostics

    if spec.family == "iqp_zz":
        states = _iqp_states(
            left, scale=spec.scale, interaction_strength=spec.interaction_strength
        )
        other = (
            None
            if right is None
            else _iqp_states(
                right,
                scale=spec.scale,
                interaction_strength=spec.interaction_strength,
            )
        )
        gram = fidelity_from_states(states)
        cross = None if other is None else fidelity_from_states(other, states)
        return gram, cross, diagnostics

    states = reupload_statevectors(
        left,
        scale=spec.scale,
        layers=spec.layers,
        edges=spec.edges(n_qubits),
        entangler=spec.entangler,
    )
    other = (
        None
        if right is None
        else reupload_statevectors(
            right,
            scale=spec.scale,
            layers=spec.layers,
            edges=spec.edges(n_qubits),
            entangler=spec.entangler,
        )
    )

    if spec.family.startswith("fidelity"):
        gram = fidelity_from_states(states)
        cross = None if other is None else fidelity_from_states(other, states)
        return gram, cross, diagnostics

    if spec.family.startswith("projected"):
        edges = spec.edges(n_qubits)
        train_v = observable_features(
            states, n_qubits=n_qubits, edges=edges, eta=spec.eta
        )
        train_d2 = squared_distances(train_v)
        measured = distance_diagnostics(train_d2)
        base = measured["MEDIAN_HEURISTIC_GAMMA"]
        gamma = (
            float(spec.gamma)
            if spec.gamma is not None
            else float(spec.gamma_multiplier) * base
        )
        diagnostics.update(measured)
        diagnostics["gamma"] = gamma
        diagnostics["observable_dimension"] = float(train_v.shape[1])
        gram = np.exp(-gamma * train_d2)
        cross = None
        if other is not None:
            evaluate_v = observable_features(
                other, n_qubits=n_qubits, edges=edges, eta=spec.eta
            )
            cross = np.exp(-gamma * squared_distances(evaluate_v, train_v))
        return gram, cross, diagnostics

    raise ValueError(f"unknown family: {spec.family}")
