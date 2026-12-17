"""Sustituto minimo de torch sobre numpy para E09 cuando torch no esta instalado.

Cubre solo las operaciones que usa el criterio estructural: enteros de 64 bits, mascaras
booleanas, where, stack y sumas. Los resultados son identicos a los de torch porque todo
el calculo es aritmetica entera exacta; cambia la velocidad, no los numeros."""
from __future__ import annotations
import numpy as np

int64 = np.int64
bool = np.bool_          # noqa: A001  (mismo nombre que torch.bool)


class _Dev:
    type = "cpu"
    def __str__(self):
        return "cpu (numpy, sin torch)"


class T(np.ndarray):
    @property
    def device(self):
        return _Dev()
    def to(self, dtype):
        return self.astype(dtype).view(T)
    def clone(self):
        return self.copy().view(T)
    def bool(self):
        return (np.asarray(self) != 0).view(T)
    def cpu(self):
        return self


def _t(a):
    return np.asarray(a).view(T)

def device(_name="cpu"):
    return _Dev()

def zeros_like(a):
    return _t(np.zeros_like(a))

def full_like(a, v):
    return _t(np.full_like(a, v))

def zeros(n, dtype=np.int64, device=None):
    return _t(np.zeros(n, dtype=dtype))

def ones(n, dtype=np.int64, device=None):
    return _t(np.ones(n, dtype=dtype))

def where(c, a, b):
    return _t(np.where(np.asarray(c), np.asarray(a), np.asarray(b)))

def stack(xs, dim=0):
    return _t(np.stack([np.asarray(x) for x in xs], axis=dim))

def tensor(data, dtype=np.int64, device=None):
    return _t(np.array(data, dtype=dtype))

def arange(a, b, dtype=np.int64, device=None):
    return _t(np.arange(a, b, dtype=dtype))
