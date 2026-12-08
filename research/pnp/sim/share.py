"""Draw a meridional slice through a synthetic pinhole camera for the post header."""
from pathlib import Path

import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[3]
fig = plt.figure(figsize=(12, 6.3), dpi=100, facecolor="#000000")
ax = fig.add_axes([0.51, 0.15, 0.46, 0.68], facecolor="#000000")
ax.set(aspect="equal", xlim=(-0.9, 7.8), ylim=(-3.2, 3.2))
ax.axis("off")
cyan, gold, muted = "#3fc1ff", "#ffd166", "#8b95a5"
fig.text(0.055, 0.74, "Perspective-n-Point", size=15, color=cyan)
fig.text(0.055, 0.61, "How to Geolocate\na Photo From\na Single Image", va="top",
         size=34, linespacing=1.18, color="#ededed", weight="bold")
f = 2.3
ax.plot([0, 7.3], [0, 0], "--", color="#74618c", lw=1)
ax.plot([f, f], [-1.55, 1.55], color=cyan, lw=2)
for z, y in [(5, 2), (7, 0.7), (5.8, -2.3)]:
    ax.plot([0, z], [0, y], color=gold, alpha=0.72, lw=1.5)
    ax.scatter(z, y, s=68, color=gold, zorder=4)
    ax.scatter(f, f*y/z, s=40, color=cyan, zorder=4)
ax.scatter(0, 0, color=cyan, s=60, zorder=5)
ax.text(-0.2, -0.5, "C", color=cyan, size=15)
ax.text(f, -1.87, "image plane", ha="center", color=cyan, size=12)
ax.text(5.3, 2.35, "landmarks", color=gold, size=12)
fig.savefig(root / "public/img/photo-geolocation/pnp-social.png", facecolor="#000000")
