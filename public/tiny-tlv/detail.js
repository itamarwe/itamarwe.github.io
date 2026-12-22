// Street-level detail for the Tiny Tel Aviv viewer: full facades that replace the flat blocks of the tiled model,
// surface shading for every material, street lighting for the night view, a sky near the ground, landmark visits.
// Data: research/tiny-tlv/export_detail.py. Everything here works in metres; the viewer's root group scales it.
import * as THREE from 'three';

const [GENERIC, GLASS, ASPHALT, PAVING, GRAVEL, WALL, ROOF, PAINT, GREEN, METAL, LAMP, SHOP, PHOTO] = Array(13).keys();
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

function kindOf(name) {                                       // glTF material name -> surface kind
  const s = name.toLowerCase();
  if (s.startsWith('surf_')) {
    const k = s.slice(5);
    if (/^(asphalt|parking|court)/.test(k)) return ASPHALT;
    if (/marking|crossing/.test(k)) return PAINT;
    if (/^(grass|garden)/.test(k)) return GREEN;
    return /^(promenade|dirt|path|base)/.test(k) ? GRAVEL : PAVING;
  }
  if (/photo_(office|glazed)/.test(s)) return PHOTO;                // tower facade photos: dark pixels are its windows
  if (/light_head|signal_red|light_deco/.test(s)) return LAMP;
  if (/shop_glass|sign_atlas|facade_sign/.test(s)) return SHOP;
  if (/^(tree_|person_|car|colormap|sign_face)/.test(s)) return GENERIC;
  if (/glass|glazed/.test(s)) return GLASS;
  if (/_wall|_trim|parapet|balcony_|^fac|tower_tile|crown|podium/.test(s)) return WALL;
  if (/^(roof_flat|roof_tone|lm_roof|roof_ortho)/.test(s)) return ROOF;
  return /kerb_/.test(s) ? PAINT : /frame|mullion|pole|rail|steel|panel/.test(s) ? METAL : GENERIC;
}

export async function loadDetail({ url, renderer, scene, root, camera, controls, sun, hemi, onChange, scale }) {
  const bin = async (f) => {
    const r = await fetch(url + f); if (!r.ok) throw new Error(`HTTP ${r.status} for ${f}`);
    return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  };
  const meta = await (await fetch(url + 'detail.json')).json();
  const g = meta.ground, buf = await bin('ground.binz'), n2 = g.n * g.n;
  const terrain = new Uint16Array(buf.slice(2 * n2)), rg = new Uint8Array(2 * n2);
  { const sd = new Int8Array(buf, 0, n2), lamp = new Uint8Array(buf, n2, n2); for (let i = 0; i < n2; i++) { rg[2 * i] = sd[i] + 128; rg[2 * i + 1] = lamp[i]; } }
  const tex = new THREE.DataTexture(rg, g.n, g.n, THREE.RGFormat); tex.minFilter = tex.magFilter = THREE.LinearFilter; tex.unpackAlignment = 1; tex.needsUpdate = true;
  const tf = new Float32Array(terrain.length); for (let i = 0; i < tf.length; i++) tf[i] = terrain[i] / 1000;
  const half = new Uint16Array(tf.length); for (let i = 0; i < tf.length; i++) half[i] = THREE.DataUtils.toHalfFloat(tf[i]);
  const tTex = new THREE.DataTexture(half, g.m, g.m, THREE.RedFormat, THREE.HalfFloatType); tTex.minFilter = tTex.magFilter = THREE.LinearFilter; tTex.needsUpdate = true;
  const U = { tG: { value: tex }, tT: { value: tTex }, uG: { value: new THREE.Vector3(g.x0, g.z0, g.size) }, uN: { value: 0 }, uInv: { value: new THREE.Matrix4() } };

  // ---- sky: reflected in the glass, and faded in behind the city when the camera comes down to the street
  const SUN = sun.position.clone().normalize();
  const sky = new THREE.Mesh(new THREE.SphereGeometry(40, 32, 20), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, transparent: true,
    uniforms: { s: { value: SUN }, a: { value: 1 }, n: U.uN },
    vertexShader: 'varying vec3 d; void main() { d = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `varying vec3 d; uniform vec3 s; uniform float a, n;
      float h(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
      float v2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
      void main() {
        vec3 v = normalize(d); float y = max(v.y, 0.); vec3 c = mix(vec3(.62, .74, .82), vec3(.12, .29, .62), pow(y, .52));
        vec2 q = v.xz / (v.y + .14) * 1.5; float f = v2(q) * .5 + v2(q * 2.1) * .27 + v2(q * 4.3) * .15 + v2(q * 8.7) * .08;
        c = mix(c, vec3(.93, .94, .95), smoothstep(.52, .82, f) * smoothstep(.02, .22, v.y) * .8);
        float g = max(dot(v, s), 0.); c += vec3(1., .86, .62) * (pow(g, 900.) * 9. + pow(g, 14.) * .16);
        c = mix(c, mix(vec3(.05, .045, .07), vec3(.008, .012, .035), pow(y, .4)), n);
        gl_FragColor = vec4(c * .66, a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` }));
  sky.frustumCulled = false; sky.renderOrder = -1;
  const envScene = new THREE.Scene(); envScene.add(sky);
  { const floor = new THREE.Mesh(new THREE.CircleGeometry(38, 24).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#8d8779' })); floor.position.y = -.4; envScene.add(floor); }
  const env = new THREE.PMREMGenerator(renderer).fromScene(envScene, .02, .1, 100).texture;
  scene.add(sky);

  // ---- one shading program for the glTF materials (a kind per material) and the facade chunks (a kind per vertex)
  const patched = new Set();
  const compile = function (s) {
    Object.assign(s.uniforms, U, { uK: { value: this.userData.kind ?? 0 } });
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
      varying vec3 vCity; uniform mat4 uInv;
      #ifdef CHUNK
      attribute float kind; varying float vKind;
      #endif`).replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
      #ifdef CHUNK
      objectNormal = vec3(0., 1., 0.);   // chunks carry no normals; without one the shadow lookup is NaN
      #endif`).replace('#include <project_vertex>', `#include <project_vertex>
      vec4 cp = vec4(transformed, 1.);
      #ifdef USE_INSTANCING
      cp = instanceMatrix * cp;
      #endif
      vCity = (uInv * modelMatrix * cp).xyz;
      #ifdef CHUNK
      vKind = kind;
      #endif`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vCity; uniform sampler2D tG, tT; uniform vec3 uG; uniform float uN, uK;
      #ifdef CHUNK
      varying float vKind;
      #endif
      float h2(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
      float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
      float seams(vec2 p, float w) { vec2 d = fwidth(p), a = abs(fract(p - .5) - .5), g = smoothstep(vec2(w) + d, vec2(w), a); return max(g.x, g.y) * clamp(1.4 - 3. * max(d.x, d.y), 0., 1.); }
      float uGround(vec2 p) { return texture2D(tT, (p - uG.xy) / uG.z).r; }
      float gK, gLit, gLamp;`).replace('#include <color_fragment>', `
      vec3 c = diffuseColor.rgb;
      #ifdef CHUNK
      c = pow(vColor.rgb, vec3(2.2)); gK = floor(vKind + .5);
      #else
      gK = uK;
      #endif
      gLit = 0.; vec2 w = vCity.xz; vec3 fN = normalize(cross(dFdx(vCity), dFdy(vCity)));
      float up = abs(fN.y), near = clamp(1. - length(fwidth(vCity)) * 9., 0., 1.);
      if (gK == 1.) { vec2 q = up > .7 ? w : vec2(dot(w, normalize(vec2(-fN.z, fN.x) + 1e-5)), vCity.y); float r = h2(floor(q / vec2(1.7, 3.1)) + floor(dot(fN.xz, vec2(3., 7.)))); c *= .6 + .7 * r; gLit = up > .7 ? 0. : step(.56, r) * (.35 + r); }
      else if (gK == 2.) { c *= (.86 + .2 * n2(w * .23) + .14 * n2(w * 1.9)) * (1. + near * (h2(floor(w * 42.)) - .5) * .34) * (1. - .3 * near * smoothstep(.035, 0., abs(n2(w * .7) - .5))); }
      else if (gK == 3.) { vec2 t = w * 2.5; c *= (.93 + .12 * h2(floor(t)) + .1 * n2(w * .5) - .04) * (1. - .3 * seams(t, .02)); }
      else if (gK == 4.) { c *= (.84 + .2 * n2(w * .6) + .12 * n2(w * 3.)) * (1. + near * (h2(floor(w * 30.)) - .5) * .3); }
      else if (gK == 5.) { float u = dot(w, vec2(.77, .64)); c *= .93 + .09 * n2(vec2(u * .35, vCity.y * .3)) + .05 * n2(vec2(u * 2.6, vCity.y * .35)); }
      else if (gK == 6.) { c *= .88 + .16 * n2(w * .35) + .1 * n2(w * 2.7); }
      else if (gK == 7.) { c *= .9 + .14 * n2(w * 6.); }
      else if (gK == 8.) { c *= .7 + .5 * n2(w * 4.) + .2 * n2(w * 19.); }
      else if (gK == 12.) { float r = h2(floor(vec2(dot(w, vec2(.99, .13)) / 1.45, vCity.y / 3.04))); gLit = step(.5, r) * (.35 + r) * smoothstep(.3, .18, dot(c, vec3(.333))); }
      vec2 gr = texture2D(tG, (w - uG.xy) / uG.z).rg;
      if (up > .7 && gK >= 2. && gK != 6. && gK <= 8. && gK != 5.) c *= mix(.62, 1., smoothstep(-.1, 1.9, gr.r * 12.75 - 6.4));   // contact shade
      gLamp = gr.g; diffuseColor.rgb = c;`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nif (gK == 1.) roughnessFactor = .06; else if (gK == 9.) roughnessFactor = .42;')
      .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nif (gK == 1.) metalnessFactor = .35; else if (gK == 9.) metalnessFactor = .25;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      float hg = vCity.y - uGround(w);
      totalEmissiveRadiance += uN * (gLit * mix(vec3(1., .62, .28), vec3(1., .82, .58), fract(gLit * 7.)) * 1.1 + diffuseColor.rgb * vec3(1., .68, .36) * gLamp * .95 * exp(-max(hg, 0.) * .2) + (gK == 10. ? vec3(1.6, 1.15, .7) : gK == 11. ? diffuseColor.rgb * .7 + vec3(.42, .3, .16) : vec3(0.)));`)
      .replace('#include <lights_fragment_end>', '#ifdef USE_ENVMAP\nif (gK != 1. && gK != 9.) { radiance *= 0.; iblIrradiance *= 0.; }\n#endif\n#include <lights_fragment_end>');
  };
  function dress(m) {
    if (!m?.isMeshStandardMaterial || patched.has(m)) return;
    patched.add(m); m.userData.kind = kindOf(m.name || ''); m.envMap = env; m.onBeforeCompile = compile; m.needsUpdate = true;
  }
  const chunkMat = new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, side: THREE.DoubleSide, envMap: env, roughness: .9, metalness: 0 });
  chunkMat.defines = { ...chunkMat.defines, CHUNK: 1 }; chunkMat.onBeforeCompile = compile;

  function chunk(b, c) {
    const k = c.v, u = new Uint16Array(b, c.o, k * 3), kd = new Uint8Array(b, c.o + k * 6, k), rgb = new Uint8Array(b, c.o + k * 7, k * 3);
    let io = k * 10; io += (4 - io % 4) % 4; const zz = new Uint32Array(b, c.o + io, c.i), idx = k > 65535 ? new Uint32Array(c.i) : new Uint16Array(c.i);
    const p = new Uint16Array(k * 4), col = new Uint8Array(k * 4), hi = [0, 0, 0];
    for (let i = 0; i < k; i++) { for (let a = 0; a < 3; a++) { const x = u[a * k + i]; p[4 * i + a] = x; if (x > hi[a]) hi[a] = x; col[4 * i + a] = rgb[a * k + i]; } col[4 * i + 3] = kd[i]; }
    for (let i = 0, a = 0; i < c.i; i++) { a += (zz[i] >>> 1) ^ -(zz[i] & 1); idx[i] = a; }
    const geo = new THREE.BufferGeometry(), ib = new THREE.InterleavedBuffer(col, 4);
    geo.setAttribute('position', new THREE.BufferAttribute(p, 4, true)); geo.setAttribute('color', new THREE.InterleavedBufferAttribute(ib, 3, 0, true)); geo.setAttribute('kind', new THREE.InterleavedBufferAttribute(ib, 1, 3, false));
    geo.setIndex(new THREE.BufferAttribute(idx, 1)); geo.boundingBox = new THREE.Box3(new THREE.Vector3(), new THREE.Vector3(...hi.map((x) => x / 65535))); geo.boundingSphere = geo.boundingBox.getBoundingSphere(new THREE.Sphere());
    const m = new THREE.Mesh(geo, chunkMat); m.position.set(...c.p); m.scale.setScalar(c.s * 65535); m.updateMatrix(); m.matrixAutoUpdate = false; m.castShadow = m.receiveShadow = true;
    m.name = 'detail_' + c.n; m.userData.box = geo.boundingBox.clone().applyMatrix4(m.matrix); return m;
  }

  // ---- far facades replace the flat blocks at once; near facades come with the first zoom-in
  const group = new THREE.Group(); group.name = 'street_detail'; root.add(group);
  const far = new Map(), near = new Map(), extras = []; let nearState = 'idle', residential = null;
  const fb = await bin('far.binz'); for (const c of meta.far) { const m = chunk(fb, c); far.set(c.n, m); group.add(m); }
  function adopt(node) {                                      // called for the base and for every tile that arrives
    node.traverse((o) => {
      const n = o.name || ''; if (o.isMesh) for (const m of [o.material].flat()) dress(m);
      const own = /^(landmark_l2_)?(osm_way_\d+)(_parapet)?(_\d+)*$/.exec(n);
      if ((own && far.has(own[2])) || /^balconies_\d+_\d+$/.test(n)) o.visible = false;
      if (n === 'facade_residential') residential = o;
      if (/^landmark_rothschild-(9|19)$/.test(n)) far.set(n, o);
    });
  }
  async function loadNear() {
    nearState = 'loading';
    try { const b = await bin('near.binz'); let k = 0; for (const c of meta.near) { const m = chunk(b, c); m.visible = false; group.add(m); if (c.n.startsWith('extras_')) extras.push(m); else near.set(c.n, m); if (++k % 16 === 0) await new Promise((r) => setTimeout(r)); } nearState = 'ready'; at.set(1e9, 0, 0); onChange(true); }
    catch (e) { console.error('near facades', e); nearState = 'failed'; }
  }

  // ---- per frame
  const cam = new THREE.Vector3(), tgt = new THREE.Vector3(), at = new THREE.Vector3(1e9, 0, 0), touch = matchMedia('(pointer: coarse)').matches;
  const height = (x, z) => { const M = g.m, st = g.size / (M - 1), u = clamp((x - g.x0) / st, 0, M - 1.001), v = clamp((z - g.z0) / st, 0, M - 1.001), i = u | 0, j = v | 0, a = u - i, b = v - j, k = j * M + i; return (tf[k] * (1 - a) + tf[k + 1] * a) * (1 - b) + (tf[k + M] * (1 - a) + tf[k + M + 1] * a) * b; };
  let shadowKey = ''; const c0 = new THREE.Vector3(g.x0 + g.size / 2, 10, g.z0 + g.size / 2);
  function shadows() {                                        // whole square from afar, a tight sharp box close up
    const d = cam.distanceTo(tgt), r = d > 330 ? 0 : d > 130 ? 210 : 100, q = r ? r * .2 : 1, key = r + ':' + (r ? [Math.round(tgt.x / q), Math.round(tgt.z / q)].join() : '');
    if (key === shadowKey) return; shadowKey = key; const R = (r || 350) * scale, p = root.localToWorld(r ? new THREE.Vector3(tgt.x, height(tgt.x, tgt.z), tgt.z) : c0.clone());
    Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: .05, far: 8 }); sun.shadow.camera.updateProjectionMatrix(); sun.target.position.copy(p); sun.position.copy(p).addScaledVector(SUN, 3); sun.target.updateMatrixWorld(); sun.updateMatrixWorld(); sun.shadow.normalBias = r ? .002 : .01; renderer.shadowMap.needsUpdate = true;
  }
  function update() {
    root.updateMatrixWorld(); U.uInv.value.copy(root.matrixWorld).invert(); root.worldToLocal(cam.copy(camera.position)); root.worldToLocal(tgt.copy(controls.target));
    const over = cam.x > g.x0 && cam.z > g.z0 && cam.x < g.x0 + g.size && cam.z < g.z0 + g.size, floor = (over ? height(cam.x, cam.z) : 6) + 1.7;
    if (cam.y < floor) { cam.y = floor; camera.position.copy(root.localToWorld(cam.clone())); camera.lookAt(controls.target); }
    sky.position.copy(camera.position); sky.material.uniforms.a.value = 1 - smooth(45, 130, cam.y); sky.visible = cam.y < 130;
    if (nearState === 'idle' && cam.distanceTo(tgt) < 420) loadNear();
    if (nearState === 'ready' && cam.distanceTo(at) > 6) {
      at.copy(cam); const R = touch ? 130 : 230; let ch = false;
      for (const [n, m] of near) { const on = m.userData.box.distanceToPoint(cam) < R + (m.visible ? 15 : 0), f = far.get(n); if (on !== m.visible) { m.visible = on; if (f) f.visible = !on; ch = true; } }
      for (const m of extras) m.visible = m.userData.box.distanceToPoint(cam) < R; if (residential) residential.visible = !extras.some((m) => m.visible);
      if (ch) { shadowKey = ''; onChange(false); }
    }
    shadows();
  }
  function night(on) { U.uN.value = on ? 1 : 0; hemi.intensity = on ? .42 : 1.4; hemi.color.set(on ? '#7f95c8' : '#eef3ff'); hemi.groundColor.set(on ? '#7a5c3c' : '#5d564c'); sun.intensity = on ? .3 : 2.6; sun.color.set(on ? '#a9c0ff' : '#fff3e2'); for (const m of [...patched, chunkMat]) m.envMapIntensity = on ? .05 : 1; onChange(true); }

  // ---- landmark views: from the street side, in the sun, with nothing in the way
  const boxes = []; for (const [n, m] of far) boxes.push([n, m.userData.box]);
  function landmarkBoxes(node) { node.traverse((o) => { if (/^(landmark_(?!l2_)|shalom_meir_tower_slab)/.test(o.name)) { const b = new THREE.Box3().setFromObject(o); b.min.copy(root.worldToLocal(b.min)); b.max.copy(root.worldToLocal(b.max)); boxes.push([o.name.replace('landmark_', '').replace('_slab', ''), b]); } }); }
  function view(l) {
    const G = height(...l.p), tall = innerWidth < innerHeight, D = clamp(l.h * 2.2, 66, 230) * Math.max(1, .82 / camera.aspect), t = new THREE.Vector3(l.p[0], G + l.h * (tall ? .42 : .5), l.p[1]); let rd = 1e9, R = [0, 1], best;
    for (const r of meta.roads) for (let i = 1; i < r.length; i++) for (let q = 0; q <= 1; q += .1) { const x = r[i - 1][0] + (r[i][0] - r[i - 1][0]) * q - l.p[0], z = r[i - 1][1] + (r[i][1] - r[i - 1][1]) * q - l.p[1], d = Math.hypot(x, z); if (d < rd && d > .1) { rd = d; R = [x / d, z / d]; } }
    for (let k = 0; k < 24; k++) { const a = k * Math.PI / 12, e = new THREE.Vector3(t.x + Math.sin(a) * D * .88, t.y + D * .42, t.z + Math.cos(a) * D * .88); let s = .8 * (Math.sin(a) * SUN.x + Math.cos(a) * SUN.z) + 1.9 * (Math.sin(a) * R[0] + Math.cos(a) * R[1]); for (let q = .12; q < 1; q += .04) { const p = t.clone().lerp(e, q); if (boxes.some(([n, b]) => n !== l.id && b.containsPoint(p))) s -= .5; } if (!best || s > best.s) best = { s, e }; }
    return { position: root.localToWorld(best.e), target: root.localToWorld(t) };
  }
  return { meta, adopt, landmarkBoxes, update, night, view, get near() { return nearState; }, refreshShadows() { shadowKey = ''; } };
}
