"""Plot the authors' actual VGGT-μ camera centres for Cambridge Great Court.

The project viewer supplies paired, aligned camera centres in metres. Keep
the numeric subset used here so figures can be regenerated offline.
"""
import argparse
import json
from pathlib import Path
from urllib.request import urlopen

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "public/img/vggt-mu"
DATA = Path(__file__).resolve().parent / "great-court.csv"
SOURCE = "https://www.davnords.com/projects/vggt-mu/data/cambridge_GreatCourt/cameras.json"
CYAN, GOLD, MUTED = "#3fc1ff", "#ffd166", "#8b95a5"
plt.rcParams.update({"figure.facecolor": "#000000", "axes.facecolor": "#000000",
                     "savefig.facecolor": "#000000", "text.color": "#ededed",
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": MUTED})


def refresh():
    with urlopen(SOURCE, timeout=30) as response:
        scene = json.load(response)
    paired = np.column_stack([scene[name]["centers"] for name in ("pred", "gt")])
    np.savetxt(DATA, paired, fmt="%.4f", delimiter=",",
               header="mu_x,mu_y,mu_z,reference_x,reference_y,reference_z", comments="")


def render():
    OUT.mkdir(parents=True, exist_ok=True)
    points = np.loadtxt(DATA, delimiter=",", skiprows=1)
    pred, reference = np.hsplit(points, 2)
    error = np.linalg.norm(pred-reference, axis=1)
    fig = plt.figure(figsize=(12, 6.3), dpi=100)
    fig.text(.04, .76, "VGGT-μ", fontsize=64, weight="bold")
    fig.text(.04, .60, "Where were", fontsize=40, color=CYAN)
    fig.text(.04, .49, "the cameras?", fontsize=40, color=CYAN)
    fig.text(.045, .13, f"Great Court  /  {len(pred):,} camera positions", fontsize=16, color=MUTED)
    path = fig.add_axes([.48, .12, .5, .80], aspect="equal")
    path.axis("off")
    path.scatter(*pred[:, :2].T, s=6, c=CYAN, edgecolors="none", alpha=.85)
    fig.savefig(OUT / "social.png", facecolor="#000000")
    plt.close(fig)

    fig, (path, cdf) = plt.subplots(1, 2, figsize=(10.8, 4.6), gridspec_kw={"width_ratios": [1.15, 1]})
    fig.subplots_adjust(left=.07, bottom=.18, right=.97, top=.78, wspace=.30)
    path.set_aspect("equal")
    path.scatter(*reference[:, :2].T, s=7, color=GOLD, edgecolors="none", label="Reference")
    path.scatter(*pred[:, :2].T, s=3, color=CYAN, edgecolors="none", label="VGGT-μ")
    path.legend(frameon=False, labelcolor="#ededed", loc="upper center", ncol=2,
                bbox_to_anchor=(.5,1.2), markerscale=2)
    path.set(xlabel="x (m)", ylabel="y (m)")
    cdf.plot(np.sort(error), 100 * np.arange(1, len(error)+1) / len(error), color=CYAN, lw=2)
    for q in (.5, .9):
        value = np.quantile(error, q)
        cdf.scatter(value, q*100, s=40, color=GOLD, zorder=4)
        cdf.annotate(f"{q:.0%} within {value:.2f} m", (value, q*100), xytext=(8, -15),
                     textcoords="offset points", color=GOLD, fontsize=11)
    cdf.set(xlim=(0, np.ceil(error.max())), ylim=(0, 103), xlabel="3D position error (m)",
            ylabel="Frames within error (%)")
    for ax in (path, cdf):
        ax.spines[["top", "right"]].set_visible(False)
        for side in ("bottom","left"):
            ax.spines[side].set_color(MUTED)
    fig.suptitle(f"Great Court  /  {len(pred):,} camera positions", fontsize=19, weight="bold")
    fig.savefig(OUT / "great-court.png", dpi=125, facecolor="#000000")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="Refresh the paired centres from the authors' viewer")
    if parser.parse_args().refresh:
        refresh()
    render()
