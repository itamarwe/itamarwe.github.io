import * as g from './geometry.mjs';
import {makeView} from './drawing.mjs';

const $ = id => document.getElementById(id);
const modes = ['intrinsics','extrinsics','ambiguity','solve','focal'];
const requested = new URLSearchParams(location.search).get('view');
const mode = modes.includes(requested) ? requested : 'intrinsics';
const intrinsic = mode === 'intrinsics', ambiguous = mode === 'ambiguity', solving = mode === 'solve';
const focal = mode === 'focal';
const deg = Math.PI / 180;
let k, pose, count, fraction, noise, compact, foreground;
const sliders = [];
const view = makeView($('world'), $('photo'), render, mode);
document.title = {intrinsics:'Camera intrinsics',extrinsics:'Camera pose',ambiguity:'P3P ambiguity',solve:'Fit the camera pose',focal:'Pose with unknown focal length'}[mode];

function data() {
  if (focal) {
    const points = foreground ? g.focalScene : g.focalScene.slice(0,4);
    return {points, observed: g.observations(points,0)};
  }
  const points = ambiguous ? g.triangle.slice(0,count) : (compact ? g.clustered : g.landmarks);
  const observed = ambiguous ? points.map(p => g.project(p,[0,0,0,0,0,0]))
    : solving ? g.observations(points,noise) : null;
  return {points, observed};
}
function slider(name, min, max, step, unit, get, set, digits) {
  const label = document.createElement('label');
  label.className = 'slider';
  const value = document.createElement('span');
  value.className = 'value';
  value.setAttribute('aria-hidden','true');
  const input = document.createElement('input');
  input.type = 'range';
  input.setAttribute('aria-label',name);
  Object.assign(input,{min,max,step});
  label.append(name,value,input);
  $('sliders').append(label);
  input.addEventListener('input', () => { set(Number(input.value)); render(); });
  sliders.push(() => {
    const current = get();
    // Keep fitted values representable even if a local optimum exceeds the manual range.
    input.min = Math.min(min,current); input.max = Math.max(max,current);
    input.value = current;
    value.textContent = current.toFixed(digits) + unit;
    input.setAttribute('aria-valuetext',value.textContent);
  });
}
function select(name, choices, idx, change) {
  const label = document.createElement('label');
  const el = document.createElement('select');
  el.setAttribute('aria-label',name);
  for (const item of choices) el.add(new Option(item));
  el.selectedIndex = idx;
  label.append(name + ' ',el); $('options').append(label);
  el.onchange = () => { change(el.selectedIndex); render(); };
}
function matchWallScale(distance) {
  pose = [...g.truth];
  pose[2] = g.wallZ - distance;
  k.f = g.calibration.f * distance / (g.wallZ - g.truth[2]);
}

function focalControls() {
  select('Scene', ['Wall only', 'Wall + foreground'], Number(foreground), i => foreground = Boolean(i));
  slider('Distance to wall', 4, 10, 0.1, ' m', () => g.wallZ - pose[2], matchWallScale, 1);
  slider('Focal length', 150, 470, 1, ' px', () => k.f, v => k.f = v, 1);
  const fit = document.createElement('button');
  fit.textContent = 'Fit pose + focal length';
  fit.onclick = () => {
    const {points, observed} = data();
    const result = g.refineFocal(points, observed, pose, k.f);
    pose = result.pose;
    k.f = result.f;
    render();
    $('notice').textContent = 'Fit finished. ' + $('reading').textContent;
  };
  $('options').append(fit);
}

function controls() {
  $('sliders').replaceChildren(); $('options').replaceChildren(); sliders.length = 0;
  if (focal) {
    focalControls();
  } else if (intrinsic) {
    slider('Focal length',150,460,1,' px',()=>k.f,v=>k.f=v,0);
    slider('Principal u',110,290,1,' px',()=>k.cx,v=>k.cx=v,0);
    slider('Principal v',70,230,1,' px',()=>k.cy,v=>k.cy=v,0);
  } else if (ambiguous) {
    select('Matches',['1','2','3','4'],count-1,i=>{
      count = i+1;
      controls();
      $('options').querySelector('select').focus();
    });
    if (count < 3) {
      slider('Move camera',0,100,1,'%',()=>fraction*100,v=>fraction=v/100,0);
    } else {
      fraction = Math.round(fraction);
      select('Pose',['A','B'],fraction,i=>fraction=i);
    }
  } else {
    if (solving) {
      select('Landmarks',['Spread out','Clustered'],Number(compact),i=>compact=Boolean(i));
      select('Click offset',['0 px','2 px'],noise/2,i=>noise=i*2);
      const fit = document.createElement('button');
      fit.textContent = 'Fit pose';
      fit.onclick = () => {
        const {points,observed} = data();
        pose = g.refine(points,observed,pose);
        render(); $('notice').textContent = 'Fit finished. ' + $('reading').textContent;
      };
      $('options').append(fit);
    }
    ['X','Y','Z','Yaw','Pitch','Roll'].forEach((name,i) => {
      const angle = i > 2;
      const center = angle ? 0 : g.truth[i];
      const reach = angle ? 30 : 1.7;
      const unit = angle ? deg : 1;
      slider(name,center-reach,center+reach,angle ? 0.1 : 0.01,angle ? '°' : ' m',
        ()=>pose[i]/unit, v=>pose[i]=v*unit,angle ? 1 : 2);
    });
  }
}
function render() {
  if (!pose) return;
  if (ambiguous) pose = g.ambiguityPose(count,fraction);
  const {points,observed} = data();
  view.draw({points,pose,k,observed,intrinsic});
  sliders.forEach(update => update());
  const pixels = points.map(p=>g.project(p,pose,k));
  const inside = pixels.filter(p=>p && p[0]>=0 && p[0]<g.width && p[1]>=0 && p[1]<g.height).length;
  let reading;
  if (intrinsic) reading = 'Horizontal field of view ' + (g.horizontalFov(k)/deg).toFixed(1) + '°';
  else if (!observed) reading = 'Fixed focal length ' + k.f + ' px';
  else {
    const error = g.rms(g.residuals(points,observed,pose,k));
    reading = Number.isFinite(error) ? 'RMS ' + error.toFixed(2) + ' px' : 'Turn toward all landmarks to fit the pose';
    if (solving || focal) reading += ' · Camera position error ' + Math.hypot(...g.sub(pose.slice(0,3),g.truth)).toFixed(2) + ' m';
    if (focal && !foreground) reading += ' · Wall measures only f / distance';
    if (ambiguous && count === 4) reading += ' · D misses by ' + Math.hypot(...g.sub(observed[3],pixels[3])).toFixed(1) + ' px';
  }
  if (inside !== points.length) reading += ' · ' + inside + '/' + points.length + ' in frame';
  $('reading').textContent = reading;
  const fmt = arr => arr ? arr.map(v=>v.toFixed(1)).join(', ') : 'behind camera';
  const centerLine = solving || focal ? 'Camera center (m)   fit (' + fmt(pose.slice(0,3)) +
    ')   reference (' + fmt(g.truth.slice(0,3)) + ')\n' : '';
  $('values').textContent = centerLine + points.map((p,i) => String.fromCharCode(65+i) + '  (' + fmt(p) + ') m → (' +
    fmt(pixels[i]) + ') px' + (observed ? '   observed (' + fmt(observed[i]) + ')' : '')).join('\n');
}
function reset() {
  k = {...g.calibration}; pose = [...(solving ? g.initialGuess : g.truth)];
  count = 3; fraction = 1; noise = 0; compact = false;
  foreground = false;
  if (focal) matchWallScale(9);
  $('coordinates').open = false;
  $('legend').innerHTML = '<b style="color:#ffd166">● Landmark</b> · <b style="color:#3fc1ff">● Projection</b> · ' +
    (ambiguous || solving || focal ? '<b style="color:#ffd166">○ Observation</b> · arrow to observation' :
    '<b style="color:#b48cff">+ Optical axis</b>');
  controls(); view.reset(); render();
}
$('reset').onclick = reset;
reset();
new ResizeObserver(render).observe($('world'));
// Keep the in-article figure tall enough for its controls and coordinate table.
const frame = window.frameElement;
if (frame?.classList.contains('pnp-lab')) {
  const main = document.querySelector('main');
  new ResizeObserver(() => {
    frame.style.minHeight = '0';
    frame.style.height = Math.ceil(main.getBoundingClientRect().height) + 'px';
  }).observe(main);
}
