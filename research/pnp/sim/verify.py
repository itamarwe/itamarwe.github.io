"""Compare the browser's synthetic experiment with independent SciPy projections and fits."""
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

root = Path(__file__).resolve().parents[3]
# Exercise the exact module shipped to the browser, not a transcription of its solver.
cases = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", """
import * as g from './public/pnp/geometry.mjs';
const cases = [];
const sample = [0.4,-0.3,-1.5,0.24,-0.13,0.36];
for (const points of [g.landmarks,g.clustered]) {
  for (const noise of [0,2]) {
    const obs = g.observations(points,noise);
    const pose = g.refine(points,obs,g.initialGuess);
    cases.push({points,obs,pose,noise,type:'fit',rms:g.rms(g.residuals(points,obs,pose))});
  }
}
for (const n of [1,2,3,4]) {
  for (const fraction of n<3 ? [0,0.33,0.67,1] : [0,1]) {
    const points=g.triangle.slice(0,n), pose=g.ambiguityPose(n,fraction);
    cases.push({type:'p3p',points,pose,fraction,obs:points.map(p=>g.project(p,pose))});
  }
}
for (const distance of [4, 6, 9, 10]) {
  const pose = [...g.truth];
  pose[2] = g.wallZ - distance;
  const focal = g.calibration.f * distance / 6;
  for (const points of [g.focalScene.slice(0,4), g.focalScene]) {
    const obs = g.observations(points, 0);
    const fit = g.refineFocal(points, obs, pose, focal);
    cases.push({type:'focal',points,obs,pose,focal,fit});
  }
}
const fitObs = g.observations(g.focalScene, 0);
cases.push({type:'focal-perturbed',points:g.focalScene,obs:fitObs,pose:sample,focal:320,
  fit:g.refineFocal(g.focalScene,fitObs,sample,320)});
const point=g.landmarks[0], pixel=g.project(point,sample);
const ray=g.imageRay(pixel,g.calibration);
const depth=g.toCamera(point,sample)[2];
cases.push({type:'projection',points:[point],pose:sample,obs:[pixel],
            back:g.toWorld(g.scale(ray,depth),sample)});
if (g.project([0,0,0],[0,0,1,0,0,0]) !== null) throw Error('negative depth');
if (g.project([0,0,0],[0,0,0,0,0,0]) !== null) throw Error('zero depth');
console.log(JSON.stringify(cases));
"""], cwd=root))


def pixels(points, pose, focal=270):
    rotation = Rotation.from_euler("YXZ", pose[3:])
    camera = rotation.inv().apply(points - pose[:3])
    assert (camera[:, 2] > 0).all()
    return [200, 150] + focal * camera[:, :2] / camera[:, 2:]


for case in cases:
    points, pose, obs = (np.array(case[key]) for key in ("points", "pose", "obs"))
    predicted = pixels(points, pose, case.get("focal", 270))
    if case["type"].startswith("focal"):
        fit = case["fit"]
        np.testing.assert_allclose(pixels(points, np.array(fit["pose"]), fit["f"]), obs, atol=1e-7)
        if case["type"] == "focal":
            np.testing.assert_allclose(predicted[:4], obs[:4], atol=1e-10)
            if pose[2] == -5 and len(points) > 4:
                np.testing.assert_allclose(obs[4] - predicted[4], [22.5, 0])
        if len(points) == 4:
            np.testing.assert_allclose(fit["f"], case["focal"])
            np.testing.assert_allclose(fit["pose"], pose)
        else:
            reference = least_squares(
                lambda q: (pixels(points, q[:6], np.exp(q[6])) - obs).ravel(),
                [0.1, -2.1, -2.5, 0.05, -0.02, 0.04, np.log(300)],
            )
            np.testing.assert_allclose(fit["pose"], reference.x[:6], atol=1e-7)
            np.testing.assert_allclose(fit["f"], np.exp(reference.x[6]), atol=1e-6)
            np.testing.assert_allclose(fit["pose"], [0, -2, -2, 0, 0, 0], atol=1e-7)
            np.testing.assert_allclose(fit["f"], 270, atol=1e-6)
        continue
    if case["type"] == "fit":
        truth = np.array([0, -2, -2, 0, 0, 0])
        offsets = np.linalg.norm(obs - pixels(points, truth), axis=1)
        np.testing.assert_allclose(offsets, case["noise"], atol=1e-10)
        reference = least_squares(lambda q: (pixels(points, q)-obs).ravel(), truth)
        np.testing.assert_allclose(pose, reference.x, atol=2e-5)
        np.testing.assert_allclose(np.sqrt(np.mean(np.sum((obs-predicted)**2, axis=1))), case["rms"], atol=1e-10)
        print(f'{case["noise"]} px clicks: RMS {case["rms"]:.4f} px, center error {np.linalg.norm(pose[:3]-truth[:3]):.4f} m')
    else:
        np.testing.assert_allclose(predicted, obs, atol=1e-10)
        if case["type"] == "projection":
            np.testing.assert_allclose(case["back"], points[0], atol=1e-10)
            continue
        ref = pixels(points, np.zeros(6))
        np.testing.assert_allclose(obs[:3], ref[:3], atol=1e-10)
        if len(points) == 4 and case["fraction"] == 1:
            assert np.linalg.norm(obs[3]-ref[3]) > 40
            assert np.linalg.norm(pose[:3]) > 6

print(f"{len(cases)} cases passed")
