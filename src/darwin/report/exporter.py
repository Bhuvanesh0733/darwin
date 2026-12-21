from pathlib import Path

from darwin.arena.fitness import load_baseline
from darwin.report.historian import build_evolution_report
from darwin.report.html_report import render_html_report
from darwin.report.markdown_report import render_markdown_report
from darwin.report.visuals import generate_share_card, generate_tree_growth_gif


def generate_run_report(run_dir: Path, repo_root: Path, baseline_path: Path, load_diffs: bool = True) -> dict[str, Path]:
    baseline = load_baseline(baseline_path, repo_root)
    report = build_evolution_report(run_dir, repo_root, baseline, allowed_runs_root=run_dir.parent, load_diffs=load_diffs)
    
    champion_diff = ""
    if report.variants:
        champion_diff = next((v.diff_snippet for v in report.variants if v.variant_id == report.champion_id), "")

    artifacts = {}
    
    # Write MD
    md_path = run_dir / "report.md"
    md_path.write_text(render_markdown_report(report, champion_diff), encoding="utf-8")
    artifacts["md"] = md_path
    
    # Write HTML
    html_path = run_dir / "report.html"
    html_path.write_text(render_html_report(report, champion_diff), encoding="utf-8")
    artifacts["html"] = html_path
    
    # Write Text
    txt_path = run_dir / "social-post.txt"
    txt_path.write_text(f"🚀 Evolution run {report.run_id} completed: {report.champion_speedup:.2f}x speedup! #Tirion #Optimization", encoding="utf-8")
    artifacts["txt"] = txt_path
    
    # Write PNG
    artifacts["png"] = generate_share_card(report, run_dir / "share-card.png", run_dir)
    
    # Write GIF
    artifacts["gif"] = generate_tree_growth_gif(report, run_dir / "tree-growth.gif", run_dir)
    
    return artifacts
