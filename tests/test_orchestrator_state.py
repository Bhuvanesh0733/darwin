import json
import sys

import pytest

from darwin.orchestrator.keep_awake import KeepAwakeGuard, set_keep_awake
from darwin.orchestrator.ledger import append_event, verify_chain
from darwin.orchestrator.models import ChildProgress, RunState
from darwin.orchestrator.state import advance_child_stage, load_state, save_state


@pytest.fixture
def run_dir(tmp_path):
    d = tmp_path / "run"
    d.mkdir()
    return d


def test_state_roundtrip(run_dir):
    state = RunState(
        run_id="test-1",
        generation=1,
        stage="PLANNED",
        target_rel_path="src/app.py",
        base_branch="main",
        children={"c1": ChildProgress("c1", "PLANNED", "b1", "strat1")},
        parent_branches={},
        survivor_ids=[],
        champion_id=None,
        best_fitness=0.0,
        plateau_count=0,
        strategy_stats={},
        started_utc="2026-12-20T12:00:00Z",
        updated_utc="2026-12-20T12:00:00Z",
    )
    path = run_dir / "state.json"
    save_state(state, path, run_dir)
    loaded = load_state(path, run_dir)
    assert loaded == state


def test_ledger(run_dir):
    events_file = run_dir / "events.jsonl"
    append_event(events_file, run_dir, "TEST", {"val": 1})
    append_event(events_file, run_dir, "TEST", {"val": 2})

    ok, count, msg = verify_chain(events_file, run_dir)
    assert ok is True
    assert count == 2
    assert msg == "ok"


def test_keep_awake(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")

    class DummyKernel32:
        class kernel32:
            @staticmethod
            def SetThreadExecutionState(flags):
                return flags

    monkeypatch.setattr(sys.modules["ctypes"], "windll", DummyKernel32, raising=False)
    assert set_keep_awake(True) is True
    assert set_keep_awake(False) is True

    with KeepAwakeGuard():
        pass


def test_keep_awake_non_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert set_keep_awake(True) is False
    monkeypatch.setattr(sys.modules["ctypes"], "windll", None, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    assert set_keep_awake(True) is False


def test_advance_child_stage_invalid(run_dir):
    state = RunState(
        run_id="test-1",
        generation=1,
        stage="PLANNED",
        target_rel_path="src/app.py",
        base_branch="main",
        children={},
        parent_branches={},
        survivor_ids=[],
        champion_id=None,
        best_fitness=0.0,
        plateau_count=0,
        strategy_stats={},
        started_utc="2026-12-20T12:00:00Z",
        updated_utc="2026-12-20T12:00:00Z",
    )
    child = ChildProgress("c1", "INVALID_STAGE", "b1", "strat1")
    with pytest.raises(ValueError):
        advance_child_stage(state, child)


def test_verify_chain_edge_cases(run_dir):
    missing = run_dir / "missing.jsonl"
    ok, count, msg = verify_chain(missing, run_dir)
    assert ok is True
    assert count == 0

    empty = run_dir / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    ok, count, msg = verify_chain(empty, run_dir)
    assert ok is True
    assert count == 0

    malformed = run_dir / "malformed.jsonl"
    malformed.write_text("not json\n", encoding="utf-8")
    ok, count, msg = verify_chain(malformed, run_dir)
    assert ok is False
    assert msg == "invalid json"

    # Seq mismatch, prev hash mismatch, hash mismatch via append and tampering
    events_file = run_dir / "events.jsonl"
    append_event(events_file, run_dir, "EV1", {})
    append_event(events_file, run_dir, "EV2", {})

    # Test seq mismatch
    lines = events_file.read_text("utf-8").splitlines()
    data1 = json.loads(lines[0])
    data1["seq"] = 5
    tampered_seq = run_dir / "tampered_seq.jsonl"
    tampered_seq.write_text(json.dumps(data1) + "\n" + lines[1] + "\n", encoding="utf-8")
    ok, count, msg = verify_chain(tampered_seq, run_dir)
    assert ok is False
    assert msg == "seq mismatch"

    # Test prev hash mismatch
    data2 = json.loads(lines[1])
    data2["prev_sha256"] = "deadbeef" * 8
    tampered_prev = run_dir / "tampered_prev.jsonl"
    tampered_prev.write_text(lines[0] + "\n" + json.dumps(data2) + "\n", encoding="utf-8")
    ok, count, msg = verify_chain(tampered_prev, run_dir)
    assert ok is False
    assert msg == "prev hash mismatch"

    # Test hash mismatch
    data2_hash = json.loads(lines[1])
    data2_hash["sha256"] = "feedface" * 8
    tampered_hash = run_dir / "tampered_hash.jsonl"
    tampered_hash.write_text(lines[0] + "\n" + json.dumps(data2_hash) + "\n", encoding="utf-8")
    ok, count, msg = verify_chain(tampered_hash, run_dir)
    assert ok is False
    assert msg == "hash mismatch"
