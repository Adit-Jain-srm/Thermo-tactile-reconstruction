"""Probe numerical correctness of numpy linear algebra inside a (possibly emulated) container."""

import platform

import numpy as np

rng = np.random.default_rng(0)
X = rng.normal(size=(6000, 5))
beta = rng.normal(size=(5, 4))
Y = X @ beta
naive = np.einsum("ij,jk->ik", X, beta)
coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
xtx = X.T @ X
xtx_ref = np.einsum("ki,kj->ij", X, X)
print("machine", platform.machine())
try:
    from threadpoolctl import threadpool_info  # noqa: F401
except ImportError:
    pass
cfg = np.show_config(mode="dicts")
print("blas", cfg["Build Dependencies"]["blas"]["name"], cfg["Build Dependencies"]["blas"].get("version"))
print("gemm max err ", float(np.max(np.abs(Y - naive))))
print("X^T X max err", float(np.max(np.abs(xtx - xtx_ref))))
print("lstsq max err", float(np.max(np.abs(coef - beta))))
