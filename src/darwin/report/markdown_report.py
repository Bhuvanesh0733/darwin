import json
from http.client import HTTPSConnection
from urllib.parse import urlsplit

from darwin.report.models import EvolutionReport


def render_markdown_report(report: EvolutionReport, champion_diff: str = "") -> str:
    md = [f"# Evolution Report: {report.run_id}", ""]

    if report.started_ist:
        md.append(
            f"**Run Window**: {report.started_ist} to {report.ended_ist} ({report.duration_hours:.2f} h)"
        )
        md.append("")

    md.append("| Metric | Baseline | Champion |")
    md.append("| --- | --- | --- |")
    md.append(f"| Median MS | {report.baseline_ms:.2f} | {report.champion_ms:.2f} |")
    md.append(f"| Speedup | 1.00x | {report.champion_speedup:.2f}x |")
    md.append(
        f"| Throughput MB/s | {report.baseline_throughput_mb_s:.2f} | {report.champion_throughput_mb_s:.2f} |"
    )
    md.append(f"| Complexity | {report.baseline_complexity} | {report.champion_complexity} |")
    md.append("")
    md.append(
        f"**Integrity Chain**: {'Valid' if report.chain_valid else 'Invalid'} ({report.chain_events} events)"
    )
    md.append(f"**Crash Resumes**: {report.resumed_count}")
    md.append(f"**Generation Progression**: {report.total_generations}")
    md.append("")

    md.append("## Optimization Highlights")
    champion = next((v for v in report.survivors if v.variant_id == report.champion_id), None)
    if champion and champion.diff_summary:
        md.append(f"**Champion ({champion.variant_id})**: {champion.diff_summary}")
        md.append("")

    md.append("| Variant | Gen | Strategy | Median ms | Speedup | Throughput MB/s | Complexity |")
    md.append("| --- | --- | --- | --- | --- | --- | --- |")
    top_survivors = sorted(report.survivors, key=lambda v: v.fitness, reverse=True)[:8]
    for v in top_survivors:
        md.append(
            f"| {v.variant_id} | {v.generation} | {v.strategy} | {v.median_ms:.2f} | {v.speedup:.2f}x | {v.throughput_mb_s:.2f} | {v.complexity} |"
        )

    md.append("")
    md.append("## Fossil Record")
    md.append(f"{len(report.fossils)} variants pruned.")
    if report.failure_breakdown:
        md.append("")
        md.append("| Failure Category | Count |")
        md.append("| --- | --- |")
        for cat, count in report.failure_breakdown:
            md.append(f"| {cat} | {count} |")

    md.append("")
    md.append("## Hall of Cheaters")
    md.append(f"{len(report.cheaters)} variants caught.")

    if champion_diff:
        md.append("")
        md.append("## Champion Diff")
        md.append("```diff")
        md.append(champion_diff[:2000] + ("..." if len(champion_diff) > 2000 else ""))
        md.append("```")
    return "\n".join(md)


def build_social_post_draft(report: EvolutionReport) -> str:
    return (
        f"Evolution run {report.run_id}: {report.baseline_ms:.0f}ms to {report.champion_ms:.0f}ms "
        f"({report.champion_speedup:.2f}x speedup), complexity {report.baseline_complexity} to {report.champion_complexity}."
    )


def send_webhook_notification(webhook_url: str, message: str) -> bool:
    try:
        json.loads(message)
    except json.JSONDecodeError:
        message = json.dumps({"text": message})

    parts = urlsplit(webhook_url)
    if parts.scheme != "https":
        raise ValueError("Only https supported")

    conn = HTTPSConnection(parts.netloc)
    try:
        conn.request(
            "POST",
            parts.path,
            body=message.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        return response.status == 200
    finally:
        conn.close()
