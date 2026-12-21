import json

import pytest
from PIL import Image

from darwin.cli import main
from darwin.report.exporter import generate_run_report
from darwin.report.html_report import render_html_report
from darwin.report.models import EvolutionReport
from darwin.report.visuals import generate_share_card, generate_tree_growth_gif


@pytest.fixture
def mock_report():
    return EvolutionReport(
        run_id="test-run", target_rel_path="a.py", baseline_ms=10.0, baseline_throughput_mb_s=1.0, baseline_complexity=10,
        champion_id="v1", champion_branch="main", champion_speedup=2.0, champion_ms=5.0, champion_complexity=5,
        total_generations=1, resumed_count=0, chain_valid=True, chain_events=1,
        variants=[], generations=[], survivors=[], fossils=[], cheaters=[]
    )

def test_render_html_report(mock_report):
    html = render_html_report(mock_report, "diff content")
    assert "<!DOCTYPE html>" in html
    # SVG namespace is allowed
    body_without_svg = html.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in body_without_svg
    assert "https://" not in body_without_svg
    assert "<script" not in html or "data:text/javascript" in html # ensure no remote scripts
    assert "Lineage" in html
    assert "Fossil" in html
    assert "Hall of Cheaters" in html

def test_generate_share_card(tmp_path, mock_report):
    out = tmp_path / "card.png"
    generate_share_card(mock_report, out, tmp_path)
    img = Image.open(out)
    assert img.size == (1200, 630)

def test_generate_tree_growth_gif(tmp_path, mock_report):
    out = tmp_path / "tree.gif"
    generate_tree_growth_gif(mock_report, out, tmp_path)
    assert out.exists()
    img = Image.open(out)
    assert img.format == "GIF"

def test_generate_run_report_integration(tmp_path, monkeypatch):
    # Setup directories
    run_dir = tmp_path / "runs" / "run1"
    run_dir.mkdir(parents=True)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"median_ms": 10.0, "total_complexity": 50, "max_function_complexity": 20, "ruff_issues": 0, "bandit_issues": 0}))
    
    # Create fake events.jsonl
    events = run_dir / "events.jsonl"
    events.write_text(json.dumps({"seq": 0, "utc": "2026-12-21T00:00:00", "ist": "...", "prev_sha256": "0000000000000000000000000000000000000000000000000000000000000000", "sha256": "8a3130d226a3a4198c600f7223b37996c9c64b711a3d9220023028c467a188f6", "event": "child judged", "payload": {"variant_id": "v1", "generation": 1, "strategy": "mutate", "branch_name": "v1", "alive": True, "fitness": 0.9, "median_ms": 10.0, "throughput_mb_s": 1.0, "speedup": 2.0, "complexity": 10, "max_complexity": 5}}) + "\n")
    
    # Create fake state.json
    state = run_dir / "state.json"
    state.write_text(json.dumps({"run_id": "run1", "generation": 1, "stage": "COMPLETED", "target_rel_path": "a.py", "base_branch": "ancestor", "children": {}, "parent_branches": {}, "survivor_ids": ["v1"], "champion_id": "v1", "best_fitness": 0.9, "plateau_count": 0, "strategy_stats": {}, "started_utc": "2026-12-21T00:00:00", "updated_utc": "2026-12-21T00:00:00", "resumed_count": 0}))
    
    artifacts = generate_run_report(run_dir, tmp_path, baseline, load_diffs=False)
    assert artifacts["md"].exists()
    assert artifacts["html"].exists()
    assert artifacts["png"].exists()
    assert artifacts["gif"].exists()
    assert artifacts["txt"].exists()

def test_cli_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # create runs/run1/state.json, etc
    run_dir = tmp_path / "runs" / "run1"
    run_dir.mkdir(parents=True)
    baseline = tmp_path / "runs" / "baseline.json"
    baseline.parent.mkdir(parents=True, exist_ok=True)
    baseline.write_text(json.dumps({"median_ms": 10.0, "total_complexity": 50, "max_function_complexity": 20, "ruff_issues": 0, "bandit_issues": 0}))
    
    # events.jsonl
    events = run_dir / "events.jsonl"
    events.write_text(json.dumps({"seq": 0, "utc": "2026-12-21T00:00:00", "ist": "...", "prev_sha256": "0000000000000000000000000000000000000000000000000000000000000000", "sha256": "8a3130d226a3a4198c600f7223b37996c9c64b711a3d9220023028c467a188f6", "event": "child judged", "payload": {"variant_id": "v1", "generation": 1, "strategy": "mutate", "branch_name": "v1", "alive": True, "fitness": 0.9, "median_ms": 10.0, "throughput_mb_s": 1.0, "speedup": 2.0, "complexity": 10, "max_complexity": 5}}) + "\n")
    
    # state.json
    state = run_dir / "state.json"
    state.write_text(json.dumps({"run_id": "run1", "generation": 1, "stage": "COMPLETED", "target_rel_path": "a.py", "base_branch": "ancestor", "children": {}, "parent_branches": {}, "survivor_ids": ["v1"], "champion_id": "v1", "best_fitness": 0.9, "plateau_count": 0, "strategy_stats": {}, "started_utc": "2026-12-21T00:00:00", "updated_utc": "2026-12-21T00:00:00", "resumed_count": 0}))
    
    exit_code = main(["report", "--run-id", "run1"])
    assert exit_code == 0
    assert (run_dir / "report.html").exists()
