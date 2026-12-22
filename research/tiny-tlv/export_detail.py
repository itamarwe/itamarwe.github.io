"""Export the street-level detail pack that public/tiny-tlv/detail.js lays over the tiled model.

    TTLV_REPO=<tiny-tel-aviv> python3 <tiny-tel-aviv>/tools/bpy_run.py research/tiny-tlv/export_detail.py -- NEAR.blend FAR.blend SCENE_DIR [OUT]

NEAR.blend is a build_scene.py scene with facade-kit windows on every ordinary building (fabric_l2.json with
--radius 400), FAR.blend the same with window detail 0; SCENE_DIR holds its scene.json, details.json, landmarks.json and
layers2d.json. tools/build_model.sh in the tiny-tel-aviv repository (feat/facade-kit) makes all of them from open data
in about 90 s. Output, in public/tiny-tlv/detail/<version>/ (version = short hash of the files, like model/):

    detail.json   chunk tables, the ids each chunk replaces, the landmark list, grid sizes, file hashes
    far.binz      every ordinary building with flat window panes (gzip); loads right after base.glb
    near.binz     the same buildings with recessed, framed windows, plus shutters and AC units; fetched on first zoom-in
    ground.binz   0.5 m grids: distance to walls and trunks (contact shading), street-lamp light; 2.5 m terrain

Vertices are welded by position + colour + kind and carry no normals: the viewer shades them flat. No textures, no
orthophoto. Frame: x east, y up, z south, metres, the same local frame as the glTF tiles.
"""
import gzip
import hashlib
import json
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt as edt
from shapely.geometry import Point, Polygon, shape
from shapely.ops import unary_union

repo = Path(__file__).resolve().parents[2]
args = sys.argv[sys.argv.index('--') + 1:]
near_blend, far_blend, scene_dir = args[0], args[1], Path(args[2])
out_root = Path(args[3]) if len(args) > 3 else repo / 'public/tiny-tlv/detail'
KIT_LANDMARKS = ('landmark_rothschild-9', 'landmark_rothschild-19')   # landmark specs that use the facade kit too
GENERIC, GLASS, ASPHALT, PAVING, GRAVEL, WALL, ROOF, PAINT, GREEN, METAL = range(10)   # same table as detail.js


def kind_of(name):
    s = name.lower()
    if 'glass' in s: return GLASS
    if '_wall' in s or '_trim' in s or '_balcony' in s: return WALL
    if 'roof' in s: return ROOF
    if 'frame' in s or 'rail' in s or 'alu' in s: return METAL
    return GENERIC


def srgb(c):
    c = np.clip(np.asarray(c[:3]), 0, 1)
    return np.round(255 * np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)).astype(np.uint8)


def triangles(o):
    me = o.data; me.calc_loop_triangles()
    nv, nt = len(me.vertices), len(me.loop_triangles)
    co = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', co)
    mw = np.array(o.matrix_world); co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    tv = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', tv)
    tm = np.empty(nt, np.int32); me.loop_triangles.foreach_get('material_index', tm)
    ms = [s.material for s in o.material_slots]
    return co[tv.reshape(-1, 3)], np.array([srgb(m.diffuse_color) for m in ms])[tm], np.array([kind_of(m.name) for m in ms])[tm]


def collect(path, near):
    bpy.ops.wm.open_mainfile(filepath=str(path)); G = defaultdict(list)
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.data.polygons: continue
        n = o.name.split('.')[0]
        if n.startswith('landmark_l2_') or (near and n in KIT_LANDMARKS):
            G[n.replace('landmark_l2_', '')].append(triangles(o))
        elif near and n == 'facade_residential':               # shutters, AC units, closed-in balconies: 48 m cells
            P, C, K = triangles(o); cell = np.floor(P.mean(1)[:, :2] / 48).astype(int)
            for u in np.unique(cell, axis=0):
                s = (cell == u).all(1); G[f'extras_{u[0]}_{u[1]}'].append((P[s], C[s], K[s]))
    return G


def write(G):
    blobs, table, off = [], [], 0
    for name, recs in sorted(G.items()):
        P, C, K = (np.concatenate([r[i] for r in recs]) for i in range(3))
        ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-6; P, C, K = P[ok], C[ok], K[ok]
        q = np.stack([P[..., 0], P[..., 2], -P[..., 1]], -1).reshape(-1, 3)
        lo = q.min(0); sc = float(max((q.max(0) - lo).max(), 1)) / 65535
        v = np.empty(len(q), dtype=[('p', 'u2', 3), ('k', 'u1'), ('c', 'u1', 3)])
        v['p'] = np.round((q - lo) / sc); v['k'] = np.repeat(K, 3); v['c'] = np.repeat(C, 3, 0)
        u, inv = np.unique(v, return_inverse=True)
        first = np.full(len(u), len(inv)); np.minimum.at(first, inv, np.arange(len(inv)))
        order = np.argsort(first); rank = np.empty(len(u), np.int64); rank[order] = np.arange(len(u))
        v, idx = u[order], rank[inv]
        d = np.diff(idx, prepend=0); zz = ((d << 1) ^ (d >> 63)).astype('<u4')      # delta + zigzag, planar vertices
        b = v['p'].T.astype('<u2').tobytes() + v['k'].tobytes() + v['c'].T.tobytes(); b += b'\0' * (-len(b) % 4) + zz.tobytes()
        table.append({'n': name, 'o': off, 'v': len(v), 'i': len(idx), 'p': [round(float(x), 3) for x in lo], 's': sc})
        blobs.append(b); off += len(b)
    return b''.join(blobs), table


def ground():
    S, D, L, LM = (json.loads((scene_dir / f).read_text()) for f in ('scene.json', 'details.json', 'layers2d.json', 'landmarks.json'))
    cx, cy = S['centre_local']; H = S['scene_half_m']; res = .5; N = int(2 * H / res); tf = from_origin(cx - H, cy + H, res, res)
    walls = [Polygon(p[0], p[1:]).buffer(0) for b in S['buildings'] if (b['min_height'] or 0) < 2.4 for p in b['polys']]
    walls += [shape(L['tower']), shape(L['podium'])]
    solid = rasterize([(g, 1) for g in walls] + [(Point(t['xy']).buffer(.3), 1) for t in S['trees']], (N, N), transform=tf, all_touched=True).astype(bool)
    sd = np.where(solid, -edt(solid), edt(~solid)) * res
    glow = np.zeros((N, N), np.float32); r = int(16 / res); yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    k = 1 / (1 + (np.hypot(xx, yy) * res / 3.6) ** 2); k = np.clip(k - k[0, r], 0, 1)
    for f in D['furniture']:
        if f['kind'] != 'street_light': continue
        i, j = int((f['xy'][0] - cx + H) / res), int((cy + H - f['xy'][1]) / res)
        a, b, c, d = max(0, j - r), min(N, j + r + 1), max(0, i - r), min(N, i + r + 1)
        if a < b and c < d: glow[a:b, c:d] += k[a - j + r:b - j + r, c - i + r:d - i + r]
    # terrain: the lowest ground-layer vertex level, resampled from the scene's own draped meshes
    from scipy.interpolate import griddata
    V = np.concatenate([np.asarray(m['verts'])[:, :3] for m in S['meshes'] if m['name'] in ('asphalt', 'pavement') and len(m['verts'])])
    M = 185; gx, gy = np.meshgrid(np.linspace(cx - H, cx + H, M), np.linspace(cy + H, cy - H, M))
    z = griddata(V[:, :2], V[:, 2], (gx, gy), 'linear'); z = np.where(np.isnan(z), griddata(V[:, :2], V[:, 2], (gx, gy), 'nearest'), z)
    b = np.clip(np.round(sd * 20), -127, 127).astype(np.int8).tobytes() + np.round(255 * np.clip(glow, 0, 1)).astype(np.uint8).tobytes() + np.round(z * 1000).astype('<u2').tobytes()
    P = lambda x, y: [round(x, 1), round(-y, 1)]
    roads = [[P(*c) for c in w['centreline']] for w in S['roads'] if w['name']]
    marks = [{'id': 'shalom_meir_tower', 'n': 'Shalom Meir Tower', 'he': 'מגדל שלום מאיר', 'p': P(*shape(L['tower']).centroid.coords[0]), 'h': 129}]
    H_ = {b['id']: b for b in S['buildings']}
    for l in LM['landmarks']:
        own = [H_[i] for i in l['replaces'] if i in H_]
        if own:
            c = unary_union([Polygon(p[0]).buffer(0) for b in own for p in b['polys']]).representative_point()
            spec = json.loads((Path(os.environ['TTLV_REPO']) / l['spec']).read_text())      # Hebrew name
            marks.append({'id': l['id'], 'n': l['name'], 'he': spec.get('name_he', ''), 'p': P(c.x, c.y), 'h': round(max(p['z1'] for p in l['parts']) - l['ground'], 1)})
    return b, {'x0': cx - H, 'z0': -(cy + H), 'size': 2 * H, 'n': N, 'm': M}, roads, marks


data = {}; meta = {'units': 'metres'}
gb, meta['ground'], meta['roads'], meta['landmarks'] = ground(); data['ground.binz'] = gb
data['far.binz'], meta['far'] = write(collect(far_blend, False))
data['near.binz'], meta['near'] = write(collect(near_blend, True))
data = {k: gzip.compress(v, 9, mtime=0) for k, v in data.items()}
meta['files'] = {k: {'bytes': len(v), 'sha256': hashlib.sha256(v).hexdigest()} for k, v in sorted(data.items())}
meta['triangles'] = {k: sum(c['i'] for c in meta[k]) // 3 for k in ('far', 'near')}
version = hashlib.sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()[:10]; meta['version'] = version
out = out_root / version
if out_root.exists(): shutil.rmtree(out_root)
out.mkdir(parents=True)
for k, v in data.items(): (out / k).write_bytes(v)
(out / 'detail.json').write_text(json.dumps(meta, ensure_ascii=False, separators=(',', ':')) + '\n')
print('[ttlv]', {k: len(v) for k, v in data.items()}, meta['triangles'], len(meta['far']), 'buildings', len(meta['landmarks']), 'landmarks')
print('TTLV_DETAIL_VERSION', version)
