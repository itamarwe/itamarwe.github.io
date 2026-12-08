import { OrthographicCamera, Vector3 } from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { add, scale, toWorld, project, imageRay, width, height, truth } from './geometry.mjs';

const cyan = '#3fc1ff', gold = '#ffd166', purple = '#b48cff', muted = '#8b95a5';
const label = i => String.fromCharCode(65 + i);

function element(parent, tag, attrs, content) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  if (content) node.textContent = content;
  parent.append(node);
}
function line(svg, a, b, color, dashed = false) {
  element(svg, 'line', {x1:a[0], y1:a[1], x2:b[0], y2:b[1], stroke:color,
    'stroke-width':1.3, 'stroke-dasharray':dashed ? '4 4' : 'none'});
}
function dot(svg, [cx, cy], color, hollow = false) {
  element(svg, 'circle', {cx, cy, r:hollow ? 5 : 3.4, fill:hollow ? 'none' : color, stroke:color, 'stroke-width':1.5});
}
function text(svg, [x, y], value, color) {
  element(svg, 'text', {x:x+5, y:y-5, fill:color}, value);
}

export function makeView(world, photo, redraw, mode) {
  const ambiguity = mode === 'ambiguity', focal = mode === 'focal';
  const eye = new OrthographicCamera(-8, 8, 6, -6, 0.1, 100);
  eye.position.set(13, 6, 7);
  const orbit = new OrbitControls(eye, world);
  orbit.target.set(0, ambiguity ? -1.9 : 1.7, focal ? 0 : -2.5);
  orbit.enablePan = false;
  orbit.enableZoom = false;
  orbit.update();
  orbit.saveState();
  orbit.addEventListener('change', redraw);
  world.addEventListener('keydown', event => {
    const angles = {ArrowLeft:-0.15, ArrowRight:0.15, ArrowUp:-0.15, ArrowDown:0.15};
    if (!(event.key in angles)) return;
    event.preventDefault();
    const offset = eye.position.clone().sub(orbit.target);
    const axis = event.key === 'ArrowLeft' || event.key === 'ArrowRight'
      ? new Vector3(0, 1, 0) : new Vector3(1, 0, 0).applyQuaternion(eye.quaternion);
    eye.position.copy(orbit.target).add(offset.applyAxisAngle(axis, angles[event.key]));
    orbit.update();
  });

  function draw({points, pose, k, observed, intrinsic}) {
    const w = world.clientWidth, h = world.clientHeight;
    if (!w || !h) return;
    const halfHeight = Math.max(ambiguity ? 4.6 : 3.8, 6.5*h/w);
    eye.top = halfHeight; eye.bottom = -halfHeight;
    eye.right = halfHeight*w/h; eye.left = -eye.right;
    eye.updateProjectionMatrix(); eye.updateMatrixWorld();
    world.replaceChildren(); photo.replaceChildren();
    world.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    const screen = ([x,y,z]) => {
      const q = new Vector3(x,-y,-z).project(eye);
      return [(q.x+1)*w/2, (1-q.y)*h/2];
    };
    const segment = (a,b,color,dash) => line(world, screen(a), screen(b), color,dash);
    const center = pose.slice(0,3);
    // The virtual sensor has a fixed physical size (200 pixels per scene metre).
    const depth = k.f / 200;
    const plane = pixel => toWorld(scale(imageRay(pixel,k),depth),pose);
    const corners = [[0,0],[width,0],[width,height],[0,height]].map(plane);
    for (const [i,p] of corners.entries()) {
      segment(center,p,'#426477');
      segment(p,corners[(i+1)%4],cyan);
    }
    const principal = plane([k.cx,k.cy]);
    segment(center,toWorld([0,0,depth+2],pose),purple,true);
    dot(world,screen(principal),purple);
    if (focal) {
      for (let i = 0; i < 4; i++) segment(points[i], points[(i+1)%4], '#a38951');
      const reference = screen(truth);
      dot(world, reference, purple, true);
      element(world, 'text', {x:reference[0],y:reference[1]-10,fill:purple,'text-anchor':'middle'}, 'Reference');
    }
    if (!focal && !ambiguity && !intrinsic) {
      for (const [origin, local] of [[[0,0,0],false],[center,true]]) {
        ['x','y','z'].forEach((name,i) => {
          const d = [0,0,0]; d[i] = local ? 0.85 : 1.4;
          const end = local ? toWorld(d,pose) : add(origin,d);
          segment(origin,end,local ? cyan : muted);
          text(world,screen(end),name + (local ? '꜀' : 'ʷ'),local ? cyan : muted);
        });
      }
    }
    points.forEach((p,i) => {
      const pixel = project(p,pose,k);
      if (pixel) {
        const q = plane(pixel);
        segment(center,q,'#816b40'); segment(q,p,'#65583e',true);
        dot(world,screen(q),cyan);
      }
      dot(world,screen(p),gold);
      text(world,screen(p),label(i),gold);
    });
    dot(world,screen(center),cyan); const [cx,cy] = screen(center);
    element(world,'text',{x:cx-4,y:Math.min(h-3,cy+16),fill:cyan,'text-anchor':'middle'},'Camera');
    const pp = [k.cx,k.cy];
    line(photo,add(pp,[-7,0]),add(pp,[7,0]),purple);
    line(photo,add(pp,[0,-7]),add(pp,[0,7]),purple);
    points.forEach((p,i) => {
      const pixel = project(p,pose,k);
      if (observed) {
        const obs = observed[i];
        if (pixel) {
          line(photo,pixel,obs,'#ff9797');
          const dx = pixel[0]-obs[0], dy = pixel[1]-obs[1], len = Math.hypot(dx,dy);
          if (len > 12) {
            for (const sign of [-1,1]) line(photo,obs,
              [obs[0]+(7*dx+sign*3*dy)/len,obs[1]+(7*dy-sign*3*dx)/len],'#ff9797');
          }
        }
        dot(photo,obs,gold,true); text(photo,obs,label(i),gold);
      }
      if (pixel) {
        dot(photo,pixel,cyan);
        if (!observed) text(photo,pixel,label(i),cyan);
      }
    });
  }
  return {draw, reset:() => orbit.reset()};
}
