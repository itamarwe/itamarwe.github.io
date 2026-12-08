---
layout: post
title: "How to Geolocate a Photo From a Single Image"
date: 2026-06-08
categories: ai
image: /img/photo-geolocation/pnp-social.png
---

![How to Geolocate a Photo From a Single Image. Three landmarks project through one camera center.](/img/photo-geolocation/pnp-social.png)

I know which rooftop I was standing on when I took this photo in Tel Aviv. Could I recover that spot just by clicking a few of the building corners in the picture?

![A photo taken in Tel Aviv — where, exactly, was the camera standing?](/img/photo-geolocation/tel-aviv-photo.jpeg)

Recognizing a landmark tells me what's in the frame. For this photo I want to know where **I** was. A distant rooftop can help answer that even if my own building never appears in the picture.

## From a rooftop corner to a pixel

Start with a single corner. Imagine a line from it to the center of the lens, $C$. Put a little rectangle in front of $C$ and mark where the line crosses it. That's the pinhole model, drawn with a virtual image plane in front so the picture is upright. Drag the original diagram to see the intersection from the side.

<iframe class="pnp-overview" src="/pnp/index.html" title="Orbit three box corners and their projections onto an image plane" loading="lazy"></iframe>

There are three ways to describe that corner. Its **world coordinates** stay fixed to the building. Its **camera coordinates** $(X_c,Y_c,Z_c)$ measure it from my lens, with $x$ right, $y$ down and $z$ forward. Its **image coordinates** $(u,v)$ are pixels measured right and down from the top left. In the camera frame, similar triangles give the horizontal and vertical slopes of the ray, $X_c/Z_c$ and $Y_c/Z_c$. Double the depth while keeping the same sideways offset and the horizontal displacement in the picture halves.

To turn those slopes into pixels, multiply by the focal lengths $f_x,f_y$ in pixels and add the **principal point** $(c_x,c_y)$, where the optical axis meets the image. This gives

$$
u=c_x+f_x X_c/Z_c,\qquad v=c_y+f_y Y_c/Z_c.
$$

<iframe class="viz-frame pnp-lab" src="/pnp/lab.html?view=intrinsics" title="Change focal length and principal point on a fixed camera" loading="lazy"></iframe>

*Increase focal length. The virtual image plane keeps its width, but moves farther from the pinhole and subtends a narrower angle. Now shift the principal point. The cross marks the same optical axis, and the field extends farther to one side of it.*

For a centered image of width $W$, the horizontal field of view is $2\arctan(W/(2f_x))$. For an off-center principal point the demo adds the left and right half-angles separately. These are ideal pinhole images. A real wide-angle lens can bend straight edges near the border. I would undistort the measured pixels first, or apply the calibrated distortion model to the predicted pixels before comparing them.

## Moving the camera

Now leave the lens alone and move the camera. Subtract its world position $C$ from the landmark $\mathbf X_w$, then rotate that difference into the camera axes with $R$. The corner's camera coordinates are $\mathbf X_c=R(\mathbf X_w-C)=R\mathbf X_w+t$. The translation column $t=-RC$ tells me **where the world origin appears in camera coordinates**. To put a pin at the camera on a map, I need the inverse, **$C=-R^\mathsf{T}t$**.

<iframe class="viz-frame pnp-lab pnp-pose" src="/pnp/lab.html?view=extrinsics" title="Translate and rotate a camera relative to fixed world axes and landmarks" loading="lazy"></iframe>

*Slide X and compare a near corner with a distant one. Then reset and try yaw. The cyan axes travel with the camera, the gray axes stay in the world, and the lens keeps the same focal length. Dragging the world view only changes where you inspect the diagram from.*

Those controls are the **six degrees of freedom** of a rigid camera. Three locate its center and three orient it. The sliders use right-handed rotations, first yaw around $y$, then pitch around the rotated $x$, then roll around the resulting optical axis. The app's map can use a different world basis as long as its landmarks and camera share it.

Here's the compact version of both steps. Collect focal lengths and principal point in the intrinsic matrix $K$ (assuming zero skew), and append a 1 to the world point so a single matrix can rotate **and** translate it.

$$
K=\begin{bmatrix} f_x&0&c_x\\0&f_y&c_y\\0&0&1\end{bmatrix},
\qquad
Z_c\begin{bmatrix}u\\v\\1\end{bmatrix}
=K\,[R\mid t]\begin{bmatrix}\mathbf X_w\\1\end{bmatrix}.
$$

These are **homogeneous coordinates**. Multiplying all three image entries by the same nonzero scale describes the same pixel. On the right, the third entry is the depth $Z_c$. Dividing through by it recovers the two pixel equations above. Only positive depth places a point in front of the camera.

## Running the projection backwards

For calibrated **Perspective-n-Point (PnP)**, I supply $K$, the distortion calibration if needed, and pairs consisting of a known 3D point and its measured pixel. What comes back is one rigid transformation $(R,t)$, or several candidates if the geometry is ambiguous.

A pixel gives me a direction. For an undistorted observation, normalize $K^{-1}(u_i,v_i,1)^\mathsf{T}$ to get a unit ray $b_i$. The landmark could be anywhere along it at positive range $d_i$. Each match asks for $RX_i+t=d_i b_i$. That's three coordinate equations with one free range, or **two independent scalar constraints**. Every match has its own range, but they all have to agree on the same rotation and translation.

With three noncollinear landmarks I know the three side lengths of their triangle in the world. The pixels tell me the three angles between the rays. Pick two of them: by the cosine rule their ranges must satisfy

$$
\|X_i-X_j\|^2=d_i^2+d_j^2-2d_i d_j\,(b_i^\mathsf{T}b_j).
$$

**P3P** solves the three coupled side-length equations for positive ranges. Each valid triple places a copy of the known triangle on the rays. Aligning the world triangle to that copy gives a rotation and translation. The surprise is that more than one copy can fit. [Ding et al., *Revisiting the P3P Problem*](https://openaccess.thecvf.com/content/CVPR2023/papers/Ding_Revisiting_the_P3P_Problem_CVPR_2023_paper.pdf)

| Matched points | Scalar constraints | Implication |
|---|---:|---|
| 1 | 2 | Underconstrained |
| 2 | 4 | Underconstrained |
| 3 | 6 | P3P can yield up to four discrete solutions |
| 4 | 8 | Generally resolves P3P ambiguity |
| Many | $2N$ | Overdetermined fit with more evidence against bad matches |

<iframe class="viz-frame pnp-lab" src="/pnp/lab.html?view=ambiguity" title="Compare exact camera poses as one through four landmarks are observed" loading="lazy"></iframe>

*Switch between poses A and B with three matches. The camera moves several metres, yet every dot stays inside its observed ring. Add D and try both poses again. With one or two matches, the slider traces one continuous family of exact fits. The two discrete poses shown for three matches are constructed from the triangle geometry.*

Counting constraints tells me when to start looking for discrete solutions. It can't tell me whether a particular set of points has one answer, or how far that answer will move after a one-pixel slip. With more landmarks, **EPnP** expresses the points through a small set of control points to get an initial pose in time linear in the number of matches. **SQPnP** seeks a global minimum of its bearing-based pose objective. Either estimate can seed a final fit in pixel space. [EPnP paper and code](https://www.epfl.ch/labs/cvlab/software/multi-view-stereo/epnp/) · [SQPnP paper](https://www.ecva.net/papers/eccv_2020/papers_ECCV/html/1969_ECCV_2020_paper.php)

## How far did the dots miss?

For a candidate pose I can project every landmark back into the photo. Call its prediction $\hat p_i$ and my click $p_i$. The residual $r_i=p_i-\hat p_i$ is an arrow from prediction to observation. Least squares chooses the pose minimizing $\sum_i\|r_i\|^2$. The readout below takes the square root of that sum divided by the number of **points**, giving an RMS distance in pixels.

<iframe class="viz-frame pnp-lab pnp-fit" src="/pnp/lab.html?view=solve" title="Adjust a six-parameter pose and minimize measured reprojection residuals" loading="lazy"></iframe>

*Move the camera until the arrows look short, then click **Fit pose**. Set the click offset to 2 px and fit again. Switch to clustered landmarks and repeat. Both layouts get exactly the same offset for each corresponding click. Compare the RMS in pixels with the distance from the known camera center in metres.*

Rotation and division by depth make this a nonlinear least-squares problem. The demo perturbs each pose parameter to measure how the residuals change, solves for a damped local step, and accepts a step when it reduces squared error. It starts from the sliders and uses the observations. The reference pose is used to make the synthetic clicks and score the result. With noise, even the true pose misses some clicks.

A click on the *wrong* corner is a different problem. Squaring a long residual can pull the whole estimate toward it. **RANSAC** fits candidate poses to small random subsets and checks how many other matches fall within a pixel tolerance. The surviving inliers can then be refined together. The demo's Fit button does ordinary least squares so you can see exactly what it minimizes. [OpenCV's PnP and refinement documentation](https://github.com/opencv/opencv/blob/4.x/modules/calib3d/doc/solvePnP.markdown)

## What if the photo has no calibration?

Suppose I recognize the four corners of a facade and know its width. Did I take the photo from across the street with a wide lens, or from farther away with a longer one? Both cameras can put the corners on exactly the same four pixels.

Take the simplest case first. I'm looking squarely at a wall of width $L$, at distance $D$ along the optical axis. Its image spans $w=fL/D$ pixels. Knowing $w$ and $L$ tells me **the ratio $f/D$**. In the figure below, the wall is 4 m wide. A 270 px lens at 6 m gives a width of 180 px. So does a 405 px lens at 9 m. Even perfect clicks on every brick couldn't distinguish those two shots.

<iframe class="viz-frame pnp-lab pnp-fit" src="/pnp/lab.html?view=focal" title="Explore camera distance and unknown focal length with a wall and foreground landmarks" loading="lazy"></iframe>

*Move **Distance to wall**. That slider adjusts focal length along with distance to keep the wall the same size. Change **Focal length** on its own to break the match. Then reset, select **Wall + foreground**, and watch point E. Click **Fit pose + focal length** to let the camera move and the lens change together.*

E sits 1 m to the right of the reference optical axis and 3 m in front of the wall. In the original shot it's 3 m from the camera in depth, so it lands $270\times1/3=90$ px to the right of the principal point. Step back 3 m and zoom to 405 px. E now lands only $405\times1/6=67.5$ px to the right. **The wall still lines up, but E misses by 22.5 px.** The foreground supplies a second depth scale. A tilted facade can supply depth variation too. The exact ambiguity here comes from looking straight at a single plane.

### How the solver finds the lens

With known calibration, each click gives PnP a ray. With unknown $f$, even the angle of that ray is open. A click 90 px from the image center makes an angle $\arctan(90/f)$ with the optical axis. A longer lens brings the ray closer to that axis. All the rays must change together because they share one lens.

**PnPf** adds focal length to the six pose parameters. Here I assume square pixels ($f_x=f_y=f$), zero skew, a known principal point, and corrected or negligible lens distortion. In a general configuration, a minimal **P4Pf** solver uses four 3D-to-2D matches. One way to see what it solves is to put each landmark somewhere along its focal-length-dependent ray and require the six pairwise distances between the four landmarks to match their known world distances. This can yield multiple candidates. Positive focal length and positive depths eliminate impossible ones, and additional landmarks let me test the survivors. [Bujňák, Kukelová and Pajdla, CVPR 2008](https://cmp.felk.cvut.cz/~kukelova/minimal/p4pf.php)

The figure uses local refinement from the displayed camera. Each step adjusts position, rotation, and $\log f$, keeping $f$ positive while reducing the sum of squared pixel residuals. With just the front-facing wall there is a whole family of zero-error fits. Once the foreground is visible, fitting from the 9 m, 405 px starting point recovers the original 6 m and 270 px in this noise-free scene.

For my rooftop photo, EXIF can help if I know what part of the sensor the delivered image covers. For an image $W$ pixels wide spanning $S$ mm of sensor, a focal length of $F$ mm corresponds to $f=FW/S$ pixels. Cropping changes $S$, and resizing changes $W$. If either is unknown, I can use a plausible focal-length range as a prior and check it against landmarks at different depths. Estimating the principal point or distortion as well would need further evidence, such as another view or a prior calibration.

## A tool built on Tel Aviv's open GIS data

For the rooftop photo I built a tool using open building footprints and elevation data for Tel Aviv. Its estimator fixes roll at zero and the principal point at the image center. It fits three position coordinates, heading, pitch and one focal length. That's six adjustable values, but only five of them describe pose.

Given a photo, you select matching visual anchors in both the image and the map — building corners work particularly well — and the system estimates the camera location.

The landmarks are in a local metric frame tied to a known geographic origin. Once I have $C$ in that frame, I convert its east and north offsets back to longitude and latitude using the same local map conversion that placed the buildings. Its vertical coordinate inherits the height reference used for the landmarks. Here's how that looks on the map.

<video src="/img/photo-geolocation/demo.mp4" controls autoplay loop muted playsinline style="width:100%;border-radius:8px;margin:1rem 0"></video>

## Getting the building heights

PnP needs the real-world 3D coordinates of each anchor — and for a building corner that means not just its latitude and longitude, but its height. A rooftop corner is only useful if I know how high it sits above the ground, and above sea level.

That turned out to be the fiddliest part, and it's worth a short detour into how elevation is modelled.

### DEM, DSM, DTM

Three closely related terms that are easy to mix up:

- **DEM (Digital Elevation Model)** — the umbrella term: a raster grid of elevation values, one height per cell.
- **DTM (Digital Terrain Model)** — the *bare-earth* surface, with buildings, trees and other objects stripped away. It's the ground you'd walk on.
- **DSM (Digital Surface Model)** — the *top* surface: it follows treetops, rooftops and everything else the sky sees first.

<video src="/img/photo-geolocation/building-heights.mp4" autoplay loop muted playsinline style="width:100%;border-radius:8px;margin:1rem 0;background:#000"></video>

*The DTM hugs the bare ground; the DSM drapes over the top of everything. The gap between them, sometimes called a normalised DSM (nDSM), is exactly the height of whatever sits on the ground:* `building height = DSM − DTM`.

### Combining two open data sources

There's no ready-made DSM I could just look rooftop heights up in, so I had to *estimate* one — by combining two free, key-less open datasets:

1. **Ground elevation (the DTM)** comes from AWS's open [Terrarium terrain-RGB tiles](https://github.com/tilezen/joerd) (based on SRTM/NED, ~30 m). They're served as ordinary PNGs where every pixel encodes metres above sea level, so a single tile fetch gives me the ground height under any point in the area.
2. **Building footprints and heights** come from **OpenStreetMap**, queried through the Overpass API. Each building is a polygon, often tagged with a `height` or a number of floors.

Adding a building's height to the ground elevation beneath it reconstructs the rooftop's absolute height above sea level — effectively the DSM value at that corner, which is exactly what PnP wants.

### Estimating heights when the data is missing

OpenStreetMap's height data is patchy, so this is where most of the estimation happens. For each building I fell back through a small ladder:

- If an explicit `height` tag exists, use the tagged height. The tag alone doesn't tell me how it was measured.
- Otherwise — and this is the common case — only the number of floors (`building:levels`) is tagged, not a height. I estimate the height as floors × ~3.2 m per storey (a typical residential floor including the slab).
- If neither exists, fall back to a sensible default of ~12 m, roughly a four-storey building.

This is also why the sharp corners of rectangular buildings make the best anchors: a right-angle corner is a single, unambiguous point that you can pin down exactly in both the photo and the map. A rounded rooftop has no such fixed point — the edge you see slides around as your viewpoint changes — so it's far harder to match the same physical spot in both views.

## How well did I locate the camera?

In the synthetic experiment, I can measure the error in metres because I know where I put the camera. Try the two layouts with the 2 px offset. The spread-out layout gives about **1.65 px RMS and 0.10 m of position error**. Clustering those same six landmarks into a smaller patch with less depth variation gives **1.71 px and 0.51 m**. Those distances describe this particular set of clicks. It shows how two fits that look equally good in the image can disagree about where the camera stood.

Image coverage gives rotation a longer lever arm. Depth variation helps separate rotation from translation because nearby corners shift more when I move sideways. At depth $Z_c$, a small sideways displacement $\Delta X$ changes a pixel by about $f_x\Delta X/Z_c$ in magnitude. With distant landmarks, a one-pixel click error can hide a sizeable movement. Adding independent corners helps, especially if they extend the spread or range of the ones I already have.

There are harder limits. If every anchor lies on one straight roof edge, rotating the camera and its position together around that world line preserves all the observations. Nearly collinear points only weakly constrain that motion. A well-spread planar facade *can* give a calibrated pose through its plane-to-image homography. When a distant plane looks almost front-on, two different tilts can fit noisy clicks nearly equally well. A corner off the plane gives them different predictions.

Finally, imagine every height in my map is two metres too high. I could move the estimated camera up two metres as well and **every pixel would still line up**. Errors in individual roofs, the terrain surface, or the lens calibration can also bias the result. For the Tel Aviv photo the estimate landed on the rooftop I recognized. That gives me a real-world check at the scale of a building. Measuring a metre-level error there would take an independently surveyed camera position.

## Try it yourself

You can try the tool with your own photo here: [itamarweiss.com/photo-geolocation](/photo-geolocation/).

<style>
.post-content .pnp-overview, .post-content .pnp-lab { display:block; width:100%; border:0; background:#000; margin:1rem 0; }
.post-content .pnp-overview { aspect-ratio:16/9; }
.post-content .pnp-lab { aspect-ratio:16/10; min-height:400px; }
.post-content .pnp-pose { min-height:440px; }
.post-content .pnp-fit { min-height:495px; }
.post-content:has(.pnp-lab) table { border-collapse:collapse; font-size:0.92em; margin:1rem 0; }
.post-content:has(.pnp-lab) th, .post-content:has(.pnp-lab) td { text-align:left; border-bottom:1px solid #34383c; padding:0.4em 0.65em; }
@media(max-width:600px) {
  .post-content:has(.pnp-lab) table { width:100%; table-layout:fixed; font-size:0.82em; }
  .post-content:has(.pnp-lab) td, .post-content:has(.pnp-lab) th { padding:0.4em 0.25em; overflow-wrap:anywhere; }
  .post-content:has(.pnp-lab) th:first-child { width:24%; }
  .post-content:has(.pnp-lab) th:nth-child(2) { width:29%; }
  .post-content .pnp-overview { aspect-ratio:1.55; }
  .post-content .pnp-lab { aspect-ratio:3/4; min-height:380px; }
  .post-content .pnp-fit, .post-content .pnp-pose { min-height:460px; }
}
</style>
