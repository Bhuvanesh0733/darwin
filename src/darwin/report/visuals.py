import matplotlib
import matplotlib.pyplot as plt

matplotlib.use("Agg")
from pathlib import Path

import imageio.v3 as iio
from PIL import Image

from darwin.arena.sandbox import resolve_safe_path
from darwin.report.models import EvolutionReport


def generate_share_card(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path:
    safe_out = resolve_safe_path(out_path, allowed_root)
    # 1200x630
    fig, ax = plt.subplots(figsize=(12, 6.3), dpi=100)
    fig.set_size_inches(12, 6.3)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0f172a")
    ax.text(0.1, 0.8, "DARWIN", color="white", fontsize=30, weight="bold")
    ax.text(0.1, 0.6, f"{report.champion_speedup:.2f}x FASTER", color="#10b981", fontsize=20)
    ax.axis('off')
    plt.savefig(safe_out, bbox_inches=None, pad_inches=0, dpi=100)
    plt.close(fig)
    return safe_out

def generate_tree_growth_gif(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path:
    safe_out = resolve_safe_path(out_path, allowed_root)
    frames = []
    # Create frames via matplotlib
    for i in range(max(1, report.total_generations)):
        fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
        ax.text(0.1, 0.5, f"Gen {i+1}", fontsize=12)
        fig.canvas.draw()
        img = Image.frombytes('RGBA', fig.canvas.get_width_height(), fig.canvas.buffer_rgba())
        frames.append(img.convert('RGB'))
        plt.close(fig)
    
    iio.imwrite(safe_out, frames, duration=700, loop=0)
    return safe_out
