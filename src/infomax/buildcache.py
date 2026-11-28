"""An on-disk cache of deterministic builds, shared by processes (docs DD-B1).

The cast's slow builds are deterministic functions of their arguments: `p*` (up to 48 min
for `p*_{10N}` at the cone `D = 4`), `p_lat` (up to 17 min at the cone cell) and the sampled
Jeffreys prior (20-75 s). Every pytest worker, and every cell of experiment 002, rebuilt
them. With `INFOMAX_BUILD_CACHE` set to a directory, a build is computed once and read back
by any later process.

A stale entry cannot be served: the key holds the build's arguments, a hash of every
`src/infomax/*.py`, the versions of numpy, scipy and numba, and the thread settings, since
the thread count changes the last bits of a sum. A cached result is therefore the one a
fresh build would return, bit for bit. Unset, or empty, the variable turns the cache off.

Each entry `<kind>-<digest>.pkl` has a readable label `<kind>-<digest>.json` beside it
(experiment 002's PLAN.md, *Caches and reuse*), and a lock file `<kind>-<digest>.lock`: a
process asking for a build that another is computing waits for it and reads the result.
No cached build asks for another, so the locks cannot deadlock. `python -m infomax.buildcache
[DIR]` lists the entries, valid or stale.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import pickle
import subprocess
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterator, TypeVar

T = TypeVar("T")

CACHE_ENV: str = "INFOMAX_BUILD_CACHE"
THREAD_VARS: tuple[str, ...] = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS",
)
KEY_CHARS: int = 4000
"""The label keeps the first this-many characters of the key's `repr` (arrays in it are hashes)."""

EVENTS: list[dict] = []
"""This process's cache traffic, one record per call with the cache on: kind, digest, whether
it was read back (`hit`) and the seconds it took. Experiment 002 reports it per cell."""

_SOURCE_HASH: str | None = None
_REPO = Path(__file__).resolve().parents[2]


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


def environment_label() -> dict:
    """The versions and thread settings of `_environment`, readable."""
    np_v, sp_v, nb_v, threads, nb_threads = _environment()
    return {"packages": {"numpy": np_v, "scipy": sp_v, "numba": nb_v},
            "threads": {**dict(zip(THREAD_VARS, threads)), "numba": nb_threads}}


def cache_dir() -> Path | None:
    d = os.environ.get(CACHE_ENV, "")
    return Path(d) if d else None


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=_REPO, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


@contextmanager
def _locked(path: Path) -> Iterator[None]:
    with open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


_MISS = object()


def _load(path: Path):
    if not path.exists():
        return _MISS
    try:
        with open(path, "rb") as f:
            return pickle.load(f)
    except Exception:  # a torn or foreign file: rebuild over it
        return _MISS


def _write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def cached(kind: str, key: tuple, build: Callable[[], T], *, on_hit: Callable[[T], None] | None = None) -> T:
    """`build()`, read from the cache when an entry for `(kind, key)` exists under the
    current sources, versions and threads; otherwise built and stored with its label. `key`
    must hold everything the build depends on beyond the package's code (arrays as bytes or
    hashes). `on_hit` runs on a value read back, to re-emit what the build would have warned."""
    d = cache_dir()
    if d is None:
        return build()
    digest = hashlib.sha256(repr((kind, key, source_hash(), _environment())).encode()).hexdigest()[:32]
    stem = d / f"{kind}-{digest}"
    d.mkdir(parents=True, exist_ok=True)
    with _locked(stem.with_suffix(".lock")):
        value = _load(stem.with_suffix(".pkl"))
        if value is not _MISS:
            EVENTS.append({"kind": kind, "digest": digest, "hit": True, "seconds": 0.0})
            if on_hit is not None:
                on_hit(value)
            return value
        start = time.perf_counter()
        value = build()
        seconds = time.perf_counter() - start
        _write_atomic(stem.with_suffix(".pkl"), pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL))
        label = {"kind": kind, "digest": digest, "key": repr(key)[:KEY_CHARS], "src_hash": source_hash(),
                 **environment_label(), "created": datetime.now().astimezone().isoformat(timespec="seconds"),
                 "seconds": seconds, "git_head": _git("rev-parse", "HEAD"),
                 "git_dirty": bool(_git("status", "--porcelain", "--", "src/infomax"))}
        _write_atomic(stem.with_suffix(".json"), json.dumps(label, indent=1).encode())
        EVENTS.append({"kind": kind, "digest": digest, "hit": False, "seconds": seconds})
        return value


def entries(directory: Path | str) -> list[dict]:
    """Every stored build under `directory`, with its label and a status: `valid` when its
    sources and versions are the current ones (it is then served to a process with its
    thread settings), `stale` when not, `unlabelled` when it has no label."""
    directory = Path(directory)
    current = {"src_hash": source_hash(), **environment_label()}
    out = []
    for pkl in sorted(directory.glob("*.pkl")):
        lab_path = pkl.with_suffix(".json")
        rec = {"file": pkl.name, "size_mb": pkl.stat().st_size / 2**20}
        if lab_path.exists():
            try:
                lab = json.loads(lab_path.read_text())
            except ValueError:
                lab = None
        else:
            lab = None
        if lab is None:
            rec.update(status="unlabelled", kind=pkl.name.rsplit("-", 1)[0])
        else:
            ok = lab.get("src_hash") == current["src_hash"] and lab.get("packages") == current["packages"]
            rec.update(status="valid" if ok else "stale", **{k: lab.get(k) for k in ("kind", "created", "seconds", "threads")})
        out.append(rec)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="List the build cache's entries, valid or stale.")
    ap.add_argument("dir", nargs="?", default=os.environ.get(CACHE_ENV) or str(_REPO / ".cache" / "builds"))
    args = ap.parse_args(argv)
    recs = entries(args.dir)
    for r in recs:
        th = r.get("threads") or {}
        secs = f"{r['seconds']:.0f} s" if r.get("seconds") is not None else "—"
        print(f"{r['status']:10} {r['kind']:10} {r.get('created') or '—':25} {secs:>8} {r['size_mb']:7.1f} MB  "
              f"threads {th.get('numba', '—')}  {r['file']}")
    by = {}
    for r in recs:
        n, mb = by.get(r["status"], (0, 0.0))
        by[r["status"]] = (n + 1, mb + r["size_mb"])
    print("; ".join(f"{s}: {n} entries, {mb:.1f} MB" for s, (n, mb) in sorted(by.items())) or "no entries")


def array_key(a) -> str | None:
    """A hashable stand-in for an array argument."""
    import numpy as np

    if a is None:
        return None
    a = np.ascontiguousarray(a)
    return f"{a.dtype}{a.shape}:{hashlib.sha1(a.tobytes()).hexdigest()}"


if __name__ == "__main__":
    main()
