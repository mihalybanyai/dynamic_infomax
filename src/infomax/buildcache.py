"""An on-disk cache of deterministic builds, shared by processes (docs DD-B1).

The cast's slow builds are deterministic functions of their arguments: `p*` (up to 220 s
for `p*_{10N}` at the cheap cell), `p_lat` (up to 15 min at the cone cell) and the sampled
Jeffreys prior (20-75 s). Every pytest worker, and every cell of experiment 002, rebuilt
them. With `INFOMAX_BUILD_CACHE` set to a directory, a build is computed once and read back
by any later process.

A stale entry cannot be served: the key holds the build's arguments, a hash of every
`src/infomax/*.py`, the versions of numpy, scipy and numba, and the thread settings, since
the thread count changes the last bits of a sum. A cached result is therefore the one a
fresh build would return, bit for bit. Unset, or empty, the variable turns the cache off.
"""
from __future__ import annotations

import hashlib
import os
import pickle
from pathlib import Path
from typing import Callable, TypeVar

T = TypeVar("T")

CACHE_ENV: str = "INFOMAX_BUILD_CACHE"
THREAD_VARS: tuple[str, ...] = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS",
)

_SOURCE_HASH: str | None = None


def source_hash() -> str:
    """A hash of every module of the package, computed once per process."""
    global _SOURCE_HASH
    if _SOURCE_HASH is None:
        h = hashlib.sha256()
        for path in sorted(Path(__file__).resolve().parent.glob("*.py")):
            h.update(path.name.encode())
            h.update(path.read_bytes())
        _SOURCE_HASH = h.hexdigest()
    return _SOURCE_HASH


def _environment() -> tuple:
    import numba
    import numpy
    import scipy

    return (numpy.__version__, scipy.__version__, numba.__version__,
            tuple(os.environ.get(v, "") for v in THREAD_VARS), numba.get_num_threads())


def cache_dir() -> Path | None:
    d = os.environ.get(CACHE_ENV, "")
    return Path(d) if d else None


def cached(kind: str, key: tuple, build: Callable[[], T], *, on_hit: Callable[[T], None] | None = None) -> T:
    """`build()`, read from the cache when an entry for `(kind, key)` exists under the
    current sources, versions and threads; otherwise built and stored. `key` must hold
    everything the build depends on beyond the package's code (arrays as bytes or hashes).
    `on_hit` runs on a value read back, to re-emit what the build would have warned."""
    d = cache_dir()
    if d is None:
        return build()
    digest = hashlib.sha256(repr((kind, key, source_hash(), _environment())).encode()).hexdigest()
    path = d / f"{kind}-{digest[:32]}.pkl"
    if path.exists():
        try:
            with open(path, "rb") as f:
                value = pickle.load(f)
        except Exception:  # a torn or foreign file: rebuild over it
            pass
        else:
            if on_hit is not None:
                on_hit(value)
            return value
    value = build()
    d.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    with open(tmp, "wb") as f:
        pickle.dump(value, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)  # atomic: concurrent writers of one key leave one whole file
    return value


def array_key(a) -> str | None:
    """A hashable stand-in for an array argument."""
    import numpy as np

    if a is None:
        return None
    a = np.ascontiguousarray(a)
    return f"{a.dtype}{a.shape}:{hashlib.sha1(a.tobytes()).hexdigest()}"
