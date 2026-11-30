"""Shared pytest configuration.

Parallel runs (`uv run pytest -n 3 --dist loadgroup`, pytest-xdist) give each worker process a
fixed number of numba and BLAS threads, the cores divided by the workers and at least 1, so
that the workers share the cores instead of each starting one thread per core. A value already
set in the environment wins. The variables are set in the controller before any worker starts,
and the workers inherit them; numpy and numba read them when they first load, in the workers.
`--dist loadgroup` keeps each spec-002 file's tests in one worker, where builds are memoised
in-process, and groups spec 000's tests by `m`, so that each of its solves runs once and the
groups spread over the workers: under `--dist loadfile` spec 000's file ran on one worker for
about 47 of the fast suite's 53 minutes (88a8b84, 2026-11-27). Serial runs are untouched.

Builds are cached on disk in `.cache/builds/` (`infomax.buildcache`, docs DD-B1), shared by the
workers and by later runs: set here unless `INFOMAX_BUILD_CACHE` is already set (empty turns it
off). A cached build is the one a fresh build would return, bit for bit, since the key holds the
package's source hash, the library versions and the thread settings. Tests that use
`monkeypatch` change module constants the key does not see, so they run without the cache.

Setting `SPEC002_MEMLOG=<path>` appends one JSON line per test to `<path>`: the worker's peak
resident memory (MB) before and after the test. The peak only rises, so a test whose `after`
exceeds its `before` set its worker's peak, and its own peak is at least `after`.

The tests do not depend on the thread count: their tolerances lie far above the summation-order
noise it causes (at most 7.7e-4 relative on gaps, experiment 002's runner, 2026-11-26), and the
one bit-identity check (T10) compares runs within one process.
"""
from __future__ import annotations

import json
import os
import resource
import sys
from pathlib import Path

import pytest

THREAD_VARS: tuple[str, ...] = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS",
)


BUILD_CACHE_DEFAULT = Path(__file__).resolve().parent.parent / ".cache" / "builds"


def pytest_configure(config) -> None:
    if not os.environ.get("PYTEST_XDIST_WORKER"):
        os.environ.setdefault("INFOMAX_BUILD_CACHE", str(BUILD_CACHE_DEFAULT))
    workers = getattr(config.option, "numprocesses", None)
    if not workers or os.environ.get("PYTEST_XDIST_WORKER"):
        return
    cores = os.cpu_count() or 1
    n = cores if isinstance(workers, str) else int(workers)
    threads = max(1, cores // max(1, n))
    for var in THREAD_VARS:
        os.environ.setdefault(var, str(threads))


def pytest_addoption(parser) -> None:
    parser.addoption("--dims", default="",
                     help="run only the cases whose declared largest dimension lies in LO-HI ('1-3', '4-'); "
                          "every slow case declares one (`@pytest.mark.dim`)")


def parse_dims(arg: str) -> tuple[int, int | None]:
    """`--dims`'s value: 'LO-HI', 'LO-' (no upper end) or 'D'."""
    lo, sep, hi = arg.partition("-")
    return (int(lo), int(hi) if hi else None) if sep else (int(lo), int(lo))


def case_dim(item) -> int | None:
    """The largest model dimension a case builds, from its `dim` mark: `dim(D)`, or
    `dim(param="D")` to read it from the case's parameter; None without a mark."""
    mark = item.get_closest_marker("dim")
    if mark is None:
        return None
    return int(mark.args[0]) if mark.args else int(item.callspec.params[mark.kwargs["param"]])


def _select_dims(config, items) -> None:
    """`--dims`: the slow suite in two halves by dimension (PLAN.md of experiment 002, MB,
    2026-11-30). A case without a dimension is kept if fast and an error if slow, so that no slow
    case falls out of both halves."""
    lo, hi = parse_dims(config.getoption("--dims"))
    keep, drop, missing = [], [], []
    for item in items:
        d = case_dim(item)
        if d is None:
            (missing if item.get_closest_marker("slow") else keep).append(item)
        else:
            (keep if lo <= d and (hi is None or d <= hi) else drop).append(item)
    if missing:
        raise pytest.UsageError("--dims: slow cases without a `dim` mark: " + ", ".join(i.nodeid for i in missing))
    if drop:
        config.hook.pytest_deselected(items=drop)
    items[:] = keep


def pytest_collection_modifyitems(config, items) -> None:
    if config.getoption("--dims"):
        _select_dims(config, items)
    for item in items:
        name = item.path.name
        if name.startswith("test_002_"):
            item.add_marker(pytest.mark.xdist_group(name=name))
        elif name.startswith("test_000_"):
            params = getattr(getattr(item, "callspec", None), "params", {})
            if "m" in params:
                item.add_marker(pytest.mark.xdist_group(name=f"spec000-m{params['m']}"))


MEMLOG_ENV: str = "SPEC002_MEMLOG"


def _peak_rss_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 2**10  # bytes on macOS, KB on Linux


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item, nextitem):
    path = os.environ.get(MEMLOG_ENV)
    before = _peak_rss_mb() if path else 0.0
    try:
        return (yield)
    finally:
        if path:
            record = {"test": item.nodeid, "worker": os.environ.get("PYTEST_XDIST_WORKER", "main"),
                      "peak_before_mb": round(before, 1), "peak_after_mb": round(_peak_rss_mb(), 1)}
            with open(path, "a") as f:
                f.write(json.dumps(record) + "\n")


@pytest.fixture(autouse=True)
def _no_build_cache_under_monkeypatch(request):
    """A test that patches a module constant (a round cap, a guard's threshold) must build
    afresh: the disk cache's key holds the code, not the patched values."""
    if "monkeypatch" in request.fixturenames:
        request.getfixturevalue("monkeypatch").setenv("INFOMAX_BUILD_CACHE", "")
    yield
