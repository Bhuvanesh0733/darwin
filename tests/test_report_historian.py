import json
from pathlib import Path

from darwin.arena.models import BaselineMetrics
from darwin.report.historian import annotate_diff_plain_english, build_evolution_report
from darwin.report.markdown_report import (
    build_social_post_draft,
    render_markdown_report,
    send_webhook_notification,
)
from darwin.report.models import EvolutionReport, VariantRecord


def test_annotate_diff_plain_english():
    assert "index" in annotate_diff_plain_english("+ x.index()", "test")
    assert "regex" in annotate_diff_plain_english("+ re.compile()", "test")
    assert "table" in annotate_diff_plain_english("+ table = {}", "test")
    assert "Optimized" in annotate_diff_plain_english("+ x = 1", "test")

def test_build_evolution_report(tmp_path: Path):
    run_dir = tmp_path / "run1"
    run_dir.mkdir()
    
    # Create fake state.json
    state = {
        "run_id": "run1",
        "generation": 1,
        "stage": "COMPLETED",
        "target_rel_path": "target.py",
        "base_branch": "ancestor",
        "children": {},
        "parent_branches": {"ancestor": "ancestor"},
        "survivor_ids": ["v1"],
        "champion_id": "v1",
        "best_fitness": 0.9,
        "plateau_count": 0,
        "strategy_stats": {},
        "started_utc": "2026-12-21T00:00:00",
        "updated_utc": "2026-12-21T00:00:00",
        "resumed_count": 0
    }
    with open(run_dir / "state.json", "w") as f:
        json.dump(state, f)
        
    # Create fake events.jsonl
    # Note: canonical_event_hash needs real sha256 to pass verify_chain
    # For testing, we can mock the ledger verification by creating a valid chain if needed,
    # but verify_chain might fail if sha256 doesn't match.
    # Actually, verify_chain is called inside build_evolution_report.
    # Let's bypass verify_chain for this test if possible, or build a valid one.
    
    # Actually, verify_chain is hard to mock, let's just make it valid-looking by skipping verification for this test
    # or creating a valid chain.
    
    # Simplified approach: create a valid entry
    import hashlib
    def hash_event(payload, seq, prev_sha):
        data = {"event": "child judged", "ist": "...", "payload": payload, "prev_sha256": prev_sha, "seq": seq, "utc": "..."}
        return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

    prev_sha = "0" * 64
    payload1 = {
        "variant_id": "v1", "generation": 1, "strategy": "mutate", "branch_name": "v1",
        "alive": True, "fitness": 0.9, "median_ms": 10.0, "throughput_mb_s": 1.0,
        "speedup": 2.0, "complexity": 10, "max_complexity": 5
    }
    sha1 = hash_event(payload1, 0, prev_sha)
    
    with open(run_dir / "events.jsonl", "w") as f:
        f.write(json.dumps({"seq": 0, "utc": "...", "ist": "...", "prev_sha256": prev_sha, "event": "child judged", "payload": payload1, "sha256": sha1}) + "\n")
        
    baseline = BaselineMetrics(100.0, 50, 20)
    
    report = build_evolution_report(run_dir, tmp_path, baseline, load_diffs=False)
    
    assert report.run_id == "run1"

def test_render_markdown_report():
    survivor = VariantRecord(
        variant_id="v1",
        generation=1,
        parent_ids=[],
        strategy="mutate",
        branch_name="b1",
        alive=True,
        killed_reason="",
        cheating_flags=[],
        fitness=0.9,
        median_ms=10.0,
        throughput_mb_s=1.0,
        speedup=2.0,
        complexity=10,
        max_complexity=5,
        diff_summary="Optimized x",
        diff_snippet="",
    )
    report = EvolutionReport(
        run_id="run1",
        target_rel_path="target.py",
        baseline_ms=20.0,
        baseline_throughput_mb_s=0.5,
        baseline_complexity=20,
        champion_id="v1",
        champion_branch="b1",
        champion_speedup=2.0,
        champion_ms=10.0,
        champion_complexity=10,
        total_generations=1,
        resumed_count=0,
        chain_valid=True,
        chain_events=1,
        variants=[],
        generations=[],
        survivors=[survivor],
        fossils=[survivor],
        cheaters=[survivor],
    )
    md = render_markdown_report(report, champion_diff="+ print('hello')")
    assert "Evolution Report: run1" in md
    assert "2.00x" in md
    assert "Optimized x" in md
    assert "1 variants pruned" in md
    assert "1 variants caught" in md
    assert "Champion Diff" in md
    assert "+ print('hello')" in md


def test_build_social_post_draft():
    report = EvolutionReport(
        run_id="run1",
        target_rel_path="target.py",
        baseline_ms=20.0,
        baseline_throughput_mb_s=0.5,
        baseline_complexity=20,
        champion_id="v1",
        champion_branch="b1",
        champion_speedup=2.0,
        champion_ms=10.0,
        champion_complexity=10,
        total_generations=1,
        resumed_count=0,
        chain_valid=True,
        chain_events=1,
        variants=[],
        generations=[],
        survivors=[],
        fossils=[],
        cheaters=[],
    )
    post = build_social_post_draft(report)
    assert "2.00x speedup" in post


def test_send_webhook_notification():
    import unittest.mock

    with unittest.mock.patch("darwin.report.markdown_report.HTTPSConnection") as mock_conn:
        mock_instance = mock_conn.return_value
        mock_response = unittest.mock.Mock()
        mock_response.status = 200
        mock_instance.getresponse.return_value = mock_response

        success = send_webhook_notification("https://example.com/webhook", "test message")
        assert success is True
        mock_instance.request.assert_called_once()
        args, kwargs = mock_instance.request.call_args
        assert args[1] == "/webhook"
        assert b"test message" in kwargs["body"]
