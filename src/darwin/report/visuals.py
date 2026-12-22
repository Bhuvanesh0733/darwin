import matplotlib
import matplotlib.pyplot as plt

matplotlib.use("Agg")
from pathlib import Path

import imageio.v3 as iio
import numpy as np
from PIL import Image

from darwin.arena.sandbox import resolve_safe_path
from darwin.report.models import EvolutionReport


def generate_share_card(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path:
    safe_out = resolve_safe_path(out_path, allowed_root)
    fig, ax = plt.subplots(figsize=(12, 6.3), dpi=100)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0f172a")

    ax.text(0.05, 0.9, "DARWIN", color="white", fontsize=40, weight="bold", transform=ax.transAxes)
    ax.text(
        0.05, 0.82, f"RUN: {report.run_id}", color="#64748b", fontsize=15, transform=ax.transAxes
    )

    ax.text(
        0.5,
        0.55,
        f"{report.champion_speedup:.2f}x FASTER",
        color="#10b981",
        fontsize=60,
        weight="bold",
        ha="center",
        va="center",
        transform=ax.transAxes,
    )

    categories = ["Baseline", "Champion"]
    values = [report.baseline_ms, report.champion_ms]
    y_pos = np.arange(len(categories))

    chart_ax = fig.add_axes([0.15, 0.24, 0.68, 0.16])
    chart_ax.set_facecolor("#0f172a")
    chart_ax.barh(y_pos, values, color=["#475569", "#10b981"], height=0.6)
    chart_ax.set_yticks(y_pos)
    chart_ax.set_yticklabels(categories, color="white", fontsize=12)
    chart_ax.set_xlabel("Median Latency (ms)", color="#94a3b8")
    chart_ax.tick_params(colors="#94a3b8", labelsize=10)
    chart_ax.set_xlim(0, max(1.0, max(values) * 1.22))
    for i, v in enumerate(values):
        chart_ax.text(
            v + max(values) * 0.015, i, f"{v:.1f}ms", color="white", va="center", fontweight="bold"
        )
    for spine in chart_ax.spines.values():
        spine.set_visible(False)

    footer = f"{report.chain_events} SHA-256 events | {report.duration_hours:.2f}h unattended | {report.resumed_count} crash resumes"
    ax.text(0.5, 0.04, footer, color="#94a3b8", fontsize=12, ha="center", transform=ax.transAxes)

    ax.text(
        0.15,
        0.46,
        f"Throughput: {report.champion_throughput_mb_s:.2f} MB/s",
        color="white",
        fontsize=14,
        transform=ax.transAxes,
    )
    ax.text(
        0.85,
        0.46,
        f"Complexity: {report.champion_complexity}",
        color="white",
        fontsize=14,
        ha="right",
        transform=ax.transAxes,
    )

    ax.axis("off")
    plt.savefig(safe_out, bbox_inches=None, pad_inches=0, dpi=100)
    plt.close(fig)
    return safe_out


def generate_tree_growth_gif(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path:
    safe_out = resolve_safe_path(out_path, allowed_root)
    gens = sorted(report.generations, key=lambda g: g.generation)
    if not gens:
        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#0f172a")
        ax.text(
            0.5,
            0.5,
            f"{report.run_id}: no generations recorded",
            color="white",
            fontsize=15,
            ha="center",
            va="center",
            transform=ax.transAxes,
        )
        ax.axis("off")
        fig.canvas.draw()
        img = Image.frombytes("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba())
        frames = [img.convert("RGB")]
        plt.close(fig)
        iio.imwrite(safe_out, frames, duration=500, loop=0)
        return safe_out

    indices = np.linspace(0, len(gens) - 1, min(16, len(gens)), dtype=int)
    sampled_gens = [gens[i] for i in indices]
    if gens[-1] not in sampled_gens:
        sampled_gens.append(gens[-1])

    frames = []
    best_spd = 1.0
    for g in sampled_gens:
        best_spd = max(best_spd, g.best_speedup)
        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#0f172a")

        ax.text(
            0.05,
            0.9,
            f"Generation {g.generation}",
            color="white",
            fontsize=15,
            transform=ax.transAxes,
        )
        ax.text(
            0.05,
            0.8,
            f"Best Speedup: {best_spd:.2f}x",
            color="#10b981",
            fontsize=20,
            weight="bold",
            transform=ax.transAxes,
        )

        all_until_now = [gen for gen in gens if gen.generation <= g.generation]
        x = [gen.generation for gen in all_until_now]
        y = [gen.best_speedup for gen in all_until_now]
        ax.plot(x, y, color="#22c55e", linewidth=2)
        ax.fill_between(x, y, 1.0, color="#22c55e", alpha=0.1)

        gen_variants = [v for v in report.variants if v.generation <= g.generation]
        for v in gen_variants:
            color = "#22c55e" if v.alive else "#ef4444"
            ax.scatter(v.generation, v.speedup, color=color, s=15, alpha=0.4, edgecolors="none")

        ax.set_xlim(-0.5, max(1, report.total_generations) + 0.5)
        ax.set_ylim(0.8, max(2.0, best_spd * 1.2))
        ax.tick_params(colors="#94a3b8")
        for spine in ax.spines.values():
            spine.set_color("#334155")

        fig.canvas.draw()
        img = Image.frombytes("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba())
        frames.append(img.convert("RGB"))
        plt.close(fig)

    iio.imwrite(safe_out, frames, duration=500, loop=0)
    return safe_out
