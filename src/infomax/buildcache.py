"""An on-disk cache of deterministic builds, shared by processes (docs DD-B1).

The cast's slow builds are deterministic functions of their arguments: `p*` (up to 48 min
for `p*_{10N}` at the cone `D = 4`), `p_lat` (up to 17 min at the cone cell) and the sampled
Jeffreys prior (20-75 s). Every pytest worker, and every cell of experiment 002, rebuilt
them. With `INFOMAX_BUILD_CACHE` set to a directory, a build is computed once and read back
by any later process.

A stale entry cannot be served: the key holds the build's arguments, a hash of the modules
its computation can reach (below), the versions of numpy, scipy and numba, and the thread
settings, since the thread count changes the last bits of a sum. A cached result is
therefore the one a fresh build would return, bit for bit. Unset, or empty, the variable
turns the cache off.

Dependencies (MB, 2026-11-29). A build's key hashes the static import closure of the module
that calls the cache (`build.__module__`), function-level imports included, plus the
package's `__init__.py`, and without this file, which computes nothing. An edit to a module
outside a build's closure leaves its entries valid (a fix to `plat.py` keeps `p*`'s); an edit
to one inside (`capacity.py`, which `p*` and `p_lat` share) invalidates them. A build called
from outside the package hashes every module. Entries made under the previous rule, keyed by
the hash of every module, are filed under their new keys by `rekey` from their labels alone.

Pins (PLAN.md, *Caches and reuse*). `pin` keeps an entry across a change to its
dependencies, with who decided, when, why, the status and the dependency hash it was computed
under in its label; a pinned read is recorded as such in `EVENTS`.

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
"""The label keeps the first this-many characters of the key's `repr` (arrays in it are hashes);
a key cut short cannot be re-keyed from its label."""
KIND_MODULE: dict[str, str] = {"pstar": "infomax.pstar", "plat": "infomax.plat", "jeffreys": "infomax.sampled"}
"""The module that calls the cache for each kind of build, for entries `rekey` files anew."""
NOT_A_DEPENDENCY: frozenset = frozenset({"buildcache.py"})
_PACKAGE = Path(__file__).resolve().parent

EVENTS: list[dict] = []
"""This process's cache traffic, one record per call with the cache on: kind, digest, whether
it was read back (`hit`) and the seconds it took. Experiment 002 reports it per cell."""

_SOURCE_HASH: str | None = None
_DEPS_HASH: dict = {}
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


def file_bytes(name: str) -> bytes:
    """The bytes of one module of the package."""
    return (_PACKAGE / name).read_bytes()


def module_deps(module: str) -> list[str]:
    """The files of the package a module can reach through its imports, itself and
    `__init__.py` included and this file left out: the static closure, read from the
    sources, of `from infomax.x import ...`, `from infomax import x` and `import infomax.x`,
    wherever in the file they stand."""
    import ast

    names = {p.name for p in _PACKAGE.glob("*.py")}
    todo, seen = [module.split(".", 1)[1] + ".py"], {"__init__.py"}
    while todo:
        f = todo.pop()
        if f in seen or f not in names:
            continue
        seen.add(f)
        for node in ast.walk(ast.parse(file_bytes(f))):
            if isinstance(node, ast.Import):
                todo += [a.name.split(".")[1] + ".py" for a in node.names if a.name.startswith("infomax.")]
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module == "infomax":
                    todo += [a.name + ".py" for a in node.names]
                elif node.module.startswith("infomax."):
                    todo.append(node.module.split(".")[1] + ".py")
    return sorted(seen - NOT_A_DEPENDENCY)


def deps_hash(module: str | None) -> tuple[str, list[str]]:
    """A hash of the files `module` can reach, and their names; every module's for a build
    called from outside the package."""
    if not module or not module.startswith("infomax.") or not (_PACKAGE / (module.split(".", 1)[1] + ".py")).exists():
        module = None
    if module not in _DEPS_HASH:
        files = module_deps(module) if module else sorted(p.name for p in _PACKAGE.glob("*.py"))
        h = hashlib.sha256()
        for name in files:
            h.update(name.encode())
            h.update(file_bytes(name))
        _DEPS_HASH[module] = (h.hexdigest(), files)
    return _DEPS_HASH[module]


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


def _digest(kind: str, key_repr: str, h: str, env: tuple) -> str:
    """The entry's name: the hash of `repr((kind, key, h, env))`, assembled from the key's
    `repr` so that `rekey` and `pin` can rebuild it from a label."""
    return hashlib.sha256(f"({kind!r}, {key_repr}, {h!r}, {env!r})".encode()).hexdigest()[:32]


def _env_from_label(lab: dict) -> tuple:
    p, t = lab["packages"], lab["threads"]
    return (p["numpy"], p["scipy"], p["numba"], tuple(t[v] for v in THREAD_VARS), t["numba"])


def _pins(d: Path) -> dict:
    f = d / "pins.json"
    return json.loads(f.read_text()) if f.exists() else {}


def cached(kind: str, key: tuple, build: Callable[[], T], *, on_hit: Callable[[T], None] | None = None,
           module: str | None = None) -> T:
    """`build()`, read from the cache when an entry for `(kind, key)` exists under the current
    sources of its dependencies, versions and threads, or under a pin; otherwise built and
    stored with its label. `key` must hold everything the build depends on beyond the
    package's code (arrays as bytes or hashes). `module` defaults to `build.__module__`.
    `on_hit` runs on a value read back, to re-emit what the build would have warned."""
    d = cache_dir()
    if d is None:
        return build()
    module = module or getattr(build, "__module__", None)
    h, files = deps_hash(module)
    env = _environment()
    key_repr = repr(key)
    digest = _digest(kind, key_repr, h, env)
    stem = d / f"{kind}-{digest}"
    d.mkdir(parents=True, exist_ok=True)
    with _locked(stem.with_suffix(".lock")):
        value = _load(stem.with_suffix(".pkl"))
        if value is not _MISS:
            EVENTS.append({"kind": kind, "digest": digest, "hit": True, "pinned": False, "seconds": 0.0})
            if on_hit is not None:
                on_hit(value)
            return value
        pinned = _pins(d).get(_digest(kind, key_repr, "pin", env))
        if pinned is not None:
            value = _load(d / f"{pinned}.pkl")
            if value is not _MISS:
                EVENTS.append({"kind": kind, "digest": pinned.split("-", 1)[1], "hit": True, "pinned": True,
                               "seconds": 0.0})
                if on_hit is not None:
                    on_hit(value)
                return value
        start = time.perf_counter()
        value = build()
        seconds = time.perf_counter() - start
        _write_atomic(stem.with_suffix(".pkl"), pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL))
        label = {"kind": kind, "digest": digest, "key": key_repr[:KEY_CHARS], "module": module, "deps": files,
                 "deps_hash": h, "src_hash": source_hash(), **environment_label(),
                 "created": datetime.now().astimezone().isoformat(timespec="seconds"), "seconds": seconds,
                 "git_head": _git("rev-parse", "HEAD"), "git_dirty": bool(_git("status", "--porcelain", "--", "src/infomax"))}
        _write_atomic(stem.with_suffix(".json"), json.dumps(label, indent=1).encode())
        EVENTS.append({"kind": kind, "digest": digest, "hit": False, "pinned": False, "seconds": seconds})
        return value


def pin(stem: Path | str, *, by: str, reason: str, status: str = "provisional") -> None:
    """Keep the entry `stem` (`<dir>/<kind>-<digest>`, no suffix) across changes to its
    dependencies: its label records who decided, when, why, the status and the dependency
    hash it was computed under, and `pins.json` maps its pin key to it."""
    stem = Path(stem)
    lab_path = stem.with_suffix(".json")
    lab = json.loads(lab_path.read_text())
    if len(lab["key"]) >= KEY_CHARS:
        raise ValueError(f"{stem.name}: the key in its label is cut short, so it cannot be pinned")
    lab["pin"] = {"by": by, "date": datetime.now().astimezone().isoformat(timespec="seconds"), "reason": reason,
                  "status": status, "deps_hash": lab.get("deps_hash"), "src_hash": lab.get("src_hash")}
    _write_atomic(lab_path, json.dumps(lab, indent=1).encode())
    pins = _pins(stem.parent)
    pins[_digest(lab["kind"], lab["key"], "pin", _env_from_label(lab))] = stem.name
    _write_atomic(stem.parent / "pins.json", json.dumps(pins, indent=1).encode())


def full_hash_with(name: str, data: bytes) -> str:
    """The hash of every module (`source_hash`'s) with module `name` read as `data`: the
    full-source hash of the code before an edit to that module alone."""
    h = hashlib.sha256()
    for path in sorted(_PACKAGE.glob("*.py")):
        h.update(path.name.encode())
        h.update(data if path.name == name else path.read_bytes())
    return h.hexdigest()


def rekey(directory: Path | str, *, previous_full_hash: str) -> dict:
    """File the entries keyed by the previous rule (the hash of every module) under their
    dependency keys, from their labels alone. An entry moves only if its label's full-source
    hash is `previous_full_hash`, the hash of the code it was computed with, which the caller
    reconstructs with only this file as it was (`full_hash_with`): then every module it can
    reach is unchanged. Entries with a key cut short in their labels are skipped."""
    d = Path(directory)
    counts = {"rekeyed": 0, "skipped": 0}
    for lab_path in sorted(d.glob("*.json")):
        if lab_path.name == "pins.json":
            continue
        lab = json.loads(lab_path.read_text())
        if "deps_hash" in lab:
            continue
        old = lab_path.with_suffix(".pkl")
        module = KIND_MODULE.get(lab.get("kind"))
        if (lab.get("src_hash") != previous_full_hash or not old.exists() or len(lab.get("key", "")) >= KEY_CHARS
                or module is None):
            counts["skipped"] += 1
            continue
        h, files = deps_hash(module)
        digest = _digest(lab["kind"], lab["key"], h, _env_from_label(lab))
        new = d / f"{lab['kind']}-{digest}"
        os.replace(old, new.with_suffix(".pkl"))
        lab.update(digest=digest, module=module, deps=files, deps_hash=h, rekeyed_from=lab_path.stem)
        _write_atomic(new.with_suffix(".json"), json.dumps(lab, indent=1).encode())
        lab_path.unlink()
        lock = lab_path.with_suffix(".lock")
        if lock.exists():
            lock.unlink()
        counts["rekeyed"] += 1
    return counts


def entries(directory: Path | str) -> list[dict]:
    """Every stored build under `directory`, with its label and a status: `valid` when its
    sources and versions are the current ones (it is then served to a process with its
    thread settings), `stale` when not, `unlabelled` when it has no label."""
    directory = Path(directory)
    current = {"src_hash": source_hash(), **environment_label()}
    out = []
    for pkl in sorted(directory.glob("*.pkl")):
        if pkl.name.startswith("pins"):
            continue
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
            if "deps_hash" in lab:
                same = lab["deps_hash"] == deps_hash(lab.get("module"))[0]
            else:
                same = lab.get("src_hash") == current["src_hash"]
            ok = same and lab.get("packages") == current["packages"]
            status = "pinned" if "pin" in lab else ("valid" if ok else "stale")
            rec.update(status=status, **{k: lab.get(k) for k in ("kind", "created", "seconds", "threads")})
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
