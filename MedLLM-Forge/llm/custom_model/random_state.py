from contextlib import contextmanager
import threading
import torch

_lock = threading.RLock()


@contextmanager
def isolated_cpu_rng(seed=None):
    """Serialize CPU initialization/snapshot scopes across worker threads."""
    with _lock, torch.random.fork_rng(devices=[]):
        if seed is not None:
            torch.random.default_generator.manual_seed(seed)
        yield
