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
    """`entries` reads each stored build's label: `valid` under the current sources and
    versions, `stale` under others, `unlabelled` without a label."""
    buildcache.cached("toy", ("valid",), lambda: 1)
    buildcache.cached("toy", ("stale",), lambda: 2)
    stale = next(p for p in cache.glob("toy-*.json") if "stale" in json.loads(p.read_text())["key"])
    lab = json.loads(stale.read_text())
    lab["src_hash"] = "0" * 64
    stale.write_text(json.dumps(lab))
    (cache / "toy-unlabelled.pkl").write_bytes(pickle.dumps(3))
    status = {e["file"]: e["status"] for e in buildcache.entries(cache)}
    assert sorted(status.values()) == ["stale", "unlabelled", "valid"]
    assert status["toy-unlabelled.pkl"] == "unlabelled"


def test_listing_runs_as_a_module(cache):
    buildcache.cached("toy", ("k",), lambda: 1)
    out = subprocess.run([sys.executable, "-m", "infomax.buildcache", str(cache)], capture_output=True, text=True, check=True)
    assert "valid" in out.stdout and "toy" in out.stdout
