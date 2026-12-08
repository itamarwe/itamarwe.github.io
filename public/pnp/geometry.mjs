// World and camera frames are right-handed. At zero rotation both point
// right (+x), down (+y) and forward (+z). Positions are in metres.
export const width = 400, height = 300;
export const calibration = { f: 270, cx: 200, cy: 150 };
export const truth = [0, -2, -2, 0, 0, 0];
export const initialGuess = [0.65, -2.35, -1.5, 0.03, 0.045, -0.07];
export const landmarks = [
  [-2.2, -3.4, 3], [2.6, -3.2, 6], [-2, -0.5, 4.5],
  [1.6, -0.9, 2], [0.3, -4.2, 5.5], [1.1, -1.8, 8],
];
export const clustered = landmarks.map(([x, y, z]) => [x * 0.22, truth[1] + (y - truth[1]) * 0.22, 5 + (z - 5) * 0.18]);

// Four corners of a front-facing wall, then two off-axis foreground markers.
export const wallZ = 4;
export const focalScene = [
  [-2, -3, wallZ], [2, -3, wallZ], [2, -1, wallZ], [-2, -1, wallZ],
  [1, -2, 1], [-0.7, -2.75, 1.5],
];

export const add = (a, b) => a.map((v, i) => v + b[i]);
export const sub = (a, b) => a.map((v, i) => v - b[i]);
export const scale = (a, s) => a.map(v => v * s);
const dot = (a, b) => a.reduce((sum, v, i) => sum + v * b[i], 0);
const apply = (rows, p) => rows.map(row => dot(row, p));
const transpose = rows => rows[0].map((_, i) => rows.map(row => row[i]));

// Columns are the camera axes in the world. Intrinsic yaw (+y), then
// pitch (rotated +x), then roll (rotated +z), all in radians.
function cameraBasis([, , , yaw, pitch, roll]) {
  const a = Math.cos(yaw), b = Math.sin(yaw);
  const c = Math.cos(pitch), d = Math.sin(pitch);
  const e = Math.cos(roll), f = Math.sin(roll);
  return [
    [a*e + b*d*f, -a*f + b*d*e, b*c],
    [c*f, c*e, -d],
    [-b*e + a*d*f, b*f + a*d*e, a*c],
  ];
}
export function toWorld(p, pose) {
  return add(apply(cameraBasis(pose), p), pose);
}
export function toCamera(p, pose) {
  return apply(transpose(cameraBasis(pose)), sub(p, pose));
}
export function project(p, pose, k = calibration) {
  const [x, y, z] = toCamera(p, pose);
  if (z <= 1e-6) return null;
  return [k.cx + k.f*x/z, k.cy + k.f*y/z];
}
export function imageRay([u, v], k) {
  return [(u - k.cx)/k.f, (v - k.cy)/k.f, 1];
}
export function horizontalFov({ f, cx }) {
  return Math.atan(cx/f) + Math.atan((width-cx)/f);
}

export const triangle = [[-1.6, 0, 6], [1.6, 0, 6], [0, -1.4, 4.4], [1.3, 1, 5.6]];
// Rotation about the line AB fixes A and B. For C to lie on its original
// ray again, |s C - M|² = |C - M|², where M is the midpoint of AB.
// The roots are 1 and 2(C·M)/(C·C) - 1. The latter gives the second pose.
const mid = [0, 0, 6];
const third = triangle[2];
const secondDepth = 2 * dot(third, mid) / dot(third, third) - 1;
const firstArm = sub(third, mid), secondArm = sub(scale(third, secondDepth), mid);
const angle = Math.atan2(secondArm[2], secondArm[1]) - Math.atan2(firstArm[2], firstArm[1]);
export function ambiguityPose(count, fraction) {
  if (count === 1) {
    // Sliding along the first bearing changes only that landmark's range.
    return [...scale(triangle[0], 0.5*fraction), 0, 0, 0];
  }
  // The inverse of a world-to-camera rotation about AB.
  const pitch = -Math.atan2(Math.sin(angle), Math.cos(angle)) * fraction;
  const orientation = [0, 0, 0, 0, pitch, 0];
  return [...sub(mid, toWorld(mid, orientation)), 0, pitch, 0];
}

// A repeatable click offset with a fixed Euclidean length, in image pixels.
export function observations(points, noise) {
  return points.map((p, i) => {
    const dir = 2.4*i + 0.6;
    return add(project(p, truth), [noise*Math.cos(dir), noise*Math.sin(dir)]);
  });
}
export function residuals(points, observed, pose, k = calibration) {
  const result = [];
  for (const [i, point] of points.entries()) {
    const pixel = project(point, pose, k);
    if (!pixel) return null;
    result.push(...sub(observed[i], pixel));
  }
  return result;
}
export const rms = residual => residual ? Math.hypot(...residual) / Math.sqrt(residual.length / 2) : Infinity;

// Solve the damped normal equations by elimination with partial pivoting.
function solve(matrix, rhs) {
  const rows = matrix.map((row, i) => [...row, rhs[i]]);
  for (let i = 0; i < rhs.length; i++) {
    let pivot = i;
    for (let j = i + 1; j < rows.length; j++) {
      if (Math.abs(rows[j][i]) > Math.abs(rows[pivot][i])) pivot = j;
    }
    [rows[i], rows[pivot]] = [rows[pivot], rows[i]];
    if (Math.abs(rows[i][i]) < 1e-12) return null;
    rows[i] = scale(rows[i], 1 / rows[i][i]);
    for (let j = 0; j < rows.length; j++) {
      if (j !== i) rows[j] = sub(rows[j], scale(rows[i], rows[j][i]));
    }
  }
  return rows.map(row => row.at(-1));
}
export function refine(points, observed, start) {
  return leastSquares(start, pose => residuals(points, observed, pose));
}

export function refineFocal(points, observed, pose, focalLength) {
  // log(f) keeps the focal length positive at every finite trial step.
  const initial = [...pose, Math.log(focalLength)];
  const fit = leastSquares(initial, state => {
    const f = Math.exp(state[6]);
    if (!Number.isFinite(f) || f <= 0) return null;
    return residuals(points, observed, state.slice(0, 6), {...calibration, f});
  });
  return {pose: fit.slice(0, 6), f: Math.exp(fit[6])};
}

function leastSquares(start, evaluate) {
  let state = [...start], damping = 0.001;
  for (let iter = 0; iter < 100; iter++) {
    const r = evaluate(state);
    if (!r || rms(r) < 1e-9) break;
    const step = 1e-6;
    const cols = state.map((_, i) => {
      const perturbed = [...state];
      perturbed[i] += step;
      const next = evaluate(perturbed);
      return next && scale(sub(next, r), 1/step);
    });
    if (cols.some(col => !col)) break;
    const normal = cols.map(a => cols.map(b => dot(a, b)));
    normal.forEach((row, i) => { row[i] += damping * Math.max(1, row[i]); });
    const delta = solve(normal, cols.map(col => -dot(col, r)));
    if (!delta) break;
    const trial = add(state, delta);
    if (rms(evaluate(trial)) < rms(r)) {
      state = trial;
      damping = Math.max(1e-10, damping/3);
      if (Math.hypot(...delta) < 1e-9) break;
    } else {
      damping *= 10;
      if (damping > 1e12) break;
    }
  }
  return state;
}
