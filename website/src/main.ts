import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import './style.css';
import { BlackHole } from './blackhole';
import { INSTRUMENTS, Market } from './market';
import { INFO, Key, Model, studio } from './models';

const $ = (id: string) => document.getElementById(id)!;
const KEYS = Object.keys(INFO) as Key[], VIEWS = ['singularity', ...KEYS, 'markets'];
const INTERESTS = [...KEYS.map(k => INFO[k].name), 'Quantitative Finance'];
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const canvas = $('gl') as HTMLCanvasElement, market = new Market();
let renderer: THREE.WebGLRenderer | undefined, scene: THREE.Scene, orbit: OrbitControls, hole: BlackHole, model: Model | undefined, view = '', token = 0, paused = still, scale = .7;
const camera = new THREE.PerspectiveCamera(19, 1, .1, 400);
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' }); renderer.toneMapping = THREE.ACESFilmicToneMapping; scene = studio(renderer);
  orbit = new OrbitControls(camera, canvas); orbit.enableDamping = true; orbit.enablePan = false; orbit.autoRotate = !still; orbit.autoRotateSpeed = .8; hole = new BlackHole();
} catch { $('status').textContent = 'WebGL is unavailable in this browser. Markets and the shell still work.'; }

// ---- views
async function open(name: string) {
  name = ({ systems: 'hardware', shell: 'singularity', '': 'singularity' } as Record<string, string>)[name] ?? name; if (!VIEWS.includes(name)) name = 'singularity'; if (name === view) return; view = name; const id = ++token;
  $('market').hidden = name !== 'markets'; $('view').hidden = name === 'markets'; market.show(name === 'markets'); $('title').hidden = name !== 'singularity';
  $('where').textContent = name === 'singularity' ? 'INTERESTS' : name === 'markets' ? 'MARKETS' : INFO[name as Key].name.toUpperCase(); document.title = `${$('where').textContent} — Vlastimir`;
  [...$('tabs').children].forEach(b => b.setAttribute('aria-selected', String((b as HTMLElement).dataset.v === name)));
  if (model) { scene.remove(model.group); model.dispose(); model = undefined; } $('caption').innerHTML = ''; $('controls').replaceChildren(); $('status').textContent = ''; if (!renderer || name === 'markets') return;
  if (name === 'singularity') { controls('DOPPLER', hole.doppler, v => hole.doppler = v, () => hole.reset()); return; }
  const k = name as Key, info = INFO[k]; $('status').textContent = 'LOADING GEOMETRY';
  try {
    const r = await fetch(`./models/${k}.bin`); if (!r.ok) throw new Error(String(r.status)); const b = await r.arrayBuffer(); if (id !== token) return; model = new Model(k, b); scene.add(model.group); $('status').textContent = '';
    const home = () => { camera.position.set(0, info.target + Math.sin(info.pitch) * info.dist * 1.75, Math.cos(info.pitch) * info.dist * 1.75).multiplyScalar(Math.max(1, 1.25 / camera.aspect)); orbit.target.set(0, info.target, 0); orbit.minDistance = info.dist * .5; orbit.maxDistance = info.dist * 5; orbit.update(); }; home(); if (k === 'neuro') model.group.rotation.z = Math.PI / 2;
    const t = document.createElement('b'); t.textContent = info.name; $('caption').append(t, info.text); controls(info.slider!, model.amount, v => { if (model) model.amount = v; }, home);
  } catch { if (id === token) $('status').textContent = 'The model could not be loaded. Check the connection and open it again.'; }
}
function controls(label: string, value: number, set: (v: number) => void, reset: () => void) {
  const l = document.createElement('label'), r = document.createElement('input'); r.type = 'range'; r.min = '0'; r.max = '1'; r.step = '.01'; r.value = String(value); r.oninput = () => set(+r.value); l.append(label + ' ', r);
  const btn = (t: string, f: () => void) => { const b = document.createElement('button'); b.textContent = t; b.onclick = f; return b; }; $('controls').replaceChildren(l, btn('RESET', reset), btn('FULL SCREEN', full));
}
function full() { if (document.fullscreenElement) void document.exitFullscreen(); else void document.querySelector('main')!.requestFullscreen?.().catch(() => say('Full screen was refused by the browser.')); }
for (const v of VIEWS) { const b = document.createElement('button'); b.dataset.v = v; b.role = 'tab'; b.textContent = v === 'singularity' ? 'Singularity' : v === 'markets' ? 'Markets' : INFO[v as Key].name; b.onclick = () => go(v); $('tabs').append(b); }
const go = (v: string) => { if (location.hash === '#' + v) void open(v); else location.hash = v; };
addEventListener('hashchange', () => { void open(location.hash.slice(1)); if (location.hash === '#shell') setTimeout(() => input.focus(), 60); });

// ---- black hole pointer control
const fingers = new Map<number, PointerEvent>(); canvas.addEventListener('pointerdown', e => { fingers.set(e.pointerId, e); canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', e => { const p = fingers.get(e.pointerId); if (!p || view !== 'singularity') return; if (fingers.size === 1) hole.drag(e.clientX - p.clientX, e.clientY - p.clientY); else { const o = [...fingers.values()].find(f => f.pointerId !== e.pointerId)!; hole.zoom(Math.hypot(p.clientX - o.clientX, p.clientY - o.clientY) / Math.max(1, Math.hypot(e.clientX - o.clientX, e.clientY - o.clientY))); } fingers.set(e.pointerId, e); });
for (const n of ['pointerup', 'pointercancel']) canvas.addEventListener(n, e => fingers.delete((e as PointerEvent).pointerId)); canvas.addEventListener('wheel', e => { if (view === 'singularity') { e.preventDefault(); hole.zoom(e.deltaY > 0 ? 1.07 : .935); } }, { passive: false });

// ---- frame loop, with resolution adapted to the GPU for the ray tracer
let last = performance.now(), time = 0, slow = 0, count = 0;
function tick(now: number) {
  requestAnimationFrame(tick); const dt = Math.min(.1, (now - last) / 1000), gap = now - last; last = now; if (!renderer || view === 'markets' || document.hidden) return; if (!paused) time += dt;
  const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return; const ray = view === 'singularity';
  if (ray) { slow += gap; if (++count === 30) { const a = slow / 30; if (a > 36 && scale > .3) scale *= .82; else if (a < 19 && scale < Math.min(1.25, devicePixelRatio)) scale *= 1.08; slow = count = 0; } }
  const pr = ray ? scale : Math.min(2, devicePixelRatio); if (renderer.getPixelRatio() !== pr) renderer.setPixelRatio(pr); const s = renderer.getSize(new THREE.Vector2()); if (s.x !== w || s.y !== h) renderer.setSize(w, h, false);
  if (ray) { hole.update(time, canvas.width, canvas.height); renderer.render(hole.scene, hole.camera); } else { if (camera.aspect !== w / h) { camera.aspect = w / h; camera.updateProjectionMatrix(); } orbit.autoRotate = !paused; orbit.update(dt); model?.update(paused ? 0 : dt); renderer.render(scene, camera); }
}
requestAnimationFrame(tick);

// ---- clocks
const ZONES: [string, string][] = [['NEW YORK', 'America/New_York'], ['LONDON', 'Europe/London'], ['INDIA', 'Asia/Kolkata'], ['TOKYO', 'Asia/Tokyo'], ['UTC', 'UTC']];
const fmt = ZONES.map(([, z]) => new Intl.DateTimeFormat('en-GB', { timeZone: z, hour: '2-digit', minute: '2-digit', second: '2-digit' })), day = ZONES.map(([, z]) => new Intl.DateTimeFormat('en-GB', { timeZone: z, weekday: 'short', day: '2-digit', month: 'short' }));
function clock() { const d = new Date(); $('clocks').innerHTML = ZONES.map(([n], i) => `<span>${n}<b>${fmt[i].format(d)}</b><i>${day[i].format(d).toUpperCase()}</i></span>`).join(''); setTimeout(clock, 1000 - d.getMilliseconds()); } clock();

// ---- shell
const log = $('log'), input = $('cmd') as HTMLInputElement, past: string[] = []; let at = 0;
function say(text: string, cls = '') { const d = document.createElement('div'); d.textContent = text; d.className = cls; log.append(d); while (log.childElementCount > 200) log.firstChild!.remove(); log.scrollTop = log.scrollHeight; }
const ALIAS: Record<string, string> = { brain: 'neuro', neuroscience: 'neuro', chip: 'hardware', systems: 'hardware', fridge: 'quantum', cryptography: 'crypto', verification: 'verify', fsm: 'verify', blackhole: 'singularity', market: 'markets', finance: 'markets' };
const COMMANDS: Record<string, [string, (a: string[]) => void]> = {
  help: ['list commands', () => say(Object.entries(COMMANDS).map(([k, [d]]) => k.padEnd(12) + d).join('\n') + '\nkeys        F1 physics · F2 systems · F3 markets · [ ] previous, next · / shell · f full screen · space pause')],
  whoami: ['identity', () => say('Computational Engineer & Student Researcher')],
  interests: ['--list: research interests', () => say(INTERESTS.join('\n'))],
  date: ['current time', () => say(new Date().toString())],
  ls: ['views that can be opened', () => say(VIEWS.join('   '))],
  open: ['open VIEW, e.g. open quantum', a => { const v = ALIAS[a[0]] ?? a[0]; if (VIEWS.includes(v)) go(v); else say(`open: no view named "${a[0] ?? ''}". Try ls.`); }],
  quote: ['quote SYMBOL, e.g. quote btc', a => { if (a[0] && market.select(a[0])) go('markets'); else say('quote: choose from ' + INSTRUMENTS.map(i => i.symbol).join(', ')); }],
  pause: ['stop or resume motion', () => { paused = !paused; say(paused ? 'Motion paused.' : 'Motion resumed.'); }],
  fullscreen: ['toggle full screen', full],
  github: ['open the profile', () => void window.open('https://github.com/Vlastimir0500', '_blank', 'noopener')],
  clear: ['clear the log', () => log.replaceChildren()],
};
function run(line: string) { const [c, ...a] = line.trim().toLowerCase().split(/\s+/); if (!c) return; past.push(line); at = past.length; say('vlastimir@github:~$ ' + line, 'in'); if (Object.hasOwn(COMMANDS, c)) COMMANDS[c][1](a); else if (VIEWS.includes(ALIAS[c] ?? c)) go(ALIAS[c] ?? c); else say(`${c}: command not found. Type help.`); }
input.addEventListener('keydown', e => {
  if (e.key === 'Enter') { run(input.value); input.value = ''; } else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); at = Math.max(0, Math.min(past.length, at + (e.key === 'ArrowUp' ? -1 : 1))); input.value = past[at] ?? ''; }
  else if (e.key === 'Tab' && input.value) { const w = input.value.split(' '), m = (w.length > 1 ? VIEWS : Object.keys(COMMANDS)).filter(k => k.startsWith(w.at(-1)!)); if (m.length === 1) { e.preventDefault(); w[w.length - 1] = m[0]; input.value = w.join(' ') + ' '; } } else if (e.key === 'Escape') input.blur();
});
$('shell').addEventListener('click', () => { if (!getSelection()?.toString()) input.focus(); });
addEventListener('keydown', e => {
  const f = ({ F1: 'physics', F2: 'hardware', F3: 'markets' } as Record<string, string>)[e.key]; if (f) { e.preventDefault(); go(f); return; } if (e.target === input || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === '/') { e.preventDefault(); input.focus(); } else if (e.key === 'f') full(); else if (e.key === ' ' && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); paused = !paused; } else if (e.key === '[' || e.key === ']') go(VIEWS[(VIEWS.indexOf(view) + (e.key === ']' ? 1 : VIEWS.length - 1)) % VIEWS.length]);
});
$('note').textContent = 'Kraken public feed. Symbols ending in x are tokenized trackers that trade around the clock; they are not the index or the listed share. Dated values are official daily series from the U.S. Treasury, EIA and ECB.';
say('Type help, or press F1, F2, F3.'); void open(location.hash.slice(1)); // the browser's own jump to #shell clears focus once loading ends, so wait for it
const prompt = () => setTimeout(() => { if (location.hash === '#shell') input.focus(); }, 60); if (document.readyState === 'complete') prompt(); else addEventListener('load', prompt);
