// Real fur for a skinned mesh: the skin is drawn again in thin layers, and each layer keeps only the
// strands that are still that long. Colour, length and combing direction come from the model
// (COLOR_0, _len, _comb, written by blender/make_bear.py).
import * as THREE from './vendor/three.module.js';

const S = 512;
function rand(seed) {
  let a = seed;
  return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
// nearest-point map over a wrapping square: n x n jittered points
function cells(n, jitter, seed, write) {
  const r = rand(seed), pts = [];
  for (let i = 0; i < n * n; i++) pts.push([0.5 + (r() - 0.5) * jitter, 0.5 + (r() - 0.5) * jitter, r(), r()]);
  const data = new Uint8Array(S * S * 4), k = n / S;
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const px = (x + 0.5) * k, py = (y + 0.5) * k, cx = Math.floor(px), cy = Math.floor(py);
    let best = 9, bx = 0, by = 0, bp = pts[0];
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
      const p = pts[((cy + j + n) % n) * n + ((cx + i + n) % n)];
      const dx = px - (cx + i + p[0]), dy = py - (cy + j + p[1]), d = dx * dx + dy * dy;
      if (d < best) { best = d; bx = dx; by = dy; bp = p; }
    }
    write(data, (y * S + x) * 4, bx, by, Math.sqrt(best), bp);
  }
  return data;
}
function texture(data, filter) {
  const t = new THREE.DataTexture(data, S, S, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = t.minFilter = filter;
  t.needsUpdate = true;
  return t;
}
let maps;
function furMaps() {
  if (maps) return maps;
  const strand = cells(118, 0.9, 7, (d, i, x, y, r, p) => {
    d[i] = Math.max(0, 1 - r * 1.55) * 255;   // 1 in the middle of a strand
    d[i + 1] = p[2] * 255; d[i + 2] = p[3] * 255; d[i + 3] = 255;
  });
  const clump = cells(17, 0.95, 21, (d, i, x, y, r, p) => {
    d[i] = (x / 2.4 + 0.5) * 255; d[i + 1] = (y / 2.4 + 0.5) * 255; d[i + 2] = p[2] * 255; d[i + 3] = p[3] * 255;
  });
  maps = { strand: texture(strand, THREE.LinearFilter), clump: texture(clump, THREE.NearestFilter) };
  return maps;
}

// how many metres one unit of uv covers, so strands have the same width on any model
function uvScale(geo) {
  const p = geo.attributes.position, u = geo.attributes.uv, ix = geo.index;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  let A = 0, U = 0;
  for (let i = 0; i < ix.count; i += 3) {
    const i0 = ix.getX(i), i1 = ix.getX(i + 1), i2 = ix.getX(i + 2);
    a.fromBufferAttribute(p, i0); b.fromBufferAttribute(p, i1).sub(a); c.fromBufferAttribute(p, i2).sub(a);
    A += b.cross(c).length() / 2;
    U += Math.abs((u.getX(i1) - u.getX(i0)) * (u.getY(i2) - u.getY(i0)) - (u.getX(i2) - u.getX(i0)) * (u.getY(i1) - u.getY(i0))) / 2;
  }
  return Math.sqrt(A / Math.max(U, 1e-6));
}

export function growFur(skin, { layers = 30, tile = 0.42, light = new THREE.Vector3(-4, 8, 6) } = {}) {
  const { strand, clump } = furMaps();
  const uni = {
    uStrand: { value: strand }, uClump: { value: clump },
    uTile: { value: uvScale(skin.geometry) / tile },
    uKey: { value: light.clone().normalize() },
  };
  const make = (i) => {
    const m = new THREE.MeshLambertMaterial({ vertexColors: true, transparent: i > 0, shadowSide: THREE.DoubleSide });
    const uT = { value: 0 };
    m.userData.t = uT;
    m.customProgramCacheKey = () => (i ? 'fur-layer' : 'fur-skin');
    m.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, uni, { uT });
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', `#include <common>
          attribute vec3 _comb; attribute float _len; uniform float uT;
          varying vec2 vFur; varying float vLen; varying vec3 vStrand;`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          vFur = uv; vLen = _len;
          transformed += (objectNormal * (uT * 0.80 - uT * uT * 0.40) + _comb * (uT * 0.45 + uT * uT * 0.70)) * _len;`)
        .replace('#include <skinning_vertex>', `#include <skinning_vertex>
          vec3 lay = normalize(_comb * (0.45 + 1.4 * uT) + objectNormal * (0.80 - 0.80 * uT) + 1e-4);
          #ifdef USE_SKINNING
            lay = (bindMatrixInverse * (skinWeight.x * boneMatX + skinWeight.y * boneMatY + skinWeight.z * boneMatZ + skinWeight.w * boneMatW) * bindMatrix * vec4(lay, 0.0)).xyz;
          #endif
          vStrand = normalMatrix * lay;`);
      if (!i) sh.vertexShader = sh.vertexShader.replace('attribute vec2 uv;', '');
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', `#include <common>
          uniform sampler2D uStrand, uClump; uniform float uT, uTile; uniform vec3 uKey;
          varying vec2 vFur; varying float vLen; varying vec3 vStrand;
          float furGloss;`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          vec2 q = vFur * uTile;
          vec4 c1 = texture2D(uClump, q);
          vec4 c2 = texture2D(uClump, q * 0.37 + 0.31);
          float longFur = smoothstep(0.012, 0.045, vLen);
          float pull = uT * uT * longFur;
          vec2 away = (c1.xy - 0.5) * 2.4 / 17.0 * pull * 1.5;
          vec4 s = texture2D(uStrand, q + away);
          // strands thinner than a pixel blend together instead of sparkling
          float thin = smoothstep(0.5, 1.8, length(fwidth(q)) * 118.0);
          s = mix(s, vec4(0.62, 0.55, 0.5, 1.0), thin * 0.7);
          float h = (0.45 + 0.55 * s.g) * mix(1.0, 0.62 + 0.38 * c1.b, longFur) * mix(1.0, 0.78 + 0.3 * c2.b, longFur);
          ${i ? `float width = 1.0 - uT / max(h, 0.01);
          float a = smoothstep(0.0, 0.16, s.r - (1.0 - sqrt(max(width, 0.0))) * 0.95);
          if (vLen < 0.0015 || width <= 0.0 || a < 0.12) discard;
          diffuseColor.a *= a * (1.0 - 0.55 * smoothstep(0.6, 1.0, uT));` : ''}
          float depth = mix(1.0, smoothstep(-0.15, 0.85, uT), smoothstep(0.002, 0.03, vLen) * 0.8);
          vec3 tip = diffuseColor.rgb * vec3(1.5, 1.46, 1.4) + vec3(0.012, 0.009, 0.006);
          diffuseColor.rgb = mix(diffuseColor.rgb * 0.62, tip, uT * uT) * (0.24 + 0.90 * depth);
          diffuseColor.rgb *= (0.80 + 0.40 * s.b) * mix(1.0, 0.76 + 0.42 * c1.a, longFur) * mix(1.0, 0.84 + 0.3 * c2.a, longFur);
          furGloss = uT * smoothstep(0.003, 0.03, vLen);`)
        .replace('#include <opaque_fragment>', `
          vec3 T = normalize(vStrand), V = normalize(vViewPosition);
          vec3 Lk = normalize((viewMatrix * vec4(uKey, 0.0)).xyz);
          float th = dot(T, normalize(Lk + V));
          float lit = smoothstep(-0.1, 0.5, dot(normalize(vNormal), Lk));
          outgoingLight += (diffuseColor.rgb * 0.9 + 0.012) * pow(sqrt(max(0.0, 1.0 - th * th)), 26.0) * furGloss * lit * 0.9;
          outgoingLight += diffuseColor.rgb * pow(1.0 - abs(dot(normalize(vNormal), V)), 2.5) * furGloss * 0.7;
          #include <opaque_fragment>`);
    };
    return m;
  };
  skin.material = make(0);
  skin.frustumCulled = false;
  const shells = [];
  for (let i = 1; i <= layers; i++) {
    const s = new THREE.SkinnedMesh(skin.geometry, make(i));
    s.bind(skin.skeleton, skin.bindMatrix);
    s.position.copy(skin.position); s.quaternion.copy(skin.quaternion); s.scale.copy(skin.scale);
    s.renderOrder = i; s.frustumCulled = false; s.castShadow = false; s.receiveShadow = true;
    skin.parent.add(s);
    shells.push(s);
  }
  const setLayers = (n) => shells.forEach((s, i) => { s.visible = i < n; s.material.userData.t.value = (i + 1) / n; });
  setLayers(layers);
  return { setLayers, layers };
}
