"""Portable final models for the audited R1 sweep, with frozen feature order/width."""
from dataclasses import dataclass, replace
import numpy as np
from .parametrized_kernels import EncoderSpec, kernel_matrices


@dataclass
class FrozenParametrizedKernel:
    features: tuple[str, ...]
    scaler: object
    train_scaled: np.ndarray
    classifier: object
    spec: EncoderSpec
    threshold: float
    realized_gamma: float | None

    def decision_function(self, frame):
        values=self.scaler.transform(frame[list(self.features)].to_numpy(float))
        spec=self.spec
        if self.realized_gamma is not None:
            spec=replace(spec,gamma=float(self.realized_gamma))
        _,cross,_=kernel_matrices(spec,self.train_scaled,values)
        return self.classifier.decision_function(cross)

    def predict(self, frame):
        return (self.decision_function(frame)>=self.threshold).astype(int)
