import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

/** Geometry written by render/models.py --export: the same meshes that were path traced for the README. */
interface Part { name: string; material: string; layer: string; z: number; tube: [number, number, number] | null; center: [number, number, number] | null; min: number[]; size: number[]; vertices: number; indices: number; position: number; index: number; color: number | null }
export type Key = 'physics' | 'neuro' | 'quantum' | 'hardware' | 'crypto' | 'verify';
export const INFO: Record<Key, { name: string; text: string; slider?: string; dist: number; target: number; pitch: number }> = {
  physics: { name: 'Computational Physics', text: 'Test bodies orbit on a curved sheet while a quadrupole ripple passes outward. The slider sets the wave amplitude.', slider: 'WAVE', dist: 13.5, target: -.9, pitch: .42 },
  neuro: { name: 'Neuroscience', text: 'Cortical surface extracted from the Colin27 template. Impulses follow shortest paths over the folds.', slider: 'ACTIVITY', dist: 3.9, target: 0, pitch: .09 },
  quantum: { name: 'Quantum Computing', text: 'Dilution refrigerator: successively colder gold-plated stages carry the microwave lines down to the sample can.', slider: 'SIGNAL', dist: 10.5, target: .05, pitch: .1 },
  hardware: { name: 'Hardware Engineering', text: 'Heat spreader, interconnect, die, substrate and socket. The slider separates the layers.', slider: 'EXPLODE', dist: 10.8, target: .9, pitch: .5 },
  crypto: { name: 'Cryptography', text: 'A tanglecube twisted by a gyroid term, cut by three families of lattice planes. The slider sets the lattice pitch.', slider: 'LATTICE', dist: 9, target: 0, pitch: .2 },
  verify: { name: 'Formal Verification', text: 'Six states, ten transitions. Runs are explored one after another; visited states light, and the ringed state accepts.', slider: 'SPEED', dist: 8.6, target: .1, pitch: .07 },
};

const PBR: Record<string, [number, number, number, number?]> = { // colour, roughness, metalness, clearcoat
  gold: [0xffbe62, .2, 1], 'gold satin': [0xf2b455, .34, 1], steel: [0xdfe1e6, .22, 1], copper: [0xea9560, .26, 1], seal: [0x202024, .4, 0], loop: [0xf8ca85, .22, 1], 'heat spreader': [0xb9bac2, .28, 1], substrate: [0x101319, .4, .1, .5], frame: [0x777a84, .32, 1], silicon: [0x2a1a44, .2, .6, 1] };
const PALETTE: Record<string, [number, number]> = { rings: [0x6a2cff, 0], spokes: [0x6a2cff, 0], orbits: [0x8c6cc8, 0], trails: [0xe6d8ff, 1], tracts: [0x10406a, 1], signals: [0x000000, 1], fanout: [0x8a5a24, 1], 'metal layers': [0x1d5a9e, 1], transitions: [0x9aa0b4, 1] };
const HOT: Record<string, number> = { trails: 0xf2e6ff, tracts: 0x9fe4ff, signals: 0xffe0b0, fanout: 0xe2b4ff, 'metal layers': 0xaee4ff, transitions: 0xffb648 };

export class Model {
  readonly group = new THREE.Group(); private layers = new Map<string, THREE.Group>(); private uniforms: { time: { value: number }; amount: { value: number } }[] = []; private states: THREE.MeshPhysicalMaterial[] = [];
  amount = .5; private clock = 0;
  constructor(readonly key: Key, buf: ArrayBuffer) {
    const n = new DataView(buf).getUint32(0, true), parts: Part[] = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), base = 4 + n;
    this.group.rotation.x = -Math.PI / 2; // Blender is z-up
    for (const p of parts) this.add(p, buf, base);
  }
  private add(p: Part, buf: ArrayBuffer, base: number) {
    const q = new Uint16Array(buf.slice(base + p.position, base + p.position + p.vertices * 6)), pos = new Float32Array(p.vertices * 3);
    for (let i = 0; i < pos.length; i++) pos[i] = p.min[i % 3] + q[i] / 65535 * p.size[i % 3];
    let g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(buf.slice(base + p.index, base + p.index + p.indices * 4)), 1));
    if (p.color !== null) g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(buf.slice(base + p.color, base + p.color + p.vertices * 3)), 3, true));
    let m: THREE.Material; const pbr = PBR[p.material];
    if (p.tube && p.name in PALETTE) {
      const [count, length, sides] = p.tube, u = new Float32Array(p.vertices * 2); for (let i = 0; i < p.vertices; i++) { const t = Math.floor(i / sides); u[i * 2] = (t % length) / (length - 1); u[i * 2 + 1] = Math.floor(t / length) / count; }
      g.setAttribute('along', new THREE.BufferAttribute(u, 2)); m = this.tube(p.name);
    } else if (p.material === 'cortex glass') { g.computeVertexNormals(); m = this.fresnel(); }
    else if (p.material === 'iridescent') { g.computeVertexNormals(); m = this.lattice(); }
    else if (p.material === 'sheet') { m = this.sheet(); }
    else if (p.material.startsWith('state')) { g.computeVertexNormals(); const s = new THREE.MeshPhysicalMaterial({ color: 0x2038b0, roughness: .03, metalness: .1, transparent: true, opacity: .8, clearcoat: 1, clearcoatRoughness: .02, envMapIntensity: 1.8, emissive: 0x1a38ff, emissiveIntensity: .35 }); this.states[+p.material.slice(5)] = s; m = s; }
    else if (pbr) { g = toCreasedNormals(g, .6); m = new THREE.MeshPhysicalMaterial({ color: pbr[0], roughness: pbr[1], metalness: pbr[2], clearcoat: pbr[3] ?? 0 }); }
    else if (p.material === 'dielectric') { g = toCreasedNormals(g, .6); m = new THREE.MeshPhysicalMaterial({ color: 0x4fa4e8, transparent: true, opacity: .2, roughness: .1, clearcoat: 1, depthWrite: false }); }
    else if (p.material === 'logic') m = new THREE.MeshBasicMaterial({ vertexColors: true, color: 0xffffff, toneMapped: false });
    else m = new THREE.MeshBasicMaterial({ color: ({ accept: 0x40ff74, body: 0xf4e8ff, mote: 0xffcc80, edge: 0xffcf8a, pulse: 0xffb648 } as Record<string, number>)[p.material] ?? 0xffffff });
    const o = new THREE.Mesh(g, m); if (p.material === 'pulse' || p.material === 'body') o.visible = p.material === 'body';
    let parent: THREE.Group = this.group; if (p.layer) { parent = this.layers.get(p.layer) ?? new THREE.Group(); this.layers.set(p.layer, parent); this.group.add(parent); } parent.add(o);
  }
  private shader(vertex: string, fragment: string, extra: THREE.ShaderMaterialParameters = {}) { const u = { time: { value: 0 }, amount: { value: .5 } }; this.uniforms.push(u); return new THREE.ShaderMaterial({ uniforms: u, vertexShader: 'uniform float time,amount;' + vertex, fragmentShader: 'uniform float time,amount;' + fragment, ...extra }); }
  private static WAVE = 'float r=length(p.xy),a=atan(p.y,p.x); float z0=-3./sqrt(1.+pow(r/.58,2.)); p.z+=(amount-.5)*0.+.116*amount*sin(2.*a+3.1*r-time*2.1)*smoothstep(0.,1.,(r-.7)/1.6)*exp(-r*.1);';
  private tube(name: string) {
    const [c, flow] = PALETTE[name], col = new THREE.Color(c), hot = new THREE.Color(HOT[name] ?? 0xffffff), well = ['rings', 'spokes', 'orbits'].includes(name), v3 = (k: THREE.Color) => `vec3(${k.r.toFixed(4)},${k.g.toFixed(4)},${k.b.toFixed(4)})`, trail = name === 'trails';
    return this.shader(`attribute vec2 along; varying vec2 w; varying float R; void main(){ vec3 p=position; ${well ? Model.WAVE : ''} R=length(p.xy); w=along; gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); }`,
      `varying vec2 w; varying float R; void main(){ vec3 c=${v3(col)}; ${well ? 'c*=mix(2.4,.18,smoothstep(.2,4.6,R)); c+=vec3(.9,.45,1.)*.45*exp(-R*1.5);' : trail ? 'c*=pow(1.-w.x,2.);' : flow ? `float s=fract(w.y*7.31)+.35; float x=fract(time*.16*s*(${name === 'transitions' ? '.4+2.4*amount' : '1.'})+w.y*5.7)*1.3-.15; float g=exp(-pow((w.x-x)/.06,2.))*${name === 'transitions' ? '1.' : '2.*amount'}; c=mix(c,${v3(hot)},min(1.,g)); ${name === 'signals' ? 'if(g<.05) discard;' : ''}` : ''} gl_FragColor=vec4(c,1.);\n#include <colorspace_fragment>\n }`);
  }
  private sheet() { return this.shader(`varying float R; void main(){ vec3 p=position; ${Model.WAVE} R=length(p.xy); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); }`, 'varying float R; void main(){ gl_FragColor=vec4(vec3(.05,.015,.13)*exp(-R*.3),.45); }', { transparent: true, side: THREE.DoubleSide, depthWrite: false }); }
  private fresnel() { return this.shader('varying vec3 n,e,q; void main(){ q=position; vec4 m=modelViewMatrix*vec4(position,1.); n=normalMatrix*normal; e=-m.xyz; gl_Position=projectionMatrix*m; }',
    'varying vec3 n,e,q; void main(){ float f=1.-abs(dot(normalize(n),normalize(e))); float k=pow(f,2.2); vec3 c=mix(vec3(.004,.018,.075),vec3(.05,.25,.80),smoothstep(0.,.45,k)); c=mix(c,vec3(.62,.88,1.),smoothstep(.35,1.,k)); float w=sin(time*1.7+q.x*6.+q.y*4.)*sin(time*1.1+q.z*7.-q.y*5.); c+=vec3(.05,.2,.5)*amount*smoothstep(.55,1.,w); vec3 h=normalize(normalize(e)+normalize(vec3(-.4,.8,.5))); c+=vec3(.5,.7,1.)*.35*pow(max(0.,dot(normalize(n),h)),40.); gl_FragColor=vec4(c,1.);\n#include <colorspace_fragment>\n }'); }
  private lattice() { return this.shader('varying vec3 n,e,q,o; void main(){ q=position; o=normal; vec4 m=modelViewMatrix*vec4(position,1.); n=normalMatrix*normal; e=-m.xyz; gl_Position=projectionMatrix*m; }',
    `varying vec3 n,e,q,o; float ln(float x){ float d=abs(fract(x-.5)-.5)/fwidth(x); return 1.-smoothstep(.6,1.5,d); }
     void main(){ vec3 N=normalize(n),V=normalize(e); if(!gl_FrontFacing) N=-N; vec3 t=vec3(1.,1.,1.)/1.7320508; float ax=dot(q,t); // exported with the body diagonal upright
       float s=.5+.5*sin(1.9*q.z+1.3*sin(1.7*q.x+.8*q.y)+.4), k=.5+.5*sin(2.1*sin(1.4*q.y-1.1*q.z)+.8*o.x); vec3 c=mix(vec3(.42,.12,1.),vec3(1.,.48,.12),s); c=mix(c,vec3(.10,.34,1.),.5*k);
       float f=pow(1.-max(0.,dot(N,V)),2.); c=mix(c,c.brg,.5*f); vec3 h=normalize(V+normalize(vec3(-.5,.9,.4))); float d=.5+.5*dot(N,normalize(vec3(-.4,.8,.5))); float sw=exp(-pow((q.z-(fract(time*.1)*5.-2.5))/.2,2.));
       float P=4.+14.*amount; float g=max(ln(q.x*P),max(ln(q.y*P),ln(q.z*P))); vec3 r=c*(.10+.40*d*d)+vec3(1.,.9,1.)*.7*pow(max(0.,dot(N,h)),36.)+c*f*.6; r=mix(r,c*1.15+.25,g*(.62+.38*sw)); gl_FragColor=vec4(r,1.);\n#include <colorspace_fragment>\n }`, { side: THREE.DoubleSide }); }
  update(dt: number) {
    this.clock += dt; for (const u of this.uniforms) { u.time.value = this.clock; u.amount.value = this.amount; }
    const rest: Record<string, [number, number]> = { socket: [0, -.25], substrate: [.17, .62], die: [.275, .98], interconnect: [.335, 1.62], spreader: [.6, 2.42] };
    for (const [k, g] of this.layers) { const [a, b] = rest[k]; g.position.z = a + (b - a) * this.amount * 1.35; }
    this.states.forEach((m, i) => { const v = Math.max(0, Math.sin(this.clock * (.4 + 1.6 * this.amount) - i * 1.05)) ** 4; m.emissive.setRGB(.1 + .9 * v, .2 + .45 * v, 1 - .7 * v); m.emissiveIntensity = .3 + .7 * v; });
  }
  dispose() { this.group.traverse(o => { if (o instanceof THREE.Mesh) { o.geometry.dispose(); (o.material as THREE.Material).dispose(); } }); }
}

export function studio(renderer: THREE.WebGLRenderer) {
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0); const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), .03).texture; scene.environmentIntensity = .55;
  for (const [x, y, z, c, i] of [[-5, 7, 6, 0xfff4e8, 2.2], [7, 3, 3, 0xb8c6ff, 1.6], [-7, 1, -1, 0xffc68a, 1.3], [1, 5, -7, 0xbda8ff, 1.8]]) { const l = new THREE.DirectionalLight(c, i); l.position.set(x, y, z); scene.add(l); }
  return scene;
}
