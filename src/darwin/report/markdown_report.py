import json
from http.client import HTTPSConnection
from urllib.parse import urlsplit

from darwin.report.models import EvolutionReport


def render_markdown_report(report: EvolutionReport, champion_diff: str = "") -> str:
    md = [f"# Evolution Report: {report.run_id}", ""]
    md.append("| Metric | Baseline | Champion |")
    md.append("| --- | --- | --- |")
    md.append(f"| Median MS | {report.baseline_ms} | {report.champion_ms} |")
    md.append(f"| Speedup | 1.0x | {report.champion_speedup:.2f}x |")
    md.append(f"| Throughput MB/s | {report.baseline_throughput_mb_s} | {next((v.throughput_mb_s for v in report.survivors if v.variant_id == report.champion_id), 0.0)} |")
    md.append(f"| Complexity | {report.baseline_complexity} | {report.champion_complexity} |")
    md.append("")
    md.append(f"**Integrity Chain**: {'Valid' if report.chain_valid else 'Invalid'} ({report.chain_events} events)")
    md.append(f"**Crash Resumes**: {report.resumed_count}")
    md.append(f"**Generation Progression**: {report.total_generations}")
    md.append("")
    md.append("## Optimization Highlights")
    for v in report.survivors:
        if v.diff_summary:
            md.append(f"- **{v.variant_id}**: {v.diff_summary}")
    
    md.append("")
    md.append("## Fossil Record")
    md.append(f"{len(report.fossils)} variants pruned.")
    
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
    return f"🚀 Evolution run {report.run_id} completed: {report.champion_speedup:.2f}x speedup! #Tirion #Optimization"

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
        conn.request("POST", parts.path, body=message.encode("utf-8"), headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status == 200
    finally:
        conn.close()
