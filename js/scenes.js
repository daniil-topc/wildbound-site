// Wildbound site: live 3D views of the game's objects (modelled in Blender, see blender/make_models.py and make_world.py).
// One WebGL context draws every view: each [data-3d] element holds a 2D canvas, and the shared
// renderer draws the view and copies it in. Only views on screen are drawn.
import * as THREE from './vendor/three.module.js';
import { GLTFLoader } from './vendor/loaders/GLTFLoader.js';
import { PLAN, PIECES } from './house-plan.js';
import { growFur } from './fur.js?v=3';

const els = [...document.querySelectorAll('[data-3d]')];
const wide = matchMedia('(min-width: 1024px)');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const DPR = Math.min(window.devicePixelRatio || 1, 1.75);
const loader = new GLTFLoader();
const cache = new Map();
const model = (name) => {
  if (!cache.has(name)) cache.set(name, loader.loadAsync(`models/${name}.glb`).then((g) => g.scene));
  return cache.get(name).then((s) => s.clone(true));
};

let renderer;
let glFailed = false;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: 'low-power' });
} catch (e) {
  renderer = null;
}
if (!renderer) {
  els.forEach((el) => el.setAttribute('data-3d-error', ''));
  noIcons();
} else {
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.setPixelRatio(1);
  renderer.setClearColor(0x000000, 0);
  // a shader that fails to compile shows the Blender stills instead of an empty ground
  renderer.debug.onShaderError = () => { glFailed = true; };
  renderer.domElement.addEventListener('webglcontextlost', () => { glFailed = true; });
}

function noIcons() { document.querySelectorAll('canvas[data-piece]').forEach((c) => c.setAttribute('data-empty', '')); }

// ---------------------------------------------------------------- shared helpers
function lights(scene, { key = 0xffe2b8, keyI = 2.6, sky = 0xfff1dc, ground = 0x3b2a18, hemi = 1.25, rim = 0x9cc4ff, rimI = 0.8, shadow = 6 } = {}) {
  scene.add(new THREE.HemisphereLight(sky, ground, hemi));
  const sun = new THREE.DirectionalLight(key, keyI);
  sun.position.set(-4, 8, 6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  const c = sun.shadow.camera;
  c.left = c.bottom = -shadow; c.right = c.top = shadow; c.near = 0.5; c.far = 30;
  sun.shadow.bias = -0.0015;
  sun.shadow.radius = 4;
  scene.add(sun);
  const back = new THREE.DirectionalLight(rim, rimI);
  back.position.set(5, 3, -6);
  scene.add(back);
}
function shadows(obj, cast = true, receive = true) {
  obj.traverse((o) => { if (o.isMesh) { o.castShadow = cast; o.receiveShadow = receive; } });
  return obj;
}
function floor(scene, r = 3, opacity = 0.32) {
  const m = new THREE.Mesh(new THREE.CircleGeometry(r, 40), new THREE.ShadowMaterial({ opacity }));
  m.rotation.x = -Math.PI / 2;
  m.receiveShadow = true;
  scene.add(m);
  return m;
}
const glassMats = [];
const find = (root, name) => root.getObjectByName(name);
const ease = (a, b, k) => a + (b - a) * k;

// a soft round dot: snow, dust, fog
function dot(inner = 1) {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const x = c.getContext('2d'), g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, `rgba(255,255,255,${inner})`); g.addColorStop(0.45, `rgba(255,255,255,${inner * 0.6})`); g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}
// falling streaks inside a round column of air: rain, or dust when it blows sideways
function streaks(n, { r = 4, h = 6, len = 0.35, color = 0xdcecff, opacity = 0.6, wind = 0 } = {}) {
  const pos = new Float32Array(n * 6), drops = [];
  for (let i = 0; i < n; i++) { const a = Math.random() * 6.28, d = Math.sqrt(Math.random()) * r; drops.push([Math.cos(a) * d, Math.random(), Math.sin(a) * d, 0.8 + Math.random() * 0.5]); }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mesh = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthWrite: false }));
  mesh.frustumCulled = false;
  mesh.userData.step = (t) => {
    drops.forEach(([x, y, z, s], i) => {
      let ax, ay, bx, by;
      if (wind) { ax = ((x / r + 1) / 2 + t * wind * s) % 1 * 2 * r - r; ay = 0.15 + y * y * h + Math.sin(t * 2 + i) * 0.08; bx = ax - len; by = ay; }
      else { ay = (1 - ((y + t * 1.5 * s) % 1)) * h; ax = x; bx = x + 0.03; by = ay + len; }
      pos.set([ax, ay, z, bx, by, z], i * 6);
    });
    geo.attributes.position.needsUpdate = true;
  };
  return mesh;
}
function flakes(n, { r = 4.2, h = 6, size = 0.13, color = 0xffffff } = {}) {
  const pos = new Float32Array(n * 3), f = [];
  for (let i = 0; i < n; i++) { const a = Math.random() * 6.28, d = Math.sqrt(Math.random()) * r; f.push([Math.cos(a) * d, Math.random(), Math.sin(a) * d, Math.random() * 6.28]); }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mesh = new THREE.Points(geo, new THREE.PointsMaterial({ color, size, map: dot(), transparent: true, depthWrite: false }));
  mesh.frustumCulled = false;
  mesh.userData.step = (t) => {
    f.forEach(([x, y, z, a], i) => pos.set([x + Math.sin(t * 0.9 + a) * 0.25, (1 - ((y + t * 0.13) % 1)) * h, z + Math.cos(t * 0.7 + a) * 0.25], i * 3));
    geo.attributes.position.needsUpdate = true;
  };
  return mesh;
}
const backOut = (k) => { const c = 1.4, x = Math.min(1, Math.max(0, k)) - 1; return 1 + (c + 1) * x * x * x + c * x * x; };

// ---------------------------------------------------------------- the views
const builders = {
  async camp(v) {
    const { scene } = v;
    lights(scene, { keyI: 1.6, hemi: 0.9, key: 0xffcf9a, shadow: 6 });
    const world = new THREE.Group();
    scene.add(world);
    const [island, fire, pine, pine2, pine3, axe] = await Promise.all([
      model('island'), model('campfire'), model('pine'), model('pine'), model('snowpine'), model('axe'),
    ]);
    world.add(shadows(island, false, true));
    fire.scale.setScalar(1.5); fire.position.set(0.2, 0, 0.6); world.add(shadows(fire));
    pine.scale.setScalar(1.5); pine.position.set(-2.3, 0, -1.4); pine.rotation.y = 0.4; world.add(shadows(pine));
    pine2.scale.setScalar(1.1); pine2.position.set(2.5, 0, -1.3); world.add(shadows(pine2));
    pine3.scale.setScalar(1.7); pine3.position.set(-0.6, 0, -2.9); pine3.rotation.y = 1.2; world.add(shadows(pine3));
    axe.scale.setScalar(1.6); axe.position.set(1.9, 0.02, 1.5); axe.rotation.set(0.3, -0.7, -0.42); world.add(shadows(axe));
    const glow = new THREE.PointLight(0xff8a3a, 30, 9, 1.6);
    glow.position.set(0.2, 1.1, 0.6);
    world.add(glow);
    // sparks rising from the fire
    const N = 36, pos = new Float32Array(N * 3), seeds = [];
    for (let i = 0; i < N; i++) seeds.push({ a: Math.random() * 6.28, r: Math.random() * 0.25, s: 0.6 + Math.random() * 0.8, o: Math.random() });
    const sparkGeo = new THREE.BufferGeometry();
    sparkGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const sparks = new THREE.Points(sparkGeo, new THREE.PointsMaterial({ color: 0xffb35c, size: 0.07, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }));
    sparks.position.copy(fire.position);
    world.add(sparks);
    const flames = [0, 1, 2, 3].map((i) => find(fire, 'Flame' + i)).filter(Boolean);
    // the gauges' buttons: a shower passes over, the fire flares up
    const rain = streaks(170, { r: 4, h: 5.5 });
    rain.visible = false;
    world.add(rain);
    let rainTo = -1, flare = 0, wet = 0;
    v.el.addEventListener('wb:rain', () => { rainTo = v.time + 3.2; v.kick(); });
    v.el.addEventListener('wb:fire', () => { rainTo = -1; flare = 1; v.kick(); });
    v.camera.position.set(8.7, 5.8, 11.9);
    v.target = new THREE.Vector3(0, -0.45, 0);
    v.fov = 34;
    v.update = (t) => {
      world.rotation.y = -0.35 + Math.sin(t * 0.12) * 0.22 + v.px * 0.5;
      wet = ease(wet, t < rainTo ? 1 : 0, 0.06); flare *= 0.985;
      rain.visible = wet > 0.02; rain.material.opacity = wet * 0.55;
      if (rain.visible) rain.userData.step(t);
      const size = (1 - wet * 0.55) * (1 + flare * 0.7);
      flames.forEach((f, i) => {
        const n = Math.sin(t * (7 + i * 1.7) + i) * 0.5 + Math.sin(t * (13 + i) + i * 2) * 0.5;
        f.scale.set((1 + n * 0.08) * size, (1 + n * 0.22 + (i === 0 ? 0.08 : 0)) * size, (1 + n * 0.08) * size);
        f.rotation.y = t * (0.8 + i * 0.3);
      });
      glow.intensity = (26 + Math.sin(t * 11) * 4 + Math.sin(t * 23) * 3) * size;
      for (let i = 0; i < N; i++) {
        const s = seeds[i], k = (t * 0.45 * s.s + s.o) % 1;
        pos[i * 3] = Math.cos(s.a + k * 3) * (s.r + k * 0.3);
        pos[i * 3 + 1] = 0.5 + k * 2.6;
        pos[i * 3 + 2] = Math.sin(s.a + k * 3) * (s.r + k * 0.3);
      }
      sparkGeo.attributes.position.needsUpdate = true;
      sparks.material.opacity = 0.85;
    };
  },

  async bear(v) {
    const { scene } = v;
    lights(scene, { key: 0xfff0d8, keyI: 3.0, sky: 0xf3f6ea, ground: 0x75664e, hemi: 1.6, rim: 0xd8ecff, rimI: 1.6, shadow: 3 });
    floor(scene, 3, 0.42);
    // loaded on its own: a cloned skinned mesh would still follow the first copy's bones
    const bear = shadows((await loader.loadAsync('models/bear.glb?v=5')).scene);
    const rig = new THREE.Group();
    rig.add(bear);
    scene.add(rig);
    bear.updateMatrixWorld(true);
    let skin;
    bear.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; if (o.geometry.attributes._len) skin = o; } });
    let layers = wide.matches ? 30 : 18;
    const fur = growFur(skin, { layers });

    // bones turn about the bear's own axes
    const bones = {};
    const at = (n) => find(bear, n).getWorldPosition(new THREE.Vector3());
    bear.traverse((b) => {
      if (!b.isBone) return;
      const inv = b.getWorldQuaternion(new THREE.Quaternion()).invert();
      bones[b.name] = { b, q0: b.quaternion.clone(), x: new THREE.Vector3(1, 0, 0).applyQuaternion(inv), y: new THREE.Vector3(0, 1, 0).applyQuaternion(inv), z: new THREE.Vector3(0, 0, 1).applyQuaternion(inv) };
    });
    const q = new THREE.Quaternion(), q2 = new THREE.Quaternion();
    const pose = (n, ax, a, ax2, a2) => {
      const o = bones[n];
      o.b.quaternion.copy(o.q0).multiply(q.setFromAxisAngle(o[ax], a));
      if (ax2) o.b.quaternion.multiply(q2.setFromAxisAngle(o[ax2], a2));
    };
    // a bear's walk: hind foot, then the front foot of the same side; the standing foot stays on the ground
    const legs = [['BL', 0], ['FL', 0.25], ['BR', 0.5], ['FR', 0.75]].map(([n, phase]) => {
      const h = at('Leg' + n), k = at('Shin' + n), a = at('Paw' + n);
      return { n, phase, h, a, foot: n[0] === 'F' ? 0.2 : 0.3, l1: Math.hypot(k.y - h.y, k.z - h.z), l2: Math.hypot(a.y - k.y, a.z - k.z),
        t1: Math.atan2(k.y - h.y, k.z - h.z), t2: Math.atan2(a.y - k.y, a.z - k.z), bend: n[0] === 'F' ? -1 : 1 };
    });
    const STEP = 0.16, STAND = 0.64;
    function step(leg, w, drop) {
      const p = (w + leg.phase) % 1;
      let z, lift = 0, tilt = 0;
      if (p < STAND) {
        const u = p / STAND;
        z = STEP * (1 - 2 * u);
        tilt = Math.max(0, (u - 0.78) / 0.22) ** 2 * 0.42;
      } else {
        const u = (p - STAND) / (1 - STAND), e = u * u * (3 - 2 * u);
        z = STEP * (2 * e - 1);
        tilt = 0.42 * (1 - u) ** 2 + Math.sin(Math.PI * u) * 0.22;
        lift = Math.sin(Math.PI * u) * 0.055;
      }
      lift += leg.foot * Math.sin(tilt);   // the heel rises, the toes stay on the ground
      const dy = leg.a.y + lift + drop - leg.h.y, dz = leg.a.z + z - leg.h.z;
      const d = Math.min(Math.hypot(dy, dz), (leg.l1 + leg.l2) * 0.998);
      const dir = Math.atan2(dy, dz);
      const c1 = Math.acos(Math.max(-1, Math.min(1, (leg.l1 ** 2 + d * d - leg.l2 ** 2) / (2 * leg.l1 * d))));
      const c2 = Math.acos(Math.max(-1, Math.min(1, (leg.l2 ** 2 + d * d - leg.l1 ** 2) / (2 * leg.l2 * d))));
      const a1 = leg.t1 - (dir + leg.bend * c1), a2 = leg.t2 - (dir - leg.bend * c2);
      const turn = (x) => Math.atan2(Math.sin(x), Math.cos(x));
      pose('Leg' + leg.n, 'x', turn(a1));
      pose('Shin' + leg.n, 'x', turn(a2 - a1));
      pose('Paw' + leg.n, 'x', turn(tilt - a2));
    }
    let yaw = 0, nod = 0, slow = 0, seen = 0, last = 0;
    v.camera.position.set(3.1, 1.35, 3.9);
    v.target = new THREE.Vector3(0, 0.66, 0.1);
    v.fov = wide.matches ? 34 : 23;
    v.update = (t) => {
      const w = t * 0.62, s = Math.PI * 2 * w;
      const drop = 0.022 + 0.010 * Math.cos(s * 2);
      bear.position.y = -drop;
      for (const l of legs) step(l, w, drop);
      pose('Spine', 'y', Math.sin(s) * 0.035, 'z', Math.sin(s + 1.2) * 0.025);
      yaw = ease(yaw, v.px * 0.55, 0.08);
      nod = ease(nod, v.py * 0.14, 0.08);
      pose('Neck', 'y', yaw * 0.45, 'x', Math.sin(s * 2 + 0.6) * 0.03 + 0.05 + nod * 0.5);
      pose('Head', 'y', yaw * 0.55 - Math.sin(s) * 0.03, 'x', Math.sin(s * 2) * 0.025 + nod);
      rig.rotation.y = 0.28 + Math.sin(t * 0.22 + 0.4) * 0.34 + v.spin;
      // a slow graphics card gets fewer fur layers
      const now = performance.now(), gap = now - last;
      last = now;
      if (!v.paused && gap < 250 && ++seen > 30) {   // longer gaps are a hidden tab, not a slow card
        slow = seen === 31 ? gap : ease(slow, gap, 0.04);
        if (seen > 110 && slow > 36 && layers > 12) { layers = layers > 20 ? 20 : 12; fur.setLayers(layers); seen = 0; }
      }
    };
  },

  async chest(v) {
    const { scene, el } = v;
    lights(scene, { key: 0xffe6c4, keyI: 2.6, shadow: 2.5 });
    floor(scene, 2, 0.4);
    const chest = shadows(await model('chest'));
    scene.add(chest);
    const lid = find(chest, 'Lid');
    const loot = find(chest, 'Loot');
    if (loot) loot.traverse((o) => { if (o.isMesh) { o.material = o.material.clone(); o.material.emissive = new THREE.Color(0xffb347); o.material.emissiveIntensity = 0; } });
    const inner = new THREE.PointLight(0xffc266, 0, 3, 1.5);
    inner.position.set(0, 0.75, 0);
    scene.add(inner);
    // coins that pop out when the chest opens
    const coinGeo = new THREE.CylinderGeometry(0.07, 0.07, 0.02, 10);
    const coinMat = new THREE.MeshStandardMaterial({ color: 0xe2ac40, metalness: 0.9, roughness: 0.3, emissive: 0x7a4a00, emissiveIntensity: 0.4 });
    const coins = Array.from({ length: 9 }, (_, i) => {
      const c = new THREE.Mesh(coinGeo, coinMat);
      c.userData = { a: (i / 9) * 6.28 + Math.random() * 0.4, v: 0.9 + Math.random() * 0.5, spin: 4 + Math.random() * 6 };
      c.visible = false; c.castShadow = true;
      scene.add(c);
      return c;
    });
    let open = 0, openAt = -10, isOpen = false, hover = false;
    const toggle = () => {
      isOpen = !isOpen;
      el.setAttribute('aria-pressed', String(isOpen));
      el.setAttribute('aria-label', isOpen ? 'Открытый сундук, внутри золото. Нажми, чтобы закрыть крышку' : 'Деревянный сундук с железными полосами. Нажми, чтобы открыть крышку');
      if (isOpen) openAt = v.time;
      v.kick();
    };
    el.addEventListener('click', toggle);
    el.addEventListener('pointerenter', () => { hover = true; v.kick(); });
    el.addEventListener('pointerleave', () => { hover = false; v.kick(); });
    v.camera.position.set(2.3, 1.75, 2.7);
    v.target = new THREE.Vector3(0, 0.42, 0);
    v.fov = 34;
    v.update = (t, dt) => {
      const want = isOpen ? 1 : hover ? 0.12 + Math.max(0, Math.sin(t * 6)) * 0.05 : 0;
      open = ease(open, want, 1 - Math.pow(0.0015, dt));
      if (lid) lid.rotation.x = -open * 1.9;
      inner.intensity = open * 9;
      if (loot) loot.traverse((o) => { if (o.isMesh) o.material.emissiveIntensity = open * 0.8; });
      const k = t - openAt;
      coins.forEach((c) => {
        const u = c.userData, live = isOpen && k < 1.6;
        c.visible = live;
        if (live) {
          c.position.set(Math.cos(u.a) * k * 0.45, 0.6 + u.v * 2.2 * k - 4.9 * k * k * 0.55, Math.sin(u.a) * k * 0.45);
          c.rotation.set(t * u.spin, t * u.spin * 0.7, 0);
          if (c.position.y < 0.02) c.visible = false;
        }
      });
      chest.rotation.y = -0.15 + Math.sin(t * 0.35) * 0.12 + v.px * 0.5;
    };
  },

  async axe(v) {
    const { scene } = v;
    lights(scene, { key: 0xffe8c8, keyI: 2.7, shadow: 2.5 });
    floor(scene, 2.2, 0.4);
    const [stump, axe] = await Promise.all([model('stump'), model('axe')]);
    const rig = new THREE.Group();
    scene.add(rig);
    rig.add(shadows(stump));
    // the axe is struck into the stump: head in the wood, the handle rising up and back
    axe.scale.setScalar(1.3);
    axe.rotation.z = Math.PI + 0.6435;
    axe.position.set(-0.61, 1.8, 0);
    rig.add(shadows(axe));
    v.camera.position.set(2.5, 1.9, 3.1);
    v.target = new THREE.Vector3(-0.1, 0.78, 0);
    v.fov = 34;
    v.update = (t) => {
      rig.rotation.y = 0.5 + Math.sin(t * 0.3) * 0.5 + v.px * 0.5;
      axe.rotation.x = Math.sin(t * 2.2) * Math.exp(-((t % 6) * 1.2)) * 0.06;
    };
  },

  // fishing: the page's button drives data-fish = caught | wait | bite | lost
  async fish(v) {
    const { scene, el } = v;
    lights(scene, { key: 0xfff4e0, keyI: 2.4, sky: 0xe6f3ff, ground: 0x24363c, rim: 0x9fe3ff, rimI: 1.4, shadow: 4 });
    const [rod, fish] = await Promise.all([model('rod'), model('fish')]);
    const rig = new THREE.Group();
    scene.add(rig);
    const WY = -1.35;
    // the lake: a faceted sheet that fades out at its rim
    const fade = document.createElement('canvas'); fade.width = fade.height = 256;
    const fx = fade.getContext('2d'), fg = fx.createRadialGradient(128, 128, 20, 128, 128, 128);
    fg.addColorStop(0, '#fff'); fg.addColorStop(0.45, '#bbb'); fg.addColorStop(1, '#000');
    fx.fillStyle = fg; fx.fillRect(0, 0, 256, 256);
    const lakeGeo = new THREE.PlaneGeometry(26, 26, 40, 40); lakeGeo.rotateX(-Math.PI / 2);
    const lake = new THREE.Mesh(lakeGeo, new THREE.MeshStandardMaterial({ color: 0x1c6172, roughness: 0.24, metalness: 0.15, flatShading: true, transparent: true, alphaMap: new THREE.CanvasTexture(fade), depthWrite: false }));
    lake.position.y = WY;
    lake.receiveShadow = true;
    scene.add(lake);
    const lp = lakeGeo.attributes.position, base = lp.array.slice();
    rod.scale.setScalar(1.15);
    rod.position.set(2.5, -1.7, 1.2);
    rig.add(shadows(rod));
    const tipLocal = new THREE.Vector3(0, 3.22, 0);
    fish.scale.setScalar(1.25);
    rig.add(shadows(fish));
    const tail = find(fish, 'Tail');
    const N = 14, lineGeo = new THREE.BufferGeometry();
    lineGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 3), 3));
    const line = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0xf4efe2 }));
    line.frustumCulled = false;
    rig.add(line);
    const bobber = new THREE.Group();
    const cap = (color, from) => new THREE.Mesh(new THREE.SphereGeometry(0.1, 12, 7, 0, 6.29, from, 1.58), new THREE.MeshStandardMaterial({ color, roughness: 0.5, flatShading: true }));
    bobber.add(cap(0xe0402c, 0), cap(0xf2efe6, 1.56));
    rig.add(bobber);
    const rings = [0, 1, 2].map(() => {
      const m = new THREE.Mesh(new THREE.RingGeometry(0.93, 1, 40), new THREE.MeshBasicMaterial({ color: 0xd8f4fa, transparent: true, opacity: 0, depthWrite: false, depthTest: false, side: THREE.DoubleSide }));
      m.rotation.x = -Math.PI / 2; scene.add(m); return m;
    });
    const spray = flakes(26, { r: 0.3, size: 0.09, color: 0xe4f8fc });
    scene.add(spray);
    const sprayPos = spray.geometry.attributes.position, sprayV = Array.from({ length: 26 }, () => [(Math.random() - 0.5) * 2.4, 1.6 + Math.random() * 2.2, (Math.random() - 0.5) * 2.4]);
    const spot = new THREE.Vector3(-0.95, WY + 0.05, -0.5);
    const tip = new THREE.Vector3(), end = new THREE.Vector3(), hang = new THREE.Vector3(), head = new THREE.Vector3();
    const q = new THREE.Quaternion(), X = new THREE.Vector3(1, 0, 0), Z = new THREE.Vector3(0, 0, 1);
    let state = el.dataset.fish || 'caught', at = -10, bend = 0;
    new MutationObserver(() => { if (el.dataset.fish !== state) { state = el.dataset.fish; at = v.time; v.kick(); } }).observe(el, { attributes: true, attributeFilter: ['data-fish'] });
    v.camera.position.set(0.1, 0.55, 7.4);
    v.target = new THREE.Vector3(0.1, -0.1, 0);
    v.fov = 34;
    v.update = (t) => {
      const k = v.paused ? 9 : t - at, inWater = state === 'wait' || state === 'bite';
      for (let i = 0; i < lp.count; i++) {
        const x = base[i * 3], z = base[i * 3 + 2];
        lp.array[i * 3 + 1] = Math.sin(x * 1.3 + t * 1.1) * 0.075 + Math.sin(z * 1.7 - t * 0.9 + x * 0.6) * 0.075;
      }
      lp.needsUpdate = true;
      bend = ease(bend, state === 'bite' ? 0.16 + Math.sin(t * 26) * 0.025 : inWater ? 0 : 0.05, 0.12);
      // the cast: the rod whips back and forward
      const whip = state === 'wait' && k < 0.6 ? Math.sin((k / 0.6) * Math.PI) * -0.55 : 0;
      rod.rotation.z = 0.62 + bend + whip + Math.sin(t * 1.6) * 0.015;
      rod.updateMatrixWorld();
      tip.copy(tipLocal).applyMatrix4(rod.matrix);
      const swing = Math.sin(t * 1.4) * 0.2 + v.px * 0.12, L = 1.15;
      hang.set(tip.x + Math.sin(swing) * L, tip.y - Math.cos(swing) * L, tip.z);
      const fly = Math.min(1, k / 0.75), e = 1 - (1 - fly) * (1 - fly);
      if (inWater) {
        const fl = Math.min(1, Math.max(0, (k - 0.25) / 0.6));
        end.lerpVectors(hang, spot, state === 'bite' ? 1 : fl);
        end.y += Math.sin((state === 'bite' ? 1 : fl) * Math.PI) * 1.1;
        if (state === 'bite') end.y += -0.16 + Math.sin(t * 17) * 0.07; else if (fl === 1) end.y += Math.sin(t * 2.2) * 0.03;
      } else {
        end.lerpVectors(spot, hang, e);
        end.y += Math.sin(fly * Math.PI) * 0.9;
      }
      fish.visible = state === 'caught';
      if (fish.visible) {
        // roll it side-on, stand it head-up, then swing it with the line
        fish.quaternion.setFromAxisAngle(Z, swing).multiply(q.setFromAxisAngle(X, -Math.PI / 2 + Math.sin(t * 3.1) * 0.08)).multiply(q.setFromAxisAngle(Z, 1.35 + Math.sin(t * 1.1) * 0.35 + (1 - e) * 6));
        fish.position.copy(end);
        fish.updateMatrixWorld();
        fish.position.sub(head.set(0, 0, 0.46).applyMatrix4(fish.matrix).sub(end));
        if (tail) tail.rotation.y = Math.sin(t * 9) * 0.5;
      }
      const sag = inWater && k > 0.8 && state !== 'bite' ? 0.35 : 0, p = lineGeo.attributes.position;
      for (let i = 0; i < N; i++) {
        const u = i / (N - 1);
        p.setXYZ(i, tip.x + (end.x - tip.x) * u, tip.y + (end.y - tip.y) * u - Math.sin(u * Math.PI) * sag, tip.z + (end.z - tip.z) * u);
      }
      p.needsUpdate = true;
      if (inWater) bobber.position.copy(end); else bobber.position.lerpVectors(tip, end, state === 'caught' ? 0.45 : 0.98);
      rings.forEach((m, i) => {
        const q = (t * (state === 'bite' ? 1.5 : 0.45) + i / 3) % 1;
        m.position.set(spot.x, WY + 0.09, spot.z);
        m.scale.setScalar(0.12 + q * (state === 'bite' ? 1.5 : 0.8));
        m.material.opacity = state === 'bite' || (inWater && k > 0.85) ? (1 - q) * (state === 'bite' ? 0.8 : 0.4) : 0;
      });
      // the splash when the line leaves the water
      const s = state === 'caught' || state === 'lost' ? k : 9;
      spray.visible = s < 0.9;
      if (spray.visible) {
        sprayV.forEach(([x, y, z], i) => sprayPos.setXYZ(i, spot.x + x * s * 0.7, WY + y * s - 4.6 * s * s * 0.6, spot.z + z * s * 0.7));
        sprayPos.needsUpdate = true;
        spray.material.opacity = 1 - s / 0.9;
      }
    };
  },

  // the four biomes: one island at a time, each under its own weather
  async world(v) {
    const { scene, el } = v;
    lights(scene, { key: 0xfff0d6, keyI: 2.5, sky: 0xf4f8ff, ground: 0x6d6252, hemi: 1.0, rim: 0xffffff, rimI: 0.6, shadow: 6 });
    const names = ['forest', 'snow', 'desert', 'mountain'];
    const world = new THREE.Group();
    scene.add(world);
    const isles = {};
    const add = async (n) => { const g = new THREE.Group(); g.add(shadows(await model('biome-' + n))); g.visible = false; world.add(g); isles[n] = { g, k: 0 }; v.kick(); };
    const fogTex = dot(0.8);
    const puffs = Array.from({ length: 9 }, (_, i) => {
      const m = new THREE.Sprite(new THREE.SpriteMaterial({ map: fogTex, transparent: true, opacity: 0, depthWrite: false, color: 0xf4f7fb }));
      m.scale.set(3.4 + (i % 3), 1.3 + (i % 2) * 0.5, 1); m.userData = { a: (i / 9) * 6.28, y: 0.5 + (i % 4) * 0.55, r: 2.2 + (i % 3) * 0.8 };
      const g = new THREE.Group(); g.add(m); return g;
    });
    const fog = new THREE.Group(); fog.add(...puffs); fog.userData.step = (t) => puffs.forEach((g) => { const m = g.children[0], u = m.userData, a = u.a + t * 0.09; m.position.set(Math.cos(a) * u.r, u.y, Math.sin(a) * u.r); });
    const weather = {
      forest: streaks(240, { r: 4, h: 6.2, len: 0.32, color: 0x5d86a8, opacity: 0.55 }),
      snow: flakes(320, { h: 6, size: 0.19 }),
      desert: streaks(150, { r: 4.6, h: 2.6, len: 0.55, color: 0xb98a4c, opacity: 0.6, wind: 0.16 }),
      mountain: fog,
    };
    for (const n of names) { weather[n].visible = false; world.add(weather[n]); }
    let now = el.dataset.biome || 'forest';
    await add(now);
    Promise.all(names.filter((n) => n !== now).map(add)).catch((e) => console.warn('biome', e));
    isles[now].k = 1;
    new MutationObserver(() => { now = el.dataset.biome; v.kick(); }).observe(el, { attributes: true, attributeFilter: ['data-biome'] });
    v.camera.position.set(0, 6.3, 15);
    v.target = new THREE.Vector3(0, 0.75, 0);
    v.fov = 34;
    v.busy = () => names.some((n) => isles[n] && Math.abs(isles[n].k - (n === now ? 1 : 0)) > 0.001);
    v.update = (t, dt) => {
      let leaving = false;
      for (const n of names) if (n !== now && isles[n]?.k > 0) { isles[n].k = v.reduced ? 0 : Math.max(0, isles[n].k - dt * 4.5); leaving = leaving || isles[n].k > 0; }
      if (!leaving && isles[now]) isles[now].k = v.reduced ? 1 : Math.min(1, isles[now].k + dt * 1.7);
      for (const n of names) {
        const o = isles[n];
        if (!o) continue;
        const live = n === now, e = live ? backOut(o.k) : o.k * o.k;
        o.g.visible = o.k > 0.001;
        o.g.scale.setScalar(Math.max(0.001, e));
        o.g.position.y = (1 - e) * -2.4;
        o.g.rotation.y = live ? (1 - o.k) * -1.6 : 0;
        const w = weather[n];
        w.visible = live && o.k > 0.55;
        if (w.visible) { w.userData.step(t); if (n === 'mountain') puffs.forEach((g) => { g.children[0].material.opacity = 0.62; }); }
      }
      world.rotation.y = -0.25 + Math.sin(t * 0.16) * 0.22 + v.px * 0.25 + v.spin;
      world.position.y = Math.sin(t * 0.8) * 0.05;
    };
  },

  // the base: the page keeps the set of placed pieces (js/play.js), this view drops them in
  async build(v) {
    const { scene, el } = v;
    lights(scene, { key: 0xffdcae, keyI: 2.7, sky: 0xdcefff, ground: 0x3f3524, hemi: 0.85, rim: 0x9cc4ff, rimI: 1.0, shadow: 6 });
    const [house, chest, island, p1, p2, p3, fire] = await Promise.all([model('house'), model('chest'), model('lot'), model('pine'), model('pine'), model('pine'), model('campfire')]);
    const world = new THREE.Group();
    scene.add(world);
    const S = 0.2;
    island.scale.set(1.2, 1, 1.2); world.add(shadows(island, false, true));
    [[p1, -3.6, -2.2, 1.35], [p2, 3.7, -2.0, 1.55], [p3, -0.6, -4.0, 1.3]].forEach(([p, x, z, s]) => { p.position.set(x, 0, z); p.scale.setScalar(s); world.add(shadows(p)); });
    fire.position.set(-2.4, 0, 3.3); fire.scale.setScalar(0.8); world.add(shadows(fire));
    const flames = [0, 1, 2, 3].map((i) => find(fire, 'Flame' + i)).filter(Boolean);
    const glow = new THREE.PointLight(0xff8a3a, 9, 5, 1.6); glow.position.set(-2.4, 0.8, 3.3); world.add(glow);
    const lamp = new THREE.PointLight(0xffb765, 0, 5, 1.4); lamp.position.set(0, 1.1, 0); world.add(lamp);
    const lot = new THREE.Group(); lot.scale.setScalar(S); lot.position.y = S; world.add(lot);
    const src = { Chest: chest };
    for (const k of Object.keys(PIECES)) if (k !== 'Chest') { src[k] = find(house, k); src[k].removeFromParent(); src[k].position.set(0, 0, 0); }
    chest.scale.setScalar(2.9);
    src.Window.traverse((o) => { if (o.isMesh && /Glass/.test(o.name)) { o.material = o.material.clone(); o.material.transparent = true; o.material.opacity = 0.45; o.material.emissive = new THREE.Color(0xffb35c); o.material.emissiveIntensity = 0; glassMats.push(o.material); } });
    const ghostMat = new THREE.MeshBasicMaterial({ color: 0x7dffa0, transparent: true, opacity: 0.34, depthWrite: false });
    const put = (kind, p) => { const o = src[kind].clone(true); o.position.set(p.x, p.y, p.z); o.rotation.y = (p.r * Math.PI) / 2; return o; };
    const items = PLAN.map((p) => { const o = shadows(put(p.kind, p)); o.visible = false; lot.add(o); return { p, o, k: 0, on: false, at: 0 }; });
    const leaf = find(items.find((i) => i.p.kind === 'Door').o, 'Leaf');
    let ghost = null, open = 0, wantOpen = 0, full = 0;
    const sync = (first) => {
      const placed = el.wbPlaced || new Set();
      for (const it of items) { const on = placed.has(it.p.i); if (on !== it.on) { it.on = on; if (first || v.reduced) it.k = on ? 1 : 0; } }
      full = placed.size === PLAN.length ? 1 : 0;
      v.kick();
    };
    el.addEventListener('wb:build', () => sync(false));
    el.addEventListener('wb:door', (e) => { wantOpen = e.detail ? 1 : 0; v.kick(); });
    el.addEventListener('wb:ghost', (e) => {
      if (ghost) { lot.remove(ghost); ghost = null; }
      if (e.detail) { ghost = put(e.detail.kind, e.detail); ghost.traverse((o) => { if (o.isMesh) { o.material = ghostMat; o.castShadow = false; } }); lot.add(ghost); }
      v.kick();
    });
    sync(true);
    icons(src);
    v.camera.position.set(8.6, 7.7, 15.2);
    v.target = new THREE.Vector3(0, 0.6, 0.1);
    v.fov = 33;
    v.busy = () => items.some((i) => Math.abs(i.k - (i.on ? 1 : 0)) > 0.001) || Math.abs(open - wantOpen) > 0.005;
    v.update = (t, dt) => {
      for (const it of items) {
        it.k = it.on ? Math.min(1, it.k + dt * 2.6) : Math.max(0, it.k - dt * 5);
        it.o.visible = it.k > 0.001;
        const e = it.on ? backOut(it.k) : it.k;
        it.o.position.y = it.p.y + (1 - e) * (it.on ? 9 : 3);
        it.o.scale.setScalar((it.p.kind === 'Chest' ? 2.9 : 1) * (0.55 + 0.45 * Math.min(1, it.k * 1.6)));
      }
      open = ease(open, wantOpen, 1 - Math.pow(0.004, dt));
      if (leaf) leaf.rotation.y = -open * 1.75;
      lamp.intensity = ease(lamp.intensity, full ? 13 : 0, 0.06);
      glassMats.forEach((m) => { m.emissiveIntensity = lamp.intensity * 0.05; });
      flames.forEach((f, i) => { const n = Math.sin(t * (7 + i * 1.7) + i) * 0.6; f.scale.set(1 + n * 0.08, 1 + n * 0.22, 1 + n * 0.08); });
      glow.intensity = 9 + Math.sin(t * 11) * 1.4;
      if (ghost) ghostMat.opacity = 0.3 + Math.sin(t * 5) * 0.08;
      world.rotation.y = -0.12 + Math.sin(t * 0.2) * 0.2 + v.px * 0.3 + v.spin;
    };
  },
};

// the build bar's pictures: each piece drawn once into its button, like the game's own panel
function icons(src) {
  const scene = new THREE.Scene();
  lights(scene, { keyI: 2.8, hemi: 1.6, shadow: 8 });
  const cam = new THREE.PerspectiveCamera(26, 1, 0.1, 200), box = new THREE.Box3(), c = new THREE.Vector3(), z = new THREE.Vector3(), px = 144;
  const full = renderer.getSize(new THREE.Vector2());
  if (full.x < px || full.y < px) renderer.setSize(Math.max(full.x, px), Math.max(full.y, px), false);
  renderer.getSize(full);
  for (const cv of document.querySelectorAll('canvas[data-piece]')) {
    const o = src[cv.dataset.piece].clone(true);
    o.position.set(0, 0, 0); o.visible = true;
    scene.add(o);
    box.setFromObject(o).getCenter(c); const r = box.getSize(z).length() / 2;
    cam.position.set(c.x + r * 1.5, c.y + r * 1.4, c.z + r * 3.1 * (cv.dataset.piece === 'Roof' ? -1 : 1)); cam.lookAt(c);
    cv.width = cv.height = px;
    renderer.setViewport(0, 0, px, px); renderer.setScissor(0, 0, px, px); renderer.setScissorTest(true);
    renderer.clear(); renderer.render(scene, cam);
    cv.getContext('2d').drawImage(renderer.domElement, 0, full.y - px, px, px, 0, 0, px, px);
    scene.remove(o);
  }
}

// ---------------------------------------------------------------- views, sizing and the loop
function start() {
  const views = [];
  const clock = new THREE.Clock();
  let raf = 0;

  for (const el of els) {
    const kind = el.dataset['3d'];
    if (!builders[kind]) continue;
    const canvas = document.createElement('canvas');
    canvas.className = 'view3d__canvas';
    canvas.setAttribute('aria-hidden', 'true');
    el.prepend(canvas);
    const stage = el.classList.contains('scene3d');
    const v = {
      el, kind, canvas, stage, ctx: canvas.getContext('2d'), scene: new THREE.Scene(),
      camera: new THREE.PerspectiveCamera(34, 1, 0.1, 100), target: new THREE.Vector3(), fov: 34,
      w: 0, h: 0, on: false, ready: false, asked: false, paused: reduce.matches, reduced: reduce.matches, time: 0,
      px: 0, py: 0, tx: 0, ty: 0, spin: 0, spinTo: 0,
      update: () => {}, kick: () => frame(), busy: () => false,
    };
    // a stage lies behind its section's words, so the pointer is read from the whole section
    const zone = stage ? el.closest('section') : el;
    let drag = null;
    zone.addEventListener('pointermove', (e) => {
      const r = el.getBoundingClientRect();
      if (drag !== null) { v.spinTo += (e.clientX - drag) * 0.008; drag = e.clientX; frame(); return; }
      if (e.pointerType === 'touch') return;
      v.tx = Math.max(-1, Math.min(1, ((e.clientX - r.left) / r.width - 0.5) * 2));
      v.ty = Math.max(-1, Math.min(1, ((e.clientY - r.top) / r.height - 0.5) * 2));
      if (v.paused) frame();
    });
    zone.addEventListener('pointerleave', () => { v.tx = v.ty = 0; drag = null; });
    if (stage && kind !== 'fish') {
      el.classList.add('is-turnable');
      el.addEventListener('pointerdown', (e) => { if (e.target.closest('button')) return; drag = e.clientX; el.classList.add('is-held'); });
      for (const n of ['pointerup', 'pointercancel']) window.addEventListener(n, () => { drag = null; el.classList.remove('is-held'); });
    }
    if (!reduce.matches) addPause(v);
    views.push(v);
  }
  // models load when their view comes near
  function build(v) {
    v.asked = true;
    builders[v.kind](v).then(() => { v.ready = true; v.el.setAttribute('data-3d-ready', ''); size(); frame(); })
      .catch((err) => { console.warn('3d view failed', v.kind, err); v.el.setAttribute('data-3d-error', ''); });
  }

  function addPause(v) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'loop-pause';
    const draw = () => {
      b.setAttribute('aria-label', v.paused ? 'Запустить анимацию' : 'Остановить анимацию');
      b.innerHTML = v.paused
        ? '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3.5v9l7-4.5z"/></svg>'
        : '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 3h2.5v10H4.5zM9 3h2.5v10H9z"/></svg>';
    };
    draw();
    b.addEventListener('click', (e) => { e.stopPropagation(); v.paused = !v.paused; draw(); frame(); });
    v.el.append(b);
  }

  function size() {
    let mw = 1, mh = 1;
    for (const v of views) {
      let d = v.stage && wide.matches ? Math.min(DPR, 1.35) : DPR;
      if (v.kind === 'bear') d = Math.max(d, wide.matches ? 1.35 : 1.75);   // fine fur needs more pixels
      const w = Math.max(1, Math.round(v.el.clientWidth * d)), h = Math.max(1, Math.round(v.el.clientHeight * d));
      if (w !== v.w || h !== v.h) { v.w = w; v.h = h; v.canvas.width = w; v.canvas.height = h; }
      mw = Math.max(mw, w); mh = Math.max(mh, h);
    }
    const cur = renderer.getSize(new THREE.Vector2());
    if (cur.x < mw || cur.y < mh) renderer.setSize(Math.max(cur.x, mw), Math.max(cur.y, mh), false);
  }

  function draw(v) {
    const { w, h } = v;
    if (!w || !h) return;
    const full = renderer.getSize(new THREE.Vector2());
    v.camera.aspect = w / h;
    // keep the subject whole on narrow, tall frames
    v.camera.fov = v.fov * Math.max(1, 1.15 / v.camera.aspect);
    v.camera.lookAt(v.target);
    // on a wide screen the words stand on the left, the subject on the right
    if (v.stage && wide.matches) v.camera.setViewOffset(w, h, -w * 0.21, h * (v.kind === 'build' ? 0.075 : 0), w, h); else v.camera.clearViewOffset();
    v.camera.updateProjectionMatrix();
    renderer.setViewport(0, 0, w, h);
    renderer.setScissor(0, 0, w, h);
    renderer.setScissorTest(true);
    renderer.clear();
    renderer.render(v.scene, v.camera);
    v.ctx.clearRect(0, 0, w, h);
    v.ctx.drawImage(renderer.domElement, 0, full.y - h, w, h, 0, 0, w, h);
  }

  function fail() {
    noIcons();
    for (const v of views) { v.el.setAttribute('data-3d-error', ''); v.canvas.remove(); v.el.querySelector('.loop-pause')?.remove(); }
    views.length = 0;
  }

  function tick() {
    raf = 0;
    if (glFailed) return fail();
    const dt = Math.min(clock.getDelta(), 0.05);
    let again = false;
    for (const v of views) {
      if (!v.ready || !v.on) continue;
      if (!v.paused) v.time += dt;
      v.px = ease(v.px, v.tx, 0.08); v.py = ease(v.py, v.ty, 0.08);
      v.spin = ease(v.spin, v.spinTo, 0.14);
      v.update(v.time, v.paused ? 0.016 : dt);
      try { draw(v); } catch (err) { glFailed = true; }
      if (glFailed) return fail();
      if (!v.paused || Math.abs(v.px - v.tx) > 0.002 || Math.abs(v.py - v.ty) > 0.002 || Math.abs(v.spin - v.spinTo) > 0.002 || v.kind === 'chest' || v.busy()) again = true;
    }
    if (again) frame();
  }
  function frame() { if (!raf) raf = requestAnimationFrame(tick); }

  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      const v = views.find((x) => x.el === e.target);
      if (v) v.on = e.isIntersecting;
    }
    clock.getDelta();
    frame();
  }, { rootMargin: '60px 0px' });
  const near = new IntersectionObserver((entries) => {
    for (const e of entries) {
      const v = views.find((x) => x.el === e.target);
      if (v && e.isIntersecting && !v.asked) { build(v); near.unobserve(e.target); }
    }
  }, { rootMargin: '1100px 0px' });
  views.forEach((v) => { io.observe(v.el); near.observe(v.el); });
  new ResizeObserver(() => { size(); frame(); }).observe(document.documentElement);
  window.addEventListener('resize', () => { size(); frame(); });
  reduce.addEventListener('change', () => { views.forEach((v) => { v.paused = v.reduced = reduce.matches; }); frame(); });
  document.addEventListener('visibilitychange', () => { clock.getDelta(); frame(); });
}

if (renderer) start();
