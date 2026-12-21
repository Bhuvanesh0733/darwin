import matplotlib

matplotlib.use("Agg")
from pathlib import Path

import imageio.v3 as iio
from PIL import Image, ImageDraw

from darwin.arena.sandbox import resolve_safe_path
from darwin.report.models import EvolutionReport


def generate_share_card(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path:
    safe_out = resolve_safe_path(out_path, allowed_root)
    img = Image.new("RGB", (1200, 630), color="#1e1e1e")
    d = ImageDraw.Draw(img)
    d.text((50, 50), f"DARWIN: Run {report.run_id}", fill="white")
    d.text((50, 150), f"{report.champion_speedup:.2f}x Faster", fill="#4caf50")
    img.save(safe_out)
    return safe_out

def generate_tree_growth_gif(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path:
    safe_out = resolve_safe_path(out_path, allowed_root)
    frames = []
    # Create simple frames
    for i in range(max(1, report.total_generations)):
        img = Image.new("RGB", (300, 200), color="#121212")
        d = ImageDraw.Draw(img)
        d.text((10, 10), f"Gen {i+1}", fill="white")
        frames.append(img)
    
    iio.imwrite(safe_out, frames, duration=500, loop=0)
    return safe_out
