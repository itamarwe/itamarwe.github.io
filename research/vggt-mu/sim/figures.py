"""VGGT-μ illustrations. The mixed-scene diagram is schematic.

The clip solves a one-dimensional translation-only least-squares problem with
illustrative inputs. It varies one edge weight, not the iterations of the paper's
solver. Patch counts on the grid figure are exact for the stated square inputs.
"""
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
from matplotlib.collections import LineCollection
from matplotlib.patches import Polygon
import numpy as np

OUT = Path(__file__).resolve().parents[3] / "public/img/vggt-mu"
CYAN, GOLD, MUTED, TEXT = "#3fc1ff", "#ffd166", "#8b95a5", "#ededed"
plt.rcParams.update({"figure.facecolor": "#000000", "savefig.facecolor": "#000000",
                     "axes.facecolor": "#000000", "text.color": TEXT, "font.family": "DejaVu Sans"})


def canvas(width, height):
    fig = plt.figure(figsize=(width / 100, height / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0), aspect="equal")
    ax.axis("off")
    return fig, ax


def camera(ax, center, direction, color, size):
    forward = direction / np.linalg.norm(direction)
    side = np.array([-forward[1], forward[0]])
    screen = center + size * forward
    corners = [screen - .58*size*side, screen + .58*size*side]
    ax.add_patch(Polygon([center, *corners], closed=True, facecolor="#0a151e",
                         edgecolor=color, lw=1.8, zorder=4))
    ax.scatter(*center, s=16, color=color, zorder=5)


def resolution():
    fig, ax = canvas(1050, 380)
    for x, count, col in [(80, 32, MUTED), (590, 16, CYAN)]:
        y, size = 75, 215
        ticks = np.linspace(0, size, count+1)
        segments = [[(x+t, y), (x+t, y+size)] for t in ticks]
        segments.extend([[(x, y+t), (x+size, y+t)] for t in ticks])
        ax.add_collection(LineCollection(segments, colors=col, linewidths=.6))
        ax.text(x, 48, f"{16*count} × {16*count} input", fontsize=17, weight="bold")
        ax.text(x, 333, f"{count*count:,} patch tokens", fontsize=16, color=col)
    ax.annotate("", xy=(530, 183), xytext=(358, 183),
                arrowprops={"arrowstyle": "->", "color": GOLD, "lw": 2})
    fig.savefig(OUT / "patches.png", facecolor="#000000")
    plt.close(fig)


def mixed_scenes():
    fig, ax = canvas(1000, 360)
    sets = [np.array([(80, 189), (146, 86), (306, 114), (362, 238), (183, 259)]),
            np.array([(632, 152), (768, 94), (903, 206), (758, 257)])]
    a, b = sets[0][3], sets[1][0]
    ax.plot(*np.array([a, b]).T, color=MUTED, ls=":", lw=2)
    ax.text(496, 164, "low confidence", color=MUTED, ha="center", fontsize=14)
    ax.scatter(*((a+b)/2), marker="x", color="#ff5a5a", s=100, lw=2)
    for pts, color, name in zip(sets, (CYAN, GOLD), ("Courtyard", "Station")):
        for a, b in combinations(pts, 2):
            ax.plot(*np.array([a, b]).T, color=color, alpha=.5)
        for p in pts:
            camera(ax, p, pts.mean(axis=0)-p, color, 25)
        ax.text(pts[:, 0].mean(), 330, name, color=color, ha="center", fontsize=17)
    fig.savefig(OUT / "components.png", facecolor="#000000")
    plt.close(fig)


def pose_loop():
    fig, ax = canvas(1000, 366)
    ax.text(48, 56, "Three cameras on one rail", fontsize=26, weight="bold")
    ax.text(49, 105, "A → B   1 m       B → C   1 m       A → C   2.6 m", fontsize=18)
    def screen(pos):
        return 110 + 300*pos
    ax.plot([80, 923], [210, 210], color=MUTED, lw=1)
    ax.plot([screen(2.6)]*2, [154, 238], color=GOLD, ls=":")
    ax.text(screen(2.6), 140, "direct estimate", ha="center", color=GOLD, fontsize=14)
    markers = ax.scatter([], [], s=190, color=CYAN, zorder=3)
    labels = [ax.text(0, 251, "", fontsize=15, ha="center") for _ in range(3)]
    status = ax.text(48, 324, "", color=GOLD, fontsize=16)
    writer = FFMpegWriter(fps=24, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    with writer.saving(fig, str(OUT / "pose-averaging.mp4"), dpi=100):
        for frame in range(168):
            # Hold the endpoints and ease between them in either direction.
            phase = np.clip((min(frame, 167-frame)-14)/42, 0, 1)
            weight = phase*phase*(3-2*phase)
            matrix = np.array([[1, 0], [-1, 1], [0, np.sqrt(weight)]])
            target = np.array([1, 1, 2.6*np.sqrt(weight)])
            b, c = np.linalg.lstsq(matrix, target, rcond=None)[0]
            positions = [0, b, c]
            markers.set_offsets([(screen(p), 210) for p in positions])
            for label, name, pos in zip(labels, "ABC", positions):
                label.set_x(screen(pos))
                label.set_text(f"{name}   {pos:.2f} m")
            status.set_text(f"Weight on A → C     {weight:.2f}       (adjacent edges fixed at 1)")
            if frame == 77:
                fig.savefig(OUT / "pose-averaging.png", facecolor="#000000")
            writer.grab_frame(facecolor="#000000")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    resolution()
    mixed_scenes()
    pose_loop()
