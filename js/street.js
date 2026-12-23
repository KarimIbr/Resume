// 3D Antwerp street, modelled and lit in Blender (blender/street.py). Buildings and vehicles open projects;
// the theme toggle fades between the day and night light that Blender baked into the textures.
// <div data-street="street"> shows the whole street, <div data-street="shops"> only the three demo shops.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const PLACES = {
  unloyal: { en: 'Unloyal Journey', nl: 'Unloyal Journey', href: '/projects/#unloyal' },
  egypt: { en: 'Egypt Day Tours', nl: 'Egypt Day Tours', href: '/projects/#egypt' },
  gatam: { en: 'GATAM teaching platform', nl: 'GATAM leerplatform', href: '/projects/#gatam' },
  analyzer: { en: 'AP skills analyzer', nl: 'AP skills analyzer', href: '/projects/#analyzer' },
  steelduxx: { en: 'Steelduxx customer portal', nl: 'Steelduxx klantenportaal', href: '/projects/#steelduxx' },
  tennis: { en: 'Tennis match finder', nl: 'Tennis match finder', href: '/projects/#tennis' },
  racing: { en: 'VR racing game', nl: 'VR-racegame', href: '/projects/#racing' },
  plane: { en: 'Flight delays and weather', nl: 'Vluchtvertragingen en weer', href: '/projects/#flights' },
  bakery: { en: 'Demo: Bakkerij Korenbloem', nl: 'Demo: Bakkerij Korenbloem', href: '/demos/bakkerij-korenbloem/' },
  cafe: { en: 'Demo: Café De Gulden Tap', nl: 'Demo: Café De Gulden Tap', href: '/demos/cafe-de-gulden-tap/' },
  salon: { en: 'Demo: Kapsalon Lena', nl: 'Demo: Kapsalon Lena', href: '/demos/kapsalon-lena/' }
};
// Moving parts that belong to a place
const PART_OF = { car1: 'racing', car2: 'racing', player1: 'tennis', player2: 'tennis', ball: 'tennis', crane: 'steelduxx' };
const HOUSES = ['unloyal', 'gatam', 'analyzer', 'bakery', 'cafe', 'salon'];
const VIEWS = {
  street: { radius: 13.6, height: 12.4, middle: 3.4, rest: -0.24, shift: -0.4 },
  shops: { radius: 5.1, height: 6.6, middle: 1.9, rest: -0.3, shift: 0 }
};

const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const isNight = () => document.documentElement.classList.contains('dark-mode');

const shader = {
  vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform sampler2D day; uniform sampler2D night; uniform float dark; uniform float gain; varying vec2 vUv;
    void main() {
      gl_FragColor = vec4(mix(texture2D(day, vUv).rgb, texture2D(night, vUv).rgb, dark) * gain, 1.0);
      #include <colorspace_fragment>
    }`
};

function blobShadow(parent, w, d) {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const fade = g.createRadialGradient(32, 32, 8, 32, 32, 32);
  fade.addColorStop(0, 'rgba(10,20,30,.5)');
  fade.addColorStop(1, 'rgba(10,20,30,0)');
  g.fillStyle = fade;
  g.fillRect(0, 0, 64, 64);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2;
  m.position.y = 0.012;
  m.raycast = () => {};
  parent.add(m);
}

// Each mover gets the time in seconds; `home` is where Blender placed the part.
function animate(parts) {
  const moves = [];
  const add = (name, fn) => {
    const part = parts[name];
    if (part) { const home = part.position.clone(); moves.push(t => fn(part, t, home)); }
  };
  const drive = (offset, speed) => (car, t) => {
    const a = -(t * speed + offset);
    const [rx, rz] = [2.6, 1.32];
    car.position.set(-8.6 + Math.cos(a) * rx, 0.08, 3.25 + Math.sin(a) * rz);
    car.rotation.y = Math.atan2(Math.cos(a) * rz, Math.sin(a) * rx);
  };
  add('car1', drive(0, 0.8));
  add('car2', drive(2.2, 0.76));
  add('crane', (p, t) => { p.rotation.y = -0.1 + Math.sin(t * 0.22) * 0.35; });
  add('barge', (p, t, h) => { p.position.y = h.y + Math.sin(t * 0.9) * 0.03; });
  add('egypt', (p, t, h) => { p.position.y = h.y + Math.sin(t * 1.1 + 1) * 0.04; p.position.z = h.z + Math.sin(t * 0.15) * 0.9; p.rotation.x = Math.sin(t * 0.8) * 0.04; });
  add('tram', (p, t) => { p.position.x = -2.6 + Math.sin(t * 0.13 + 0.4) * 8.2; });
  const rally = t => { const p = (t * 0.6) % 2; return p < 1 ? p : 2 - p; };
  add('ball', (p, t, h) => { const s = rally(t); p.position.set(-2.45 + s * 4.5, 0.55 + Math.sin(s * Math.PI) * 0.8, h.z + 0.15 + Math.sin(t * 0.7) * 0.4); });
  add('player1', (p, t, h) => { p.position.z = h.z + Math.sin(t * 0.7) * 0.4; });
  add('player2', (p, t, h) => { p.position.z = h.z + 0.3 + Math.sin(t * 0.7) * 0.4; p.rotation.y = Math.PI; });
  add('plane', (p, t) => {
    const a = t * 0.15 + 5.3;
    p.position.set(Math.cos(a) * 8.5 - 0.5, 8.6 + Math.sin(a * 2) * 0.3, Math.sin(a) * 3 - 1.5);
    p.rotation.set(0.2, Math.atan2(-Math.cos(a) * 3, -Math.sin(a) * 8.5), 0, 'YXZ');
  });
  return t => moves.forEach(move => move(t));
}

async function start(root) {
  const mode = root.dataset.street;
  const view = VIEWS[mode];
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  const ratio = Math.min(devicePixelRatio, 2);
  renderer.setPixelRatio(ratio);
  const small = root.clientWidth * ratio < 1000 ? '-small' : '';
  const textures = new THREE.TextureLoader();
  const [model, day, night] = await Promise.all([
    new GLTFLoader().loadAsync(`/models/${mode}.glb?v=1`),
    textures.loadAsync(`/models/${mode}-day${small}.webp?v=1`),
    textures.loadAsync(`/models/${mode}-night${small}.webp?v=1`)
  ]);
  for (const t of [day, night]) {
    t.flipY = false;
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
  }

  const canvas = renderer.domElement;
  canvas.setAttribute('aria-hidden', 'true');
  root.prepend(canvas);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(24, 1, 1, 200);
  const world = new THREE.Group();
  scene.add(world);
  model.scene.position.x = view.shift;
  world.add(model.scene);

  const dark = { value: isNight() ? 1 : 0 };
  const parts = {};
  model.scene.traverse(o => {
    if (!o.isMesh) return;
    parts[o.name] = o;
    o.material = new THREE.ShaderMaterial({ ...shader, uniforms: { day: { value: day }, night: { value: night }, dark, gain: { value: 1 } } });
    const key = PART_OF[o.name] || o.name;
    if (PLACES[key]) o.userData.key = key;
  });
  for (const [name, w, d] of [['car1', 1, 0.6], ['car2', 1, 0.6], ['player1', 0.6, 0.6], ['player2', 0.6, 0.6], ['tram', 4.4, 1.3]]) {
    if (parts[name]) blobShadow(parts[name], w, d);
  }
  const move = animate(parts);

  const label = root.querySelector('.street-label');
  const top = new THREE.Vector3();
  const pointer = new THREE.Vector2();
  const ray = new THREE.Raycaster();
  let target = view.rest;
  let active = null;
  let drag = null;
  let visible = false;
  let frame = 0;
  let time = 0;
  let last = 0;
  world.rotation.y = still ? view.rest : view.rest - 0.5;

  const setActive = key => {
    if (key === active) return;
    active = key;
    canvas.style.cursor = key ? 'pointer' : 'grab';
    label.hidden = !key;
    for (const o of Object.values(parts)) o.material.uniforms.gain.value = key && o.userData.key === key ? 1.18 : 1;
    if (key) {
      label.textContent = PLACES[key][document.documentElement.lang === 'nl' ? 'nl' : 'en'];
      label.href = PLACES[key].href;
    }
    if (still) draw();
  };

  const pick = event => {
    const r = canvas.getBoundingClientRect();
    pointer.set(((event.clientX - r.left) / r.width) * 2 - 1, -((event.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(pointer, camera);
    return ray.intersectObject(world, true)[0]?.object.userData.key || null;
  };

  function draw(dt = 0) {
    const ease = speed => (still ? 1 : Math.min(1, dt * speed));
    move(time);
    world.rotation.y += (target - world.rotation.y) * ease(4);
    dark.value += ((isNight() ? 1 : 0) - dark.value) * ease(5);
    for (const key of HOUSES) if (parts[key]) parts[key].position.y += ((key === active ? 0.28 : 0) - parts[key].position.y) * ease(10);
    if (active) {
      const o = parts[active];
      world.updateMatrixWorld();
      top.set(0, o.geometry.boundingBox.max.y + 0.3, 0).applyMatrix4(o.matrixWorld).project(camera);
      const half = label.offsetWidth / 2 + 4;
      const x = Math.max(half, Math.min(root.clientWidth - half, ((top.x + 1) / 2) * root.clientWidth));
      const y = Math.max(label.offsetHeight + 4, ((1 - top.y) / 2) * canvas.clientHeight);
      label.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
    }
    renderer.render(scene, camera);
  }

  const loop = now => {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    time += dt;
    draw(dt);
    frame = requestAnimationFrame(loop);
  };
  const run = () => {
    cancelAnimationFrame(frame);
    if (still || !visible || document.hidden) return;
    last = performance.now();
    frame = requestAnimationFrame(loop);
  };

  const resize = () => {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const tan = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const distance = Math.max(view.radius / (tan * camera.aspect), (view.height * 0.66) / tan) + view.radius * 0.4;
    camera.position.set(0, view.middle + distance * 0.34, distance * 0.94);
    camera.lookAt(0, view.middle, 0);
    camera.updateProjectionMatrix();
    draw();
  };

  canvas.addEventListener('pointerdown', e => {
    drag = { x: e.clientX, from: target, moved: false };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointermove', e => {
    if (drag) {
      const dx = e.clientX - drag.x;
      if (Math.abs(dx) > 6) drag.moved = true;
      if (drag.moved) {
        target = Math.max(-1.05, Math.min(0.9, drag.from + dx * 0.004));
        if (still) draw();
      }
    } else if (e.pointerType === 'mouse') setActive(pick(e));
  });
  canvas.addEventListener('pointerup', e => {
    const wasDrag = drag?.moved;
    drag = null;
    if (wasDrag) return;
    const key = pick(e);
    // Touch has no hover: the first tap shows the name, the second opens it.
    if (key && (e.pointerType === 'mouse' || key === active)) location.href = PLACES[key].href;
    else setActive(key);
  });
  canvas.addEventListener('pointercancel', () => { drag = null; });
  root.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') setActive(null); });
  document.addEventListener('langchange', () => setActive(null));
  document.addEventListener('themechange', () => { if (still) draw(); });
  document.addEventListener('visibilitychange', run);
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; run(); }).observe(root);
  for (const o of Object.values(parts)) o.geometry.computeBoundingBox();
  resize();
  root.classList.add('is-ready');
}

// Load the model only when the visitor gets close to it.
const near = new IntersectionObserver(entries => {
  for (const { isIntersecting, target } of entries) {
    if (!isIntersecting) continue;
    near.unobserve(target);
    start(target).catch(error => {
      console.warn('3D street is not available', error);
      (target.closest('.street-section') || target).remove();
    });
  }
}, { rootMargin: '500px' });
document.querySelectorAll('[data-street]').forEach(root => near.observe(root));
