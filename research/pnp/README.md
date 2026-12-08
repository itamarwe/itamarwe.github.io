# Single-image camera geometry

The article's four interactive figures share the pinhole projection in
`public/pnp/geometry.mjs`. They use synthetic metric landmarks in a
right/down/forward frame. The world view uses the existing local Three.js
camera and orbit controls. It draws line segments and labels in SVG so the
same diagram works without a WebGL context. All residuals use the native
400 × 300 image coordinates, independent of the display size.

The P3P illustration constructs two exact poses by rotating about side AB
until the third point again lies on its measured ray. The derivation is next
to `ambiguityPose`. The pose-fitting figure uses a finite-difference Jacobian
and damped least squares. It compares two deterministic landmark layouts
under identical click offsets. The center error shown is one realization.

From the repository root, with Node and a Python venv:

```sh
python -m pip install numpy scipy matplotlib
python research/pnp/sim/verify.py
python research/pnp/sim/share.py
```

The first script runs the shipping JavaScript, checks its poses against
SciPy rotations and independent least-squares fits, and reproduces the
numbers quoted in the article. The second renders the 1200 × 630 share image.
