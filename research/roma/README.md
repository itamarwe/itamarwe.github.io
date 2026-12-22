# RoMa and RoMa v2

Run from this directory to regenerate the images and demo layers.

```sh
python3 -m venv .venv
.venv/bin/pip install numpy matplotlib pillow
.venv/bin/python sim/figures.py
```

The figure script draws the bookshop, social card, anchor example, coarse sampling grids and uncertainty ellipses. It saves the post figures in `public/img/roma/` and the two scene layers and their geometry in `public/roma-correspondence/`. The demo in that folder runs directly in a browser served over HTTP. It projects two fronto-parallel planes under lateral camera translation. Disparity is proportional to inverse depth. The sign's alpha mask determines visibility in each view. All artwork is original and illustrates the matching problem. The numbers in the post's benchmark table come from Table 6 of the RoMa v2 paper.
