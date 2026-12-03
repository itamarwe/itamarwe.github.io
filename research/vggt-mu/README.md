# VGGT-μ

Run from this directory with ffmpeg available on PATH.

```sh
python3 -m venv .venv
.venv/bin/pip install numpy matplotlib
.venv/bin/python sim/figures.py
.venv/bin/python sim/courtyard.py
```

The script writes the patch grids, mixed-scene graph, video and poster to `public/img/vggt-mu/`. The camera placements are schematic. The grids count 16-pixel patches in square images. Every animation frame solves the rail example by least squares with camera A fixed at zero and the two adjacent edges at unit weight. The moving control is the weight on the direct A-to-C observation. The numeric benchmark comparison in the post is transcribed from Tables 1 and 2 of the VGGT-μ paper.

The social card and Great Court figure plot the paired camera centres in `sim/great-court.csv`, extracted from the authors’ [project viewer data](https://www.davnords.com/projects/vggt-mu/data/cambridge_GreatCourt/cameras.json). The left panel uses the first two coordinates. The right uses Euclidean distance in all three. Run `sim/courtyard.py --refresh` with the same Python interpreter to re-download the coordinate subset.
