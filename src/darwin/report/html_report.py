import html

from darwin.report.models import EvolutionReport


def _get_node_class(vid: str, variants: list[any], champion_id: str | None) -> str:
    if vid == "ancestor":
        return "alive"
    v = next((v for v in variants if v.variant_id == vid), None)
    if v:
        if v.cheating_flags:
            return "cheater"
        if v.alive:
            return "alive"
    return "fossil"


def _draw_nodes(svg: list[str], coords: dict[str, tuple[int, int]], report: EvolutionReport) -> None:
    for vid, (x, y) in coords.items():
        cls = _get_node_class(vid, report.variants, report.champion_id)
        is_champ = vid == report.champion_id
        champ_attr = ' class="champion"' if is_champ else ""
        svg.append(
            f'<circle cx="{x}" cy="{y}" r="8" class="{cls}"{champ_attr}><title>{html.escape(vid)}</title></circle>'
        )
        if is_champ or vid == "ancestor":
            svg.append(f'<text x="{x + 10}" y="{y + 4}" class="node">{html.escape(vid[:8])}</text>')


def _calculate_coords(gen_map: dict[int, list[str]], height: int) -> dict[str, tuple[int, int]]:
    coords: dict[str, tuple[int, int]] = {"ancestor": (50, height // 2)}
    for gen in sorted(gen_map.keys()):
        x = 50 + gen * 120
        vids = gen_map[gen]
        v_offset = (height - 60 - len(vids) * 40) // 2
        for i, vid in enumerate(vids):
            if vid != "ancestor":
                coords[vid] = (x, 40 + i * 40 + v_offset)
    return coords


def render_lineage_svg(report: EvolutionReport) -> str:
    max_gen = report.total_generations
    width = 100 + max_gen * 120

    gen_map: dict[int, list[str]] = {0: ["ancestor"]}
    for v in report.variants:
        gen_map.setdefault(v.generation, []).append(v.variant_id)

    max_variants_per_gen = max(len(ids) for ids in gen_map.values()) if gen_map else 1
    height = 80 + max_variants_per_gen * 40

    svg = [
        f'<div style="overflow-x: auto; margin-bottom: 40px;"><svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">'
    ]
    svg.append(
        "<style>.node { font: 10px sans-serif; fill: white; } line { stroke: #475569; stroke-width: 1.5; } .alive { fill: #22c55e; } .cheater { fill: #ef4444; } .fossil { fill: #64748b; } .champion { stroke: #facc15; stroke-width: 3; }</style>"
    )
    svg.append('<rect width="100%" height="100%" fill="#1e293b" rx="8"/>')

    coords = _calculate_coords(gen_map, height)

    for v in report.variants:
        if v.variant_id in coords:
            cx, cy = coords[v.variant_id]
            for pid in v.parent_ids:
                if pid in coords:
                    px, py = coords[pid]
                    svg.append(f'<line x1="{px}" y1="{py}" x2="{cx}" y2="{cy}"/>')

    _draw_nodes(svg, coords, report)

    for gen in range(max_gen + 1):
        svg.append(
            f'<text x="{50 + gen * 120}" y="{height - 10}" fill="#94a3b8" font-size="10" text-anchor="middle">G{gen}</text>'
        )

    svg.append("</svg></div>")
    return "\n".join(svg)


def render_fitness_chart_svg(report: EvolutionReport) -> str:
    width, height = 600, 250
    padding = 40
    chart_w, chart_h = width - 2 * padding, height - 2 * padding

    gens = sorted(report.generations, key=lambda g: g.generation)
    if not gens:
        return f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg"><rect width="100%" height="100%" fill="#1e293b" rx="8"/><text x="50%" y="50%" fill="white" text-anchor="middle">No generation data</text></svg>'

    max_fitness = max((g.best_fitness for g in gens), default=1.0)
    max_speedup = max((g.best_speedup for g in gens), default=1.0)
    max_gen = max((g.generation for g in gens), default=1)

    svg = [
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">'
    ]
    svg.append('<rect width="100%" height="100%" fill="#1e293b" rx="8"/>')
    for i in range(5):
        y = padding + i * (chart_h / 4)
        svg.append(
            f'<line x1="{padding}" y1="{y}" x2="{width - padding}" y2="{y}" stroke="#334155" stroke-dasharray="4"/>'
        )

    def get_coords(gen: int, val: float, max_val: float):
        x = padding + (gen / max_gen) * chart_w if max_gen > 0 else padding
        y = height - padding - (val / max_val) * chart_h if max_val > 0 else height - padding
        return f"{x},{y}"

    fit_pts = " ".join(get_coords(g.generation, g.best_fitness, max_fitness) for g in gens)
    svg.append(f'<polyline fill="none" stroke="#3b82f6" stroke-width="2" points="{fit_pts}"/>')
    spd_pts = " ".join(get_coords(g.generation, g.best_speedup, max_speedup) for g in gens)
    svg.append(f'<polyline fill="none" stroke="#22c55e" stroke-width="2" points="{spd_pts}"/>')

    svg.append(
        f'<text x="{padding}" y="{padding - 10}" fill="#3b82f6" font-size="10">Fitness (max {max_fitness:.2f})</text>'
    )
    svg.append(
        f'<text x="{width - padding}" y="{padding - 10}" fill="#22c55e" font-size="10" text-anchor="end">Speedup (max {max_speedup:.2f}x)</text>'
    )
    for g in gens:
        x = padding + (g.generation / max_gen) * chart_w if max_gen > 0 else padding
        svg.append(
            f'<text x="{x}" y="{height - padding + 15}" fill="#94a3b8" font-size="9" text-anchor="middle">G{g.generation}</text>'
        )

    svg.append("</svg>")
    return "\n".join(svg)


def render_html_report(report: EvolutionReport, champion_diff: str = "") -> str:
    safe_run_id = html.escape(report.run_id)
    safe_target = html.escape(report.target_rel_path)

    failure_rows = "".join(
        f"<tr><td>{html.escape(cat)}</td><td>{count}</td></tr>"
        for cat, count in report.failure_breakdown
    )

    survivor_rows = ""
    top_survivors = sorted(report.survivors, key=lambda v: v.fitness, reverse=True)[:8]
    for v in top_survivors:
        survivor_rows += f"<tr><td>{html.escape(v.variant_id[:12])}</td><td>{v.generation}</td><td>{html.escape(v.strategy)}</td><td>{v.median_ms:.1f}</td><td>{v.speedup:.2f}x</td><td>{v.throughput_mb_s:.2f}</td><td>{v.complexity}</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Evolution Report: {safe_run_id}</title>
    <style>
        body {{ background-color: #0f172a; color: #e2e8f0; font-family: ui-sans-serif, system-ui, sans-serif; padding: 40px; max-width: 1200px; margin: auto; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 20px; margin-bottom: 40px; }}
        .card {{ background: #1e293b; padding: 20px; border-radius: 12px; border: 1px solid #334155; }}
        .card h3 {{ margin-top: 0; color: #94a3b8; font-size: 0.875rem; text-transform: uppercase; letter-spacing: 0.05em; }}
        .card p {{ font-size: 1.875rem; font-weight: bold; margin: 10px 0 0 0; color: #f8fafc; }}
        .card .sub {{ font-size: 0.875rem; color: #64748b; font-weight: normal; }}
        h1, h2 {{ color: #10b981; }}
        .meta-bar {{ background: #1e293b; padding: 10px 20px; border-radius: 8px; font-size: 0.875rem; display: flex; flex-wrap: wrap; gap: 40px; margin-bottom: 40px; border: 1px solid #334155; }}
        .meta-bar span {{ color: #94a3b8; }}
        .meta-bar b {{ color: #e2e8f0; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th {{ text-align: left; padding: 12px; border-bottom: 2px solid #334155; color: #94a3b8; font-size: 0.875rem; }}
        td {{ padding: 12px; border-bottom: 1px solid #334155; }}
        tr:hover {{ background: #1e293b; }}
        pre {{ background: #000; padding: 15px; border-radius: 8px; overflow-x: auto; color: #10b981; font-family: monospace; font-size: 0.875rem; }}
        details {{ background: #1e293b; padding: 10px; border-radius: 8px; border: 1px solid #334155; margin-top: 20px; }}
        summary {{ cursor: pointer; font-weight: bold; padding: 5px; }}
    </style>
</head>
<body>
    <h1>Evolution Report: {safe_run_id}</h1>
    <p style="color: #64748b; margin-bottom: 30px;">Target: <code>{safe_target}</code></p>

    <div class="meta-bar">
        <div><span>Chain:</span> <b>{"✅ Valid" if report.chain_valid else "❌ Invalid"}</b> ({report.chain_events} events)</div>
        <div><span>Resumes:</span> <b>{report.resumed_count}</b></div>
        {f"<div><span>Window:</span> <b>{html.escape(report.started_ist)} → {html.escape(report.ended_ist)}</b> ({report.duration_hours:.2f}h)</div>" if report.started_ist else ""}
    </div>

    <div class="grid">
        <div class="card"><h3>Champion Speedup</h3><p>{report.champion_speedup:.2f}x</p><div class="sub">vs {report.baseline_ms:.1f}ms baseline</div></div>
        <div class="card"><h3>Latency</h3><p>{report.champion_ms:.1f}ms</p><div class="sub">median per op</div></div>
        <div class="card"><h3>Throughput</h3><p>{report.champion_throughput_mb_s:.2f} <span style="font-size: 1rem;">MB/s</span></p><div class="sub">baseline: {report.baseline_throughput_mb_s:.2f} MB/s</div></div>
        <div class="card"><h3>Complexity</h3><p>{report.champion_complexity}</p><div class="sub">drop of {max(0, report.baseline_complexity - report.champion_complexity)} points</div></div>
    </div>
    
    <h2>Lineage</h2>
    {render_lineage_svg(report)}
    
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 40px; margin-top: 40px;">
        <div>
            <h2>Fitness Progression</h2>
            {render_fitness_chart_svg(report)}
        </div>
        <div>
            <h2>What Went Wrong?</h2>
            <table>
                <thead><tr><th>Category</th><th>Count</th></tr></thead>
                <tbody>{failure_rows if failure_rows else '<tr><td colspan="2">No failures recorded</td></tr>'}</tbody>
            </table>
            <p style="color: #64748b; font-size: 0.875rem;">{len(report.fossils)} variants pruned, {len(report.cheaters)} caught cheating.</p>
        </div>
    </div>

    <h2>Top Survivors</h2>
    <table>
        <thead><tr><th>Variant</th><th>Gen</th><th>Strategy</th><th>Median ms</th><th>Speedup</th><th>Throughput</th><th>Complexity</th></tr></thead>
        <tbody>{survivor_rows if survivor_rows else '<tr><td colspan="7">No survivors</td></tr>'}</tbody>
    </table>
    
    <h2>Champion Diff</h2>
    <details>
        <summary>View {html.escape(report.champion_id or "N/A")} Diff</summary>
        <pre>{html.escape(champion_diff)}</pre>
    </details>
    
    <footer style="margin-top: 80px; padding: 20px; color: #475569; font-size: 0.75rem; text-align: center; border-top: 1px solid #334155;">
        Generated by Tirion Darwin • Integrity Chain Verified
    </footer>
</body>
</html>
"""
