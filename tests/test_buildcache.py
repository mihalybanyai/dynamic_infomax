"""`infomax.buildcache`: the on-disk build cache (docs DD-B1), its labels, lock and listing.

PLAN.md (experiment 002), *Caches and reuse*: every stored build carries a readable label
(source hash, versions, threads, its key, when and how long), is served only under the
current sources, versions and threads, and two processes asking for one build compute it
once. A listing tells valid entries from stale ones. Seconds; the builds here are toys.
"""
from __future__ import annotations

import json
import os
import pickle
import subprocess
import sys
import textwrap

import pytest

from infomax import buildcache


@pytest.fixture
def cache(tmp_path, monkeypatch):
    d = tmp_path / "builds"
    monkeypatch.setenv(buildcache.CACHE_ENV, str(d))
    monkeypatch.setattr(buildcache, "EVENTS", [])
    return d


def test_off_builds_every_time(tmp_path, monkeypatch):
    monkeypatch.setenv(buildcache.CACHE_ENV, "")
    calls = []
    for _ in range(2):
        assert buildcache.cached("toy", ("k",), lambda: calls.append(1) or 7) == 7
    assert len(calls) == 2 and not any(tmp_path.iterdir())


def test_on_builds_once_and_labels_the_entry(cache):
    """The first call builds and stores the value with a readable label beside it; the second
    reads it back without building. Each call is recorded in `EVENTS`."""
    calls = []
    assert buildcache.cached("toy", ("k", 1.5), lambda: calls.append(1) or {"v": 3}) == {"v": 3}
    assert buildcache.cached("toy", ("k", 1.5), lambda: calls.append(1) or {"v": 3}) == {"v": 3}
    assert len(calls) == 1
    pkls = list(cache.glob("toy-*.pkl"))
    assert len(pkls) == 1
    label = json.loads(pkls[0].with_suffix(".json").read_text())
    assert label["kind"] == "toy" and "1.5" in label["key"]
    assert label["src_hash"] == buildcache.source_hash()
    assert set(label["packages"]) == {"numpy", "scipy", "numba"}
    assert set(label["threads"]) == set(buildcache.THREAD_VARS) | {"numba"}
    assert label["seconds"] >= 0 and label["created"][:4].isdigit() and "git_head" in label
    assert [e["hit"] for e in buildcache.EVENTS] == [False, True]


def test_a_different_key_builds_anew(cache):
    assert buildcache.cached("toy", ("a",), lambda: 1) == 1
    assert buildcache.cached("toy", ("b",), lambda: 2) == 2
    assert len(list(cache.glob("toy-*.pkl"))) == 2


def test_torn_entry_is_rebuilt(cache):
    buildcache.cached("toy", ("k",), lambda: 5)
    pkl = next(cache.glob("toy-*.pkl"))
    pkl.write_bytes(b"not a pickle")
    assert buildcache.cached("toy", ("k",), lambda: 6) == 6
    assert pickle.loads(pkl.read_bytes()) == 6


def test_two_processes_build_one_key_once(cache, tmp_path):
    """A second process asking for a build that a first one is computing waits for it and
    reads its result, instead of computing it again (the cone's `p_lat` was built twice at
    once, about 15 min each, 2026-11-27)."""
    counter = tmp_path / "counter"
    script = tmp_path / "build.py"
    script.write_text(textwrap.dedent(f"""
        import time
        from infomax import buildcache
        def build():
            with open({str(counter)!r}, "a") as f:
                f.write("x")
            time.sleep(1.5)
            return 42
        print(buildcache.cached("locktest", ("k",), build))
    """))
    env = {**os.environ, buildcache.CACHE_ENV: str(cache)}
    procs = [subprocess.Popen([sys.executable, str(script)], env=env, stdout=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate(timeout=60)[0].strip() for p in procs]
    assert outs == ["42", "42"]
    assert counter.read_text() == "x"


def test_listing_tells_valid_from_stale(cache):
    """`entries` reads each stored build's label: `valid` under the current sources of its
    dependencies and versions, `stale` under others, `unlabelled` without a label."""
    buildcache.cached("toy", ("valid",), lambda: 1)
    buildcache.cached("toy", ("stale",), lambda: 2)
    stale = next(p for p in cache.glob("toy-*.json") if "stale" in json.loads(p.read_text())["key"])
    lab = json.loads(stale.read_text())
    lab["deps_hash"] = "0" * 64  # the code it was built with differs from today's in a module it can reach
    stale.write_text(json.dumps(lab))
    (cache / "toy-unlabelled.pkl").write_bytes(pickle.dumps(3))
    status = {e["file"]: e["status"] for e in buildcache.entries(cache)}
    assert sorted(status.values()) == ["stale", "unlabelled", "valid"]
    assert status["toy-unlabelled.pkl"] == "unlabelled"


def test_listing_runs_as_a_module(cache):
    buildcache.cached("toy", ("k",), lambda: 1)
    out = subprocess.run([sys.executable, "-m", "infomax.buildcache", str(cache)], capture_output=True, text=True, check=True)
    assert "valid" in out.stdout and "toy" in out.stdout


# --------------------------------------------------------------------------- dependencies (MB, 2026-11-29)

def test_dependency_closures():
    """A build's key hashes only the modules its computation can reach: the static import
    closure of the module that calls the cache, function-level imports included, without
    `buildcache.py`, which computes nothing. `p_lat`'s reaches the solver and `p*`'s
    candidate set; Jeffreys' does not reach the solver."""
    pstar = set(buildcache.module_deps("infomax.pstar"))
    plat = set(buildcache.module_deps("infomax.plat"))
    sampled = set(buildcache.module_deps("infomax.sampled"))
    assert {"pstar.py", "capacity.py", "models.py", "__init__.py"} <= pstar
    assert {"plat.py", "pstar.py", "capacity.py"} <= plat
    assert "plat.py" not in pstar and "buildcache.py" not in pstar | plat | sampled
    assert "capacity.py" not in sampled and "plat.py" not in sampled


def test_an_edit_outside_the_closure_keeps_the_entry(cache, monkeypatch):
    """An entry is read back after an edit to a module its build cannot reach, and rebuilt
    after an edit to one it can."""
    calls = []

    def build():
        calls.append(1)
        return 7

    build.__module__ = "infomax.sampled"
    buildcache.cached("toy", ("k",), build)
    real = buildcache.file_bytes
    monkeypatch.setattr(buildcache, "file_bytes", lambda name: real(name) + (b"#" if name == "plat.py" else b""))
    buildcache._DEPS_HASH.clear()
    buildcache.cached("toy", ("k",), build)
    assert len(calls) == 1
    monkeypatch.setattr(buildcache, "file_bytes", lambda name: real(name) + (b"#" if name == "models.py" else b""))
    buildcache._DEPS_HASH.clear()
    buildcache.cached("toy", ("k",), build)
    assert len(calls) == 2


def test_rekey_files_an_old_entry_under_its_new_key(cache):
    """The sweep from the full-source keys to the dependency keys: an entry labelled with the
    full-source hash of the code that computed it is filed under its new key from its label
    alone, and read back without a build."""
    import hashlib

    key = ("k", 1.5)
    env = buildcache._environment()
    old_full = buildcache.source_hash()
    digest = hashlib.sha256(repr(("pstar", key, old_full, env)).encode()).hexdigest()[:32]
    cache.mkdir(parents=True)
    (cache / f"pstar-{digest}.pkl").write_bytes(pickle.dumps(42))
    lab = {"kind": "pstar", "digest": digest, "key": repr(key), "src_hash": old_full, **buildcache.environment_label()}
    (cache / f"pstar-{digest}.json").write_text(json.dumps(lab))
    moved = buildcache.rekey(cache, previous_full_hash=old_full)
    assert moved == {"rekeyed": 1, "skipped": 0}

    def build():
        raise AssertionError("rebuilt instead of read back")

    build.__module__ = "infomax.pstar"
    assert buildcache.cached("pstar", key, build) == 42


def test_a_pinned_entry_is_served_after_its_dependencies_change(cache, monkeypatch):
    """A pin keeps an entry across an edit to its dependencies, with who, when, why and the
    status in its label; the read is recorded as pinned."""
    build = lambda: 9  # noqa: E731
    build.__module__ = "infomax.pstar"
    buildcache.cached("pstar", ("k",), build)
    stem = next(cache.glob("pstar-*.json")).with_suffix("")
    buildcache.pin(stem, by="MB", reason="verified by an independent equalizer check", status="provisional")
    real = buildcache.file_bytes
    monkeypatch.setattr(buildcache, "file_bytes", lambda name: real(name) + (b"#" if name == "capacity.py" else b""))
    buildcache._DEPS_HASH.clear()

    def rebuild():
        raise AssertionError("a pinned entry was rebuilt")

    rebuild.__module__ = "infomax.pstar"
    assert buildcache.cached("pstar", ("k",), rebuild) == 9
    assert buildcache.EVENTS[-1]["pinned"] is True
    lab = json.loads(stem.with_suffix(".json").read_text())
    assert lab["pin"]["by"] == "MB" and lab["pin"]["status"] == "provisional"
    assert {e["status"] for e in buildcache.entries(cache)} == {"pinned"}


@pytest.mark.parametrize("kind", ["pstar", "plat", "jeffreys"])
def test_the_static_closure_holds_every_file_a_build_runs(kind, monkeypatch):
    """Soundness of the dependency rule: a real build of each kind, run under a profiler with
    the cache off, executes code only in files of its static closure. A file reached through
    an object passed in, which no import names, would fail this. Exp-decay `D = 1` for the
    solvers, `D = 4` for the sampled Jeffreys prior (about 25 s)."""
    import sys
    from pathlib import Path

    from infomax import plat, pstar, sampled
    from infomax.models import build_model

    monkeypatch.setenv(buildcache.CACHE_ENV, "")
    pkg = Path(buildcache.__file__).resolve().parent
    ran: set = set()

    def prof(frame, event, arg):
        f = Path(frame.f_code.co_filename)
        if f.parent == pkg:
            ran.add(f.name)

    model = build_model("exp_decay", 4 if kind == "jeffreys" else 1, m=26, sigma=0.1, N=1)
    run = {"pstar": lambda: pstar._build_pstar(model, model.N, 0.5, None, False, 1e-6),
           "plat": lambda: plat._build_plat(model, 1, 0.5, None, 1e-6),
           "jeffreys": lambda: sampled._sampled_jeffreys_arrays(model, False)}[kind]
    sys.setprofile(prof)
    try:
        run()
    finally:
        sys.setprofile(None)
    closure = set(buildcache.module_deps(buildcache.KIND_MODULE[kind]))
    assert ran - {"buildcache.py"} <= closure, sorted(ran - closure)
