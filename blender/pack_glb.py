# Packs a skinned GLB: normals, uv and weights as short integers (KHR_mesh_quantization, three.js reads it as is).
#   python pack_glb.py in.glb out.glb
import sys, json, struct
import numpy as np
b = open(sys.argv[1], 'rb').read()
n = struct.unpack('<I', b[12:16])[0]
j = json.loads(b[20:20 + n]); blob = b[20 + n + 8:]
old = j['bufferViews']; views, out = [], bytearray()
def add(data, src=None, **kw):
    while len(out) % 4: out.append(0)
    v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}
    if src and 'target' in src: v['target'] = src['target']
    v.update(kw); out.extend(data); views.append(v); return len(views) - 1
def raw(a, dt, w):
    v = old[a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    assert 'byteStride' not in v or v['byteStride'] == np.dtype(dt).itemsize * w
    return np.frombuffer(blob, dt, a['count'] * w, o).reshape(-1, w)
kind = {}
for m in j['meshes']:
    for p in m['primitives']:
        for k, i in p['attributes'].items(): kind[i] = k
for i, a in enumerate(j['accessors']):
    k = kind.get(i); src = old[a['bufferView']]
    if k == 'NORMAL' and a['componentType'] == 5126:
        x = np.round(np.clip(raw(a, '<f4', 3), -1, 1) * 127).astype('i1'); x = np.hstack([x, np.zeros((len(x), 1), 'i1')])
        a.update(componentType=5120, normalized=True); a['bufferView'] = add(x.tobytes(), src, byteStride=4)
    elif k == 'TEXCOORD_0' and a['componentType'] == 5126 and raw(a, '<f4', 2).min() >= 0 and raw(a, '<f4', 2).max() <= 1:
        a.update(componentType=5123, normalized=True); a['bufferView'] = add(np.round(raw(a, '<f4', 2) * 65535).astype('<u2').tobytes(), src)
    elif k == 'WEIGHTS_0' and a['componentType'] == 5126:
        w = raw(a, '<f4', 4); w = w / w.sum(1, keepdims=True); q = np.floor(w * 255).astype(int)
        q[np.arange(len(q)), w.argmax(1)] += 255 - q.sum(1)
        a.update(componentType=5121, normalized=True); a['bufferView'] = add(q.astype('u1').tobytes(), src)
    else:
        o = src.get('byteOffset', 0); a['bufferView'] = add(blob[o:o + src['byteLength']], src, **({'byteStride': src['byteStride']} if 'byteStride' in src else {}))
        continue
    a.pop('byteOffset', None); a.pop('min', None); a.pop('max', None)
for im in j.get('images', []):
    v = old[im['bufferView']]; o = v.get('byteOffset', 0); im['bufferView'] = add(blob[o:o + v['byteLength']])
while len(out) % 4: out.append(0)
j['bufferViews'] = views; j['buffers'] = [{'byteLength': len(out)}]
for key in ('extensionsUsed', 'extensionsRequired'): j[key] = sorted(set(j.get(key, []) + ['KHR_mesh_quantization']))
js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
open(sys.argv[2], 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(out)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(out), 0x004E4942) + out)
print(len(b), '->', 28 + len(js) + len(out))
