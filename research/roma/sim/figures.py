"""Render an original two-plane bookshop and qualitative RoMa diagrams.

The two images are exact pinhole projections for lateral camera translation
and fronto-parallel planes. Markers, anchor modes and covariance ellipses
illustrate the task. None are network predictions.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Ellipse, Rectangle
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "public/img/roma"
DEMO = ROOT / "public/roma-correspondence"
W, H = 560, 340
WALL_SHIFT, SIGN_SHIFT = 56, 146  # f * baseline / depth, in pixels at full travel
CYAN, GOLD, MUTED, PURPLE = "#3fc1ff", "#ffd166", "#8b95a5", "#b48cff"
plt.rcParams.update({"figure.facecolor": "#000000", "savefig.facecolor": "#000000",
                     "axes.facecolor": "#000000", "text.color": "#ededed"})


def font(size, bold=False):
    prop = font_manager.FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal")
    return ImageFont.truetype(font_manager.findfont(prop), size)


def bookshop():
    rng = np.random.default_rng(15)
    wall = Image.new("RGB", (W + WALL_SHIFT, H), "#322c36")
    d = ImageDraw.Draw(wall)
    # Masonry stays on the same physical plane as the windows in this scene.
    for row, y in enumerate(range(-12, H, 18)):
        for x in range(-40 + 24 * (row % 2), wall.width, 48):
            d.rectangle((x, y, x+46, y+15), fill=rng.choice(["#584955", "#63515a", "#514553"]))
    d.rectangle((0, 10, wall.width, 64), fill="#153737")
    for y in (12, 61):
        d.line((0, y, wall.width, y), fill="#c79e66", width=2)
    d.text((wall.width // 2, 37), "T H E   B O O K S H O P", font=font(27, True),
           fill="#f4dba5", anchor="mm")
    for x in range(-42, wall.width, 146):
        d.rectangle((x, 82, x+121, 264), fill="#23222c")
        d.rectangle((x+6, 88, x+115, 256), fill="#ae794b")
        for y in (140, 190, 238):
            bx = x+9
            while bx < x+108:
                bw, bh = rng.integers(4, 9), rng.integers(12, 31)
                d.rectangle((bx, y-bh, bx+bw, y), fill=rng.choice(
                    ["#58424c", "#b45248", "#dfb77a", "#526966", "#795446"]))
                bx += bw + 2
            d.rectangle((x+7, y, x+114, y+4), fill="#503c39")
        d.rectangle((x+57, 84, x+63, 260), fill="#342d33")
        d.rectangle((x-4, 260, x+125, 268), fill="#b7967c")
    d.rectangle((0, 283, wall.width, H), fill="#344044")
    for y in (285, 291, 331):
        d.line((0, y, wall.width, y), fill="#566164", width=2)

    sign = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(sign)
    for x in (328, 426):
        d.rectangle((x, 169, x+6, 328), fill="#c28c68")
    d.rounded_rectangle((322, 155, 439, 300), radius=5, fill="#cfaa80")
    d.rectangle((328, 161, 433, 293), fill="#43344f")
    for x in (342, 381):
        d.polygon([(x, 193), (x+18, 190), (x+33, 198), (x+33, 231),
                   (x+18, 225), (x, 228)], fill="#eee0c5")
    d.text((381, 255), "BOOKS", font=font(22, True), fill="#f2dfbd", anchor="mm")
    d.line((351, 277, 410, 277), fill="#c69e80", width=2)
    return wall, sign


def view(wall, sign, fraction):
    wall_dx, sign_dx = round(WALL_SHIFT*fraction), round(SIGN_SHIFT*fraction)
    image = wall.crop((wall_dx, 0, wall_dx+W, H))
    image.paste(sign, (-sign_dx, 0), sign)
    return image


def cover(wall, sign):
    card = Image.new("RGB", (1200, 630), "#000000")
    d = ImageDraw.Draw(card)
    d.text((48, 30), "RoMa and RoMa v2", font=font(54, True), fill="#ededed")
    d.text((48, 104), "Where did this pixel go?", font=font(40), fill=CYAN)
    left, right, top, scale = 48, 648, 198, .9
    for origin, fraction in [(left, 0), (right, 1)]:
        pair_view = view(wall, sign, fraction)
        card.paste(pair_view.resize((504, 306), Image.Resampling.LANCZOS), (origin, top))
    for x, y, dx, color in [(288, 99, WALL_SHIFT, CYAN), (381, 244, SIGN_SHIFT, GOLD)]:
        a = (left+x*scale, top+y*scale)
        b = (right+(x-dx)*scale, top+y*scale)
        # Bend away from the other line so both source and destination remain legible.
        d.line((a, (575, a[1]+20), b), fill=color, width=3)
        for px, py in (a, b):
            d.ellipse((px-9, py-9, px+9, py+9), outline=color, width=4, fill="#101418")
    for x, name in [(left, "View A"), (right, "View B")]:
        d.text((x, 528), name, font=font(28), fill=MUTED)
    card.save(OUT / "social.png", optimize=True)


def ambiguity():
    fig, ax = plt.subplots(figsize=(10, 3.5))
    ax.set(xlim=(0, 10), ylim=(0, 3.5), aspect="equal")
    ax.axis("off")
    ax.text(.1, 3.05, "Two plausible windows", fontsize=21, weight="bold")
    for x in (1.7, 6.4):
        ax.add_patch(Rectangle((x, .65), 1.8, 1.65, facecolor="#211e1a", edgecolor=GOLD, lw=2))
        ax.plot([x+.9]*2, [.65, 2.3], color=GOLD)
        ax.plot([x, x+1.8], [1.5]*2, color=GOLD)
        ax.scatter(x+.9, 1.5, s=240, facecolor="#30291b", edgecolor=GOLD, lw=2, zorder=4)
    ax.plot([2.6, 7.3], [1.5]*2, color=MUTED, ls=":", zorder=0)
    ax.scatter(4.95, 1.5, marker="x", color="#ff5a5a", s=140, lw=3)
    ax.text(4.95, .18, "Their midpoint lands on brick", ha="center", fontsize=15)
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(OUT / "anchors.png", dpi=125, facecolor="#000000")
    plt.close(fig)


def coarse_grids(wall):
    # Magnify the same 56px window detail; dots show grid spacing only.
    card = Image.new("RGB", (1040, 420), "#000000")
    draw = ImageDraw.Draw(card)
    crop = wall.crop((145, 118, 201, 174)).resize((280, 280), Image.Resampling.NEAREST)
    for origin, stride, label, color in [(92, 14, "RoMa", GOLD), (594, 4, "RoMa v2", CYAN)]:
        card.paste(crop, (origin, 62))
        draw.text((origin, 12), label, font=font(30, True), fill=color)
        for y in range(stride // 2, 56, stride):
            for x in range(stride // 2, 56, stride):
                cx, cy = origin + 5*x, 62 + 5*y
                draw.ellipse((cx-3, cy-3, cx+3, cy+3), fill=color, outline="#151515")
        draw.text((origin, 361), f"One sample every {stride} px", font=font(22), fill="#ededed")
    card.save(OUT / "coarse-grids.png", optimize=True)


def uncertainty():
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.8))
    for ax, corner in zip(axes, (False, True)):
        ax.set(xlim=(0, 5), ylim=(0, 3), aspect="equal")
        ax.axis("off")
        ax.set_title("On the sill" if not corner else "At the corner", color="white", fontsize=19)
        ax.plot([.4, 2.5 if corner else 4.6], [1.5]*2, color=MUTED, lw=6)
        if corner:
            ax.plot([2.5]*2, [1.5, 2.7], color=MUTED, lw=6)
        for factor in (1, .64, .3):
            ax.add_patch(Ellipse((2.5, 1.5), (3.5 if not corner else .78)*factor,
                                 .72*factor, fc="none", ec=CYAN, lw=1.7))
        ax.scatter(2.5, 1.5, s=30, color=GOLD, zorder=5)
        ax.text(2.5, .37, "Sliding along the edge fits" if not corner else "Both directions constrained",
                ha="center", fontsize=13)
    fig.savefig(OUT / "uncertainty.png", dpi=125, facecolor="#000000")
    plt.close(fig)


if __name__ == "__main__":
    for directory in (OUT, DEMO):
        directory.mkdir(parents=True, exist_ok=True)
    wall, sign = bookshop()
    wall.save(DEMO / "wall.png", optimize=True)
    sign.save(DEMO / "sign.png", optimize=True)
    (DEMO / "scene.json").write_text(json.dumps({
        "width": W, "height": H, "wallShift": WALL_SHIFT, "signShift": SIGN_SHIFT,
    }, indent=2) + "\n")
    cover(wall, sign)
    ambiguity()
    coarse_grids(wall)
    uncertainty()
