import html

from darwin.report.models import EvolutionReport


def render_lineage_svg(report: EvolutionReport) -> str:
    # Draws Ancestor (col 0) then gen 1..N
    max_gen = report.total_generations
    width = 100 + max_gen * 120
    svg = [f'<svg width="{width}" height="300" viewBox="0 0 {width} 300" xmlns="http://www.w3.org/2000/svg">']
    svg.append('<style>.node { font: 12px sans-serif; } line { stroke: #475569; stroke-width: 2; } .alive { fill: #22c55e; } .cheater { fill: #ef4444; } .fossil { fill: #64748b; } .champion { stroke: #facc15; stroke-width: 3; }</style>')
    
    # Draw logic would go here, simplified as placeholders
    svg.append(f'<text x="10" y="20" class="node">Generation {max_gen} Lineage</text>')
    svg.append(f'<rect x="10" y="40" width="{width-20}" height="200" fill="#1e293b" rx="5"/>')
    svg.append('</svg>')
    return "\n".join(svg)

def render_fitness_chart_svg(report: EvolutionReport) -> str:
    # Fitness Progression
    width = 600
    height = 200
    svg = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">']
    svg.append('<rect x="0" y="0" width="600" height="200" fill="#1e293b" rx="5"/>')
    svg.append(f'<text x="20" y="30" fill="white" font-size="12">Fitness Progression (Champion Speedup: {report.champion_speedup:.2f}x)</text>')
    # Mock line
    svg.append('<polyline fill="none" stroke="#22c55e" stroke-width="2" points="50,150 150,120 250,80 350,50"/>')
    svg.append('</svg>')
    return "\n".join(svg)

def render_html_report(report: EvolutionReport, champion_diff: str = "") -> str:
    safe_run_id = html.escape(report.run_id)
    # Inline styles and filters
    return f"""<!DOCTYPE html>
<html>
<head>
    <title>Evolution Report: {safe_run_id}</title>
    <style>
        body {{ background-color: #0f172a; color: #e2e8f0; font-family: sans-serif; padding: 20px; }}
        .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; }}
        .card {{ background: #1e293b; padding: 20px; border-radius: 8px; border: 1px solid #334155; }}
        h1, h2 {{ color: #10b981; }}
        pre {{ background: #000; padding: 10px; overflow-x: auto; }}
        .filters button {{ background: #334155; color: white; border: none; padding: 5px 10px; cursor: pointer; }}
    </style>
</head>
<body>
    <h1>Evolution Report: {safe_run_id}</h1>
    <div class="grid">
        <div class="card"><h2>Champion Speedup</h2><p>{report.champion_speedup:.2f}x</p></div>
        <div class="card"><h2>Latency ms</h2><p>{report.champion_ms:.1f}ms</p></div>
        <div class="card"><h2>Throughput MB/s</h2><p>{report.baseline_throughput_mb_s:.2f}</p></div>
        <div class="card"><h2>Complexity Drop</h2><p>{report.baseline_complexity - report.champion_complexity}</p></div>
    </div>
    
    <h2>Lineage</h2>
    {render_lineage_svg(report)}
    
    <h2>Fitness Progression</h2>
    {render_fitness_chart_svg(report)}
    
    <h2>Fossil Record</h2>
    <p>{len(report.fossils)} variants pruned.</p>
    
    <h2>Hall of Cheaters</h2>
    <p>{len(report.cheaters)} variants caught.</p>
    
    <h2>Champion Diff</h2>
    <details>
        <summary>View Raw Champion Diff</summary>
        <pre>{html.escape(champion_diff)}</pre>
    </details>
</body>
</html>
"""
