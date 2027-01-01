import * as THREE from 'three';

/** Null geodesics of the Schwarzschild metric, integrated per pixel (rs = 1): a = -3/2 h² x / r⁵. */
const FRAG = /* glsl */ `
precision highp float;
uniform vec2 res; uniform float time; uniform mat3 basis; uniform vec3 eye; uniform float focal; uniform vec2 shift; uniform float doppler;
const float RIN = 2.25, ROUT = 19.0;
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p, float px){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); float x0 = mod(i.x, px), x1 = mod(i.x + 1., px);
  return mix(mix(h21(vec2(x0,i.y)), h21(vec2(x1,i.y)), f.x), mix(h21(vec2(x0,i.y+1.)), h21(vec2(x1,i.y+1.)), f.x), f.y); }
float streaks(float r, float a){ float l = log(r), u = a / 6.2831853; u = fract(u);
  return .42*vn(vec2(u*9., l*90.), 9.) + .30*vn(vec2(u*6., l*34.), 6.) + .34*vn(vec2(u*11., l*12.), 11.) + .16*vn(vec2(u*24., l*190.), 24.); }
vec3 ramp(float q){ vec3 a=vec3(.92,.86,1.), b=vec3(.60,.50,1.), c=vec3(.52,.28,.96), d=vec3(.13,.13,.52);
  return q<.18 ? mix(a,b,q/.18) : q<.5 ? mix(b,c,(q-.18)/.32) : mix(c,d,clamp((q-.5)/.5,0.,1.)); }
vec3 sky(vec3 d){ vec3 c = vec3(.0016,.0018,.005); for(int k=0;k<2;k++){ float s = k==0 ? 210. : 95.; vec3 a = abs(d); vec2 uv; float f;
    if(a.x>a.y&&a.x>a.z){uv=d.yz/a.x;f=d.x>0.?1.:2.;} else if(a.y>a.z){uv=d.xz/a.y;f=d.y>0.?3.:4.;} else {uv=d.xy/a.z;f=d.z>0.?5.:6.;}
    vec2 g=uv*s, i=floor(g); float n=h21(i+f*37.+float(k)*91.); if(n>.955){ vec2 o=vec2(h21(i+f+1.3),h21(i+f+7.7))*.6+.2; float m=pow((n-.955)/.045,5.);
      c += (.14+1.7*m)*mix(vec3(.65,.76,1.),vec3(1.,.88,.9),h21(i+3.1))*exp(-dot(g-i-o,g-i-o)*(k==0?34.:60.)); } }
  float neb=exp(-pow(length(d-normalize(vec3(-.9,-.42,.30)))/.26,2.)); c += neb*vec3(.10,.05,.17)*(.4+1.3*vn(d.yz*14.,999.)); return c; }
void main(){
  vec2 p = (gl_FragCoord.xy - .5*res)/res.y - shift; vec3 v = normalize(basis*vec3(p, -focal)), x = eye, col = vec3(0.); float T = 1.;
  vec3 L = cross(x, v); float h2 = dot(L, L); bool hole = false;
  for(int i=0;i<260;i++){
    float r = length(x), dt = clamp(.085*(r-.85), .035, 1.6); if(abs(x.z) < dt*abs(v.z)*1.5 && r < ROUT) dt = max(.03, min(dt, .35));
    vec3 a = -1.5*h2*x/pow(r,5.); vec3 v1 = v + a*dt*.5, x1 = x + v1*dt; float r1 = length(x1); v = v1 - .75*h2*x1/pow(r1,5.)*dt;
    if(x.z*x1.z < 0.){ vec3 q = mix(x, x1, x.z/(x.z-x1.z)); float R = length(q);
      if(R>RIN && R<ROUT){ float l=(log(R)-log(RIN))/(log(ROUT)-log(RIN)), a0=atan(q.y,q.x), om=.62*pow(3./R,1.5), d=0.;
        for(int m=0;m<2;m++){ float ph=fract(time/6.667+.5*float(m)); d += (.5-.5*cos(6.2831853*ph))*streaks(R + float(m)*.37, a0 - om*(ph-.5)*6.667 + .9*log(R)); }
        d = exp(7.5*(d-.62)); float e=min(1.,(R-RIN)/.35)*pow(1.-l,.95), mu=abs(v.z)/length(v); vec3 vel=normalize(vec3(-q.y,q.x,0.))*sqrt(.5/R);
        float g=sqrt(max(.01,1.-1.5/R))/(1.+dot(vel,normalize(v))); float em=d*e*pow(2.4/R,1.22)*2.0*pow(.30/max(mu,.06),.6)*pow(max(g,.25),1.7*doppler);
        col += T*em*ramp(clamp(l*.92+.1*(1.-g),0.,1.)); T *= exp(-.55*d*e); } }
    x = x1; if(r1 < 1.0){ hole = true; break; } if(r1 > 46. && dot(x,v) > 0.) break; }
  if(!hole) col += T*sky(normalize(v));
  col *= 1.15; col = (col*(2.51*col+.03))/(col*(2.43*col+.59)+.14); gl_FragColor = vec4(pow(clamp(col,0.,1.), vec3(1./2.2)), 1.);
}`;

export class BlackHole {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  azimuth = 0; elevation = 6.5 * Math.PI / 180; distance = 30; roll = -18.5 * Math.PI / 180; doppler = 1;
  private u = { res: { value: new THREE.Vector2(1, 1) }, time: { value: 0 }, basis: { value: new THREE.Matrix3() }, eye: { value: new THREE.Vector3() }, focal: { value: 2.2 }, shift: { value: new THREE.Vector2() }, doppler: { value: 1 } };
  constructor() { this.scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: this.u, vertexShader: 'void main(){gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: FRAG, depthTest: false }))); }
  drag(dx: number, dy: number) { this.azimuth -= dx * .005; this.elevation = Math.max(-1.45, Math.min(1.45, this.elevation + dy * .005)); }
  zoom(k: number) { this.distance = Math.max(5, Math.min(42, this.distance * k)); }
  reset() { this.azimuth = 0; this.elevation = .113; this.distance = 30; }
  update(t: number, w: number, h: number) {
    const { elevation: e, azimuth: a } = this, back = new THREE.Vector3(Math.cos(e) * Math.cos(a), Math.cos(e) * Math.sin(a), Math.sin(e));
    const right = new THREE.Vector3(-Math.sin(a), Math.cos(a), 0), up = new THREE.Vector3().crossVectors(back, right), c = Math.cos(this.roll), s = Math.sin(this.roll);
    const r = right.clone().multiplyScalar(c).addScaledVector(up, s), q = up.clone().multiplyScalar(c).addScaledVector(right, -s);
    this.u.basis.value.set(r.x, q.x, back.x, r.y, q.y, back.y, r.z, q.z, back.z); this.u.eye.value.copy(back).multiplyScalar(this.distance);
    this.u.res.value.set(w, h); this.u.time.value = t; this.u.doppler.value = this.doppler; const wide = Math.min(1, Math.max(0, w / h - 1)); this.u.shift.value.set(.28 * (w / h) * wide, .06 - .12 * (1 - wide)); this.u.focal.value = 2.2 * Math.min(1, Math.max(.5, w / h / 1.5));
  }
}
