// Wildbound site: live 3D views of the game's objects (modelled in Blender, see blender/make_models.py).
// One WebGL context draws every view: each [data-3d] element holds a 2D canvas, and the shared
// renderer draws the view and copies it in. Only views on screen are drawn.
import * as THREE from './vendor/three.module.js';
import { GLTFLoader } from './vendor/loaders/GLTFLoader.js';

const els = [...document.querySelectorAll('[data-3d]')];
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
const find = (root, name) => root.getObjectByName(name);
const ease = (a, b, k) => a + (b - a) * k;

// ---------------------------------------------------------------- the four views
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
    v.camera.position.set(8.2, 5.4, 11.2);
    v.target = new THREE.Vector3(0, -0.45, 0);
    v.fov = 34;
    v.update = (t) => {
      world.rotation.y = -0.35 + Math.sin(t * 0.12) * 0.22 + v.px * 0.5;
      flames.forEach((f, i) => {
        const n = Math.sin(t * (7 + i * 1.7) + i) * 0.5 + Math.sin(t * (13 + i) + i * 2) * 0.5;
        f.scale.set(1 + n * 0.08, 1 + n * 0.22 + (i === 0 ? 0.08 : 0), 1 + n * 0.08);
        f.rotation.y = t * (0.8 + i * 0.3);
      });
      glow.intensity = 26 + Math.sin(t * 11) * 4 + Math.sin(t * 23) * 3;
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
    lights(scene, { key: 0xfff0d8, keyI: 3.0, sky: 0xf3f6ea, ground: 0x3a3020, hemi: 1.1, rim: 0xd8ecff, rimI: 1.6, shadow: 3 });
    floor(scene, 3, 0.42);
    const bear = shadows(await model('bear'));
    const rig = new THREE.Group();
    rig.add(bear);
    scene.add(rig);
    // the bear is skinned: swing its bones about the bear's own axes
    bear.updateMatrixWorld(true);
    const bones = {};
    for (const n of ['Spine', 'Head', 'LegFL', 'LegFR', 'LegBL', 'LegBR']) {
      const b = find(bear, n);
      if (!b) continue;
      const inv = b.getWorldQuaternion(new THREE.Quaternion()).invert();
      bones[n] = { b, q0: b.quaternion.clone(), x: new THREE.Vector3(1, 0, 0).applyQuaternion(inv), y: new THREE.Vector3(0, 1, 0).applyQuaternion(inv), z: new THREE.Vector3(0, 0, 1).applyQuaternion(inv) };
    }
    const q = new THREE.Quaternion(), q2 = new THREE.Quaternion();
    const pose = (n, ax, a, ax2, a2) => {
      const o = bones[n];
      if (!o) return;
      o.b.quaternion.copy(o.q0).multiply(q.setFromAxisAngle(o[ax], a));
      if (ax2) o.b.quaternion.multiply(q2.setFromAxisAngle(o[ax2], a2));
    };
    let yaw = 0;
    v.camera.position.set(3.0, 1.45, 3.8);
    v.target = new THREE.Vector3(0, 0.6, -0.25);
    v.fov = 32;
    v.update = (t) => {
      const w = t * 3.2;
      pose('LegFL', 'x', Math.sin(w) * 0.32);
      pose('LegBR', 'x', Math.sin(w) * 0.3);
      pose('LegFR', 'x', Math.sin(w + Math.PI) * 0.32);
      pose('LegBL', 'x', Math.sin(w + Math.PI) * 0.3);
      pose('Spine', 'z', Math.sin(w) * 0.03);
      yaw = ease(yaw, v.px * 0.6, 0.08);
      pose('Head', 'y', yaw, 'x', Math.sin(w * 2) * 0.04 - v.py * 0.15);
      bear.position.y = Math.abs(Math.sin(w)) * 0.025;
      rig.rotation.y = 0.6 + Math.sin(t * 0.22) * 0.3;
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

  async fish(v) {
    const { scene } = v;
    lights(scene, { key: 0xfff4e0, keyI: 2.4, sky: 0xe6f3ff, ground: 0x24363c, rim: 0x9fe3ff, rimI: 1.4, shadow: 4 });
    const [rod, fish] = await Promise.all([model('rod'), model('fish')]);
    const rig = new THREE.Group();
    scene.add(rig);
    rod.position.set(-1.9, -1.55, 0);
    rod.rotation.z = -0.62;
    rig.add(shadows(rod));
    const tipLocal = new THREE.Vector3(0, 3.22, 0);
    fish.scale.setScalar(1.55);
    rig.add(shadows(fish));
    const tail = find(fish, 'Tail');
    const lineGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
    const line = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0xf4efe2 }));
    rig.add(line);
    const bobber = new THREE.Group();
    const bTop = new THREE.Mesh(new THREE.SphereGeometry(0.075, 10, 6, 0, 6.29, 0, 1.58), new THREE.MeshStandardMaterial({ color: 0xd8382a, roughness: 0.5, flatShading: true }));
    const bBot = new THREE.Mesh(new THREE.SphereGeometry(0.075, 10, 6, 0, 6.29, 1.56, 1.58), new THREE.MeshStandardMaterial({ color: 0xf2efe6, roughness: 0.5, flatShading: true }));
    bobber.add(bTop, bBot);
    rig.add(bobber);
    const tip = new THREE.Vector3(), mouth = new THREE.Vector3();
    v.camera.position.set(-0.2, 0.1, 6.6);
    v.target = new THREE.Vector3(-0.55, -0.3, 0);
    v.fov = 34;
    v.update = (t) => {
      rod.rotation.z = -0.62 + Math.sin(t * 1.6) * 0.03;
      rod.updateMatrixWorld();
      tip.copy(tipLocal).applyMatrix4(rod.matrix);
      const swing = Math.sin(t * 1.4) * 0.22 + v.px * 0.15, L = 1.25;
      mouth.set(tip.x + Math.sin(swing) * L, tip.y - Math.cos(swing) * L, tip.z);
      // the fish hangs head-up from the line, wriggling
      fish.rotation.set(-Math.PI / 2 + Math.sin(t * 3.1) * 0.08, Math.sin(t * 5.3) * 0.35, -swing);
      fish.position.copy(mouth);
      fish.updateMatrixWorld();
      const head = new THREE.Vector3(0, 0, 0.46 * 1.0).applyMatrix4(fish.matrix);
      fish.position.sub(head.sub(mouth));
      if (tail) tail.rotation.y = Math.sin(t * 9) * 0.5;
      const p = lineGeo.attributes.position;
      p.setXYZ(0, tip.x, tip.y, tip.z); p.setXYZ(1, mouth.x, mouth.y, mouth.z);
      p.needsUpdate = true;
      bobber.position.lerpVectors(tip, mouth, 0.42);
      rig.rotation.y = Math.sin(t * 0.3) * 0.25 + v.px * 0.4;
    };
  },
};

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
    const v = {
      el, kind, canvas, ctx: canvas.getContext('2d'), scene: new THREE.Scene(),
      camera: new THREE.PerspectiveCamera(34, 1, 0.1, 100), target: new THREE.Vector3(), fov: 34,
      w: 0, h: 0, on: false, ready: false, paused: reduce.matches, time: 0, px: 0, py: 0, tx: 0, ty: 0,
      update: () => {}, kick: () => frame(),
    };
    el.addEventListener('pointermove', (e) => {
      const r = el.getBoundingClientRect();
      v.tx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      v.ty = ((e.clientY - r.top) / r.height - 0.5) * 2;
      if (v.paused) frame();
    });
    el.addEventListener('pointerleave', () => { v.tx = v.ty = 0; });
    if (!reduce.matches) addPause(v);
    views.push(v);
    builders[kind](v).then(() => { v.ready = true; el.setAttribute('data-3d-ready', ''); size(); frame(); })
      .catch((err) => { console.warn('3d view failed', kind, err); el.setAttribute('data-3d-error', ''); });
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
      const w = Math.max(1, Math.round(v.el.clientWidth * DPR)), h = Math.max(1, Math.round(v.el.clientHeight * DPR));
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
      v.update(v.time, v.paused ? 0.016 : dt);
      try { draw(v); } catch (err) { glFailed = true; }
      if (glFailed) return fail();
      if (!v.paused || Math.abs(v.px - v.tx) > 0.002 || Math.abs(v.py - v.ty) > 0.002 || v.kind === 'chest') again = true;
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
  }, { rootMargin: '120px 0px' });
  views.forEach((v) => io.observe(v.el));
  new ResizeObserver(() => { size(); frame(); }).observe(document.documentElement);
  window.addEventListener('resize', () => { size(); frame(); });
  reduce.addEventListener('change', () => { views.forEach((v) => { v.paused = reduce.matches; }); frame(); });
  document.addEventListener('visibilitychange', () => { clock.getDelta(); frame(); });
}

if (renderer) start();
