import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export function initDemand3D({ canvas, fallback, surfacePoints }) {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (err) {
    fallback.classList.remove('hidden');
    return { updateBeacon: () => {} };
  }

  const wrap = canvas.parentElement;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(48, wrap.clientWidth / wrap.clientHeight, 0.1, 100);
  camera.position.set(2.35, 1.75, 2.35);

  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(wrap.clientWidth, wrap.clientHeight);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.autoRotate = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  controls.autoRotateSpeed = 0.4;

  const grid = new THREE.GridHelper(2.2, 10, 0x0ea5e9, 0x1b2738);
  grid.position.y = -0.65;
  scene.add(grid);

  const positions = new Float32Array(surfacePoints.length * 3);
  const colors = new Float32Array(surfacePoints.length * 3);
  const col = new THREE.Color();

  surfacePoints.forEach((p, i) => {
    const x = ((p.store - 1) / 44 - 0.5) * 1.9;
    const z = ((p.month - 1) / 11 - 0.5) * 1.6;
    const normD = Math.max(0.05, Math.min(1.0, p.demand / 2500000));
    const y = -0.65 + normD * 1.25;
    positions[i * 3] = x;
    positions[i * 3 + 1] = y;
    positions[i * 3 + 2] = z;

    col.setHSL(0.55 - normD * 0.35, 0.85, 0.54);
    colors[i * 3] = col.r;
    colors[i * 3 + 1] = col.g;
    colors[i * 3 + 2] = col.b;
  });

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  scene.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.05, vertexColors: true, transparent: true, opacity: 0.88 })));

  const beacon = new THREE.Mesh(
    new THREE.SphereGeometry(0.08, 18, 18),
    new THREE.MeshBasicMaterial({ color: 0xfacc15 })
  );
  scene.add(beacon);

  function updateBeacon(store, month, demand) {
    const x = ((store - 1) / 44 - 0.5) * 1.9;
    const z = ((month - 1) / 11 - 0.5) * 1.6;
    const normD = Math.max(0.05, Math.min(1.15, demand / 2500000));
    beacon.position.set(x, -0.65 + normD * 1.25, z);
  }

  window.addEventListener('resize', () => {
    if (!wrap.clientWidth || !wrap.clientHeight) return;
    camera.aspect = wrap.clientWidth / wrap.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(wrap.clientWidth, wrap.clientHeight);
  });

  function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();

  return { updateBeacon };
}
