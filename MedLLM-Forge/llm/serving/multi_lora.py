"""Request-local functional LoRA for MiniTransformer, without merging base weights."""

import hashlib
import threading
import torch


def fingerprint(model):
    digest = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        digest.update(name.encode())
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


class AdapterRegistry:
    def __init__(self, model):
        self.model = model
        self.base_fingerprint = fingerprint(model)
        self._versions = {}
        self._active = set()
        self._lock = threading.RLock()

    def register(self, identifier, base_fingerprint, matrices, trained=False, provenance="caller supplied"):
        if base_fingerprint != self.base_fingerprint:
            raise ValueError("Adapter base weight fingerprint mismatch")
        parameters = dict(self.model.named_parameters())
        clean = {}
        for name, pair in matrices.items():
            # Restrict adapters to attention Q/V projection matrices.
            if name not in parameters or not name.endswith(("attention.q.weight", "attention.v.weight")):
                raise ValueError("Unsupported adapter target")
            a, b, scale = pair
            shape = parameters[name].shape
            if (
                a.ndim != 2
                or b.ndim != 2
                or a.shape[0] != b.shape[1]
                or a.shape[1] != shape[1]
                or b.shape[0] != shape[0]
                or not torch.isfinite(a).all()
                or not torch.isfinite(b).all()
                or not isinstance(scale, (int, float))
                or not 0 < scale <= 100
            ):
                raise ValueError("Invalid low rank adapter matrices")
            clean[name] = (a.detach().clone(), b.detach().clone(), scale)
        if not clean:
            raise ValueError("Adapter has no target matrices")
        with self._lock:
            if identifier in self._versions:
                raise ValueError("Immutable adapter version already exists")
            self._versions[identifier] = {"matrices": clean, "trained": trained, "provenance": provenance}

    def activate(self, identifier, active=True):
        with self._lock:
            if identifier not in self._versions:
                raise ValueError("Unknown adapter")
            if active:
                self._active.add(identifier)
            else:
                self._active.discard(identifier)

    def list(self):
        with self._lock:
            return [
                {
                    "id": key,
                    "active": key in self._active,
                    "trained": value["trained"],
                    "provenance": value["provenance"],
                    "base_fingerprint": self.base_fingerprint,
                }
                for key, value in self._versions.items()
            ]

    def forward(self, input_ids, adapter_id=None, **kwargs):
        if adapter_id is None:
            return self.model(input_ids, **kwargs)
        with self._lock:
            if adapter_id not in self._active:
                raise ValueError("Adapter is inactive or unknown")
            adapter = self._versions[adapter_id]
        parameters = dict(self.model.named_parameters())
        replacement = {}
        for name, (a, b, scale) in adapter["matrices"].items():
            base = parameters[name]
            replacement[name] = base + (b.to(base) @ a.to(base)) * scale
        return self.model(input_ids, adapter_weights=replacement, adapter_id=adapter_id, **kwargs)
