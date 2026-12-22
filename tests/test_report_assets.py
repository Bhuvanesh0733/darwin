import json

import pytest
from PIL import Image

from darwin.cli import main
from darwin.report.exporter import generate_run_report
from darwin.report.html_report import render_html_report
from darwin.report.models import EvolutionReport, GenerationRecord, VariantRecord
from darwin.report.visuals import generate_share_card, generate_tree_growth_gif


@pytest.fixture
def mock_report():
    return EvolutionReport(
        run_id="test-run",
        target_rel_path="a.py",
        baseline_ms=10.0,
        baseline_throughput_mb_s=1.0,
        baseline_complexity=10,
        champion_id="v1",
        champion_branch="main",
        champion_speedup=2.0,
        champion_ms=5.0,
        champion_complexity=5,
        total_generations=1,
        resumed_count=0,
        chain_valid=True,
        chain_events=1,
        variants=[],
        generations=[],
        survivors=[],
        fossils=[],
        cheaters=[],
        champion_throughput_mb_s=2.0,
        started_ist="2026-12-21 00:00:00 IST",
        ended_ist="2026-12-21 00:01:00 IST",
        duration_hours=0.016,
        failure_breakdown=(("Test failure", 1),),
    )


def test_render_html_report(mock_report):
    html_content = render_html_report(mock_report, "diff content")
    assert "<!DOCTYPE html>" in html_content
    # Ensure no mock polyline
    assert 'points="50,150 150,120 250,80 350,50"' not in html_content

    body_without_svg = html_content.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in body_without_svg
    # Only allowed https is the xmlns for svg, but we replaced it.
    # Check for others.
    assert "https://" not in body_without_svg

    assert "Lineage" in html_content
    assert "What Went Wrong?" in html_content
    assert "Test failure" in html_content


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


def test_tree_growth_gif_and_html_with_generations(tmp_path, mock_report):
    v_parent = VariantRecord(
        variant_id="p1",
        generation=1,
        parent_ids=[],
        strategy="initial",
        branch_name="p1",
        alive=True,
        killed_reason="",
        cheating_flags=[],
        fitness=0.8,
        median_ms=10.0,
        throughput_mb_s=1.0,
        speedup=1.0,
        complexity=10,
        max_complexity=5,
        diff_summary="p1",
        diff_snippet="",
    )
    v_child = VariantRecord(
        variant_id="c1",
        generation=2,
        parent_ids=["p1"],
        strategy="mutate",
        branch_name="c1",
        alive=True,
        killed_reason="",
        cheating_flags=[],
        fitness=0.9,
        median_ms=5.0,
        throughput_mb_s=2.0,
        speedup=2.0,
        complexity=8,
        max_complexity=4,
        diff_summary="c1",
        diff_snippet="",
    )
    g1 = GenerationRecord(
        generation=1,
        champion_id="p1",
        best_fitness=0.8,
        best_speedup=1.0,
        survivor_count=1,
        killed_count=0,
    )
    g2 = GenerationRecord(
        generation=2,
        champion_id="c1",
        best_fitness=0.9,
        best_speedup=2.0,
        survivor_count=1,
        killed_count=0,
    )
    report = EvolutionReport(
        run_id=mock_report.run_id,
        target_rel_path=mock_report.target_rel_path,
        baseline_ms=mock_report.baseline_ms,
        baseline_throughput_mb_s=mock_report.baseline_throughput_mb_s,
        baseline_complexity=mock_report.baseline_complexity,
        champion_id="c1",
        champion_branch="c1",
        champion_speedup=2.0,
        champion_ms=5.0,
        champion_complexity=8,
        total_generations=2,
        resumed_count=0,
        chain_valid=True,
        chain_events=2,
        variants=[v_parent, v_child],
        generations=[g1, g2],
        survivors=[v_child],
        fossils=[],
        cheaters=[],
    )

    html = render_html_report(report)
    assert "<line " in html or "<line" in html
    assert "<circle " in html or "<circle" in html

    gif_out = tmp_path / "growth.gif"
    generate_tree_growth_gif(report, gif_out, tmp_path)
    assert gif_out.exists()
    img = Image.open(gif_out)
    assert img.format == "GIF"
    assert getattr(img, "n_frames", 1) > 1


def test_generate_run_report_integration(tmp_path, monkeypatch):
    run_dir = tmp_path / "runs" / "run1"
    run_dir.mkdir(parents=True)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps(
            {
                "median_ms": 10.0,
                "total_complexity": 50,
                "max_function_complexity": 20,
                "ruff_issues": 0,
                "bandit_issues": 0,
                "throughput_mb_s": 1.0,
            }
        )
    )

    events = run_dir / "events.jsonl"
    events.write_text(
        json.dumps(
            {
                "seq": 0,
                "utc": "2026-12-21T00:00:00Z",
                "ist": "...",
                "prev_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
                "sha256": "3a013401509355157121659918a56285b0d0061e87498c8c62c332822180556c",
                "event": "child judged",
                "payload": {
                    "variant_id": "v1",
                    "generation": 1,
                    "strategy": "mutate",
                    "branch_name": "v1",
                    "alive": True,
                    "fitness": 0.9,
                    "median_ms": 10.0,
                    "throughput_mb_s": 1.0,
                    "speedup": 2.0,
                    "complexity": 10,
                    "max_complexity": 5,
                },
            }
        )
        + "\n"
    )

    state = run_dir / "state.json"
    state.write_text(
        json.dumps(
            {
                "run_id": "run1",
                "generation": 1,
                "stage": "COMPLETED",
                "target_rel_path": "a.py",
                "base_branch": "ancestor",
                "children": {},
                "parent_branches": {},
                "survivor_ids": ["v1"],
                "champion_id": "v1",
                "best_fitness": 0.9,
                "plateau_count": 0,
                "strategy_stats": {},
                "started_utc": "2026-12-21T00:00:00Z",
                "updated_utc": "2026-12-21T00:00:00Z",
                "resumed_count": 0,
            }
        )
    )

    artifacts = generate_run_report(run_dir, tmp_path, baseline, load_diffs=False)
    assert artifacts["md"].exists()
    assert artifacts["html"].exists()
    assert artifacts["png"].exists()
    assert artifacts["gif"].exists()
    assert artifacts["txt"].exists()


def test_cli_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run_dir = tmp_path / "runs" / "run1"
    run_dir.mkdir(parents=True)
    baseline = tmp_path / "runs" / "baseline.json"
    baseline.parent.mkdir(parents=True, exist_ok=True)
    baseline.write_text(
        json.dumps(
            {
                "median_ms": 10.0,
                "total_complexity": 50,
                "max_function_complexity": 20,
                "ruff_issues": 0,
                "bandit_issues": 0,
                "throughput_mb_s": 1.0,
            }
        )
    )

    events = run_dir / "events.jsonl"
    events.write_text(
        json.dumps(
            {
                "seq": 0,
                "utc": "2026-12-21T00:00:00Z",
                "ist": "...",
                "prev_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
                "sha256": "3a013401509355157121659918a56285b0d0061e87498c8c62c332822180556c",
                "event": "child judged",
                "payload": {
                    "variant_id": "v1",
                    "generation": 1,
                    "strategy": "mutate",
                    "branch_name": "v1",
                    "alive": True,
                    "fitness": 0.9,
                    "median_ms": 10.0,
                    "throughput_mb_s": 1.0,
                    "speedup": 2.0,
                    "complexity": 10,
                    "max_complexity": 5,
                },
            }
        )
        + "\n"
    )

    state = run_dir / "state.json"
    state.write_text(
        json.dumps(
            {
                "run_id": "run1",
                "generation": 1,
                "stage": "COMPLETED",
                "target_rel_path": "a.py",
                "base_branch": "ancestor",
                "children": {},
                "parent_branches": {},
                "survivor_ids": ["v1"],
                "champion_id": "v1",
                "best_fitness": 0.9,
                "plateau_count": 0,
                "strategy_stats": {},
                "started_utc": "2026-12-21T00:00:00Z",
                "updated_utc": "2026-12-21T00:00:00Z",
                "resumed_count": 0,
            }
        )
    )

    exit_code = main(["report", "--run-id", "run1"])
    assert exit_code == 0
    assert (run_dir / "report.html").exists()
