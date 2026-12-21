import html

from darwin.report.models import EvolutionReport


def render_lineage_svg(report: EvolutionReport) -> str:
    # Minimalist lineage graph logic
    svg = ['<svg width="600" height="200" viewBox="0 0 600 200" xmlns="http://www.w3.org/2000/svg">']
    svg.append('<style>.node { font: 10px sans-serif; }</style>')
    svg.append(f'<text x="10" y="20" class="node">Generation {report.total_generations} Lineage</text>')
    # Placeholder for actual graph
    svg.append('<rect x="10" y="40" width="580" height="100" fill="#2d2d2d" rx="5"/>')
    svg.append('</svg>')
    return "\n".join(svg)

def render_fitness_chart_svg(report: EvolutionReport) -> str:
    svg = ['<svg width="600" height="200" viewBox="0 0 600 200" xmlns="http://www.w3.org/2000/svg">']
    svg.append('<rect x="10" y="10" width="580" height="180" fill="#1e1e1e" rx="5"/>')
    svg.append(f'<text x="20" y="30" fill="white" font-size="12">Fitness Progression (Champion Speedup: {report.champion_speedup:.2f}x)</text>')
    svg.append('</svg>')
    return "\n".join(svg)

def render_html_report(report: EvolutionReport, champion_diff: str = "") -> str:
    safe_run_id = html.escape(report.run_id)
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Evolution Report: {safe_run_id}</title>
    <style>
        body {{ background-color: #121212; color: #e0e0e0; font-family: sans-serif; padding: 20px; }}
        .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }}
        .card {{ background: #1e1e1e; padding: 15px; border-radius: 8px; border: 1px solid #333; }}
        h1, h2 {{ color: #4caf50; }}
        pre {{ background: #000; padding: 10px; overflow-x: auto; }}
    </style>
</head>
<body>
    <h1>Evolution Report: {safe_run_id}</h1>
    <div class="grid">
        <div class="card"><h2>Champion Speedup</h2><p>{report.champion_speedup:.2f}x</p></div>
        <div class="card"><h2>Complexity Drop</h2><p>{report.baseline_complexity - report.champion_complexity}</p></div>
        <div class="card"><h2>Chain Status</h2><p>{'Valid' if report.chain_valid else 'Invalid'}</p></div>
    </div>
    <h2>Lineage</h2>
    {render_lineage_svg(report)}
    <h2>Fitness Progression</h2>
    {render_fitness_chart_svg(report)}
    <h2>Fossil Record</h2>
    <p>{len(report.fossils)} variants pruned.</p>
    <h2>Hall of Cheaters</h2>
    <p>{len(report.cheaters)} variants caught.</p>
    <h2>Diff</h2>
    <pre>{html.escape(champion_diff)}</pre>
</body>
</html>
"""
    return html_content
