"""Seven mathematical exhibits, rendered from equations in an offline atlas."""
import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

from generate_portrait import braille, floyd_steinberg

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets/mathematics"
THEME = json.loads((ROOT / "config/theme.json").read_text())["colors"]
SETTINGS = json.loads((ROOT / "config/optics.json").read_text())["atlas"]
TAU = math.tau
W, H = SETTINGS["size"]
SCALE = 2


def rgb(key):
    return np.array(ImageColor.getrgb(THEME[key]))


def mix(a, b, t):
    return tuple(np.uint8(a*(1-t) + b*t))


def transform(points, yaw, pitch):
    cz, sz = np.cos(yaw), np.sin(yaw)
    cx, sx = np.cos(pitch), np.sin(pitch)
    x, y, z = np.moveaxis(points, -1, 0)
    x, y = cz*x - sz*y, sz*x + cz*y
    return np.stack([x, cx*y - sx*z, sx*y + cx*z], axis=-1)


def project(points, center, zoom):
    perspective = zoom / (1 - points[...,2] / 9)
    return np.stack([center[0]+points[...,0]*perspective,
                     center[1]-points[...,1]*perspective], axis=-1)*SCALE


def stroke(draw, path, color, width=1):
    coords = np.asarray(path).reshape(-1,2)
    draw.line([tuple(p) for p in coords], fill=color, width=max(1, round(width*SCALE)))


def circle(draw, cx, cy, r, *, fill=None, outline=None):
    draw.ellipse(((cx-r)*SCALE,(cy-r)*SCALE,(cx+r)*SCALE,(cy+r)*SCALE),
                 outline=outline, fill=fill, width=SCALE)


def label(draw, x, y, value, size=13, color="secondary"):
    font = ImageFont.load_default(size=size*SCALE)
    # Pillow's bundled typeface omits the precomposed ö. Draw its two dots
    # with the same baseline metrics, keeping outputs independent of host fonts.
    draw.text((x*SCALE,y*SCALE),value.replace("ö","o"),fill=THEME[color],font=font)
    if "ö" in value:
        left = x + font.getlength(value[:value.index("ö")])/SCALE
        advance = font.getlength("o")/SCALE
        for position in (.30,.70):
            circle(draw,left+position*advance,y+size*.24,size*.045,fill=THEME[color])


def mobius(draw, phase):
    t, s = np.meshgrid(np.linspace(0,TAU,161), np.linspace(-0.53,0.53,27), indexing="ij")
    a = 1.02+s*np.cos(t/2)
    point = np.stack([a*np.cos(t), a*np.sin(t), s*np.sin(t/2)],axis=-1)
    point = transform(point, phase+0.66, 0.97+0.14*np.sin(phase))
    view = project(point, (144,195), 75)
    # Paint surface cells from back to front. Dots and selected edges follow each cell.
    quads = np.stack((view[:-1,:-1],view[1:,:-1],view[1:,1:],view[:-1,1:]),axis=2)
    normal = np.cross(point[1:,:-1]-point[:-1,:-1],point[:-1,1:]-point[:-1,:-1])
    normal /= np.maximum(np.linalg.norm(normal,axis=-1,keepdims=True),1e-9)
    light = abs(normal @ np.array([-.42,.41,.81]))
    depth = point[:-1,:-1,2]
    color = (np.array([110,87,181]) + (depth[...,None]+1.5)/3 * np.array([-44,106,23]))
    ink = np.uint8(np.clip(color*(.65+.52*light[...,None]),0,255))
    tissue = np.uint8(ink*(.36+.21*light[...,None]))
    for i,j in np.dstack(np.unravel_index(np.argsort(depth,axis=None),depth.shape))[0]:
        quad = [tuple(xy) for xy in quads[i,j]]
        draw.polygon(quad,fill=tuple(tissue[i,j]))
        if j in (0,25) or j%5 == 0:
            draw.line(quad[:2],fill=tuple(ink[i,j]),width=1 if j not in (0,25) else 2)
        if i%8 == 0:
            draw.line([quad[0],quad[3]],fill=tuple(ink[i,j]//2),width=1)
        draw.point(quad[0],fill=tuple(ink[i,j]))


def klein(draw, center, phase):
    u, v = np.meshgrid(np.linspace(0,TAU,69),np.linspace(0,TAU,23),indexing="ij")
    width = 2*(1-np.cos(u)/2)
    x = 3*np.cos(u)*(1+np.sin(u))+np.where(u<np.pi,width*np.cos(u)*np.cos(v),-width*np.cos(v))
    z = -8*np.sin(u)-np.where(u<np.pi,width*np.sin(u)*np.cos(v),0)
    y = -width*np.sin(v)
    p = np.stack((x-1.5,y,z),axis=-1)/6.5
    # A side view gives the returning neck space to cross the outer chamber.
    p = transform(p,0.18*np.sin(phase),1.26)
    v = project(p,center,36)
    for k in range(0,v.shape[0],3):
        stroke(draw,v[k],mix(rgb("violet"),rgb("cyan"),k/v.shape[0]),.5)
    for k in range(0,v.shape[1],3):
        stroke(draw,v[:,k],THEME["neutral"],.5)


def tesseract(draw, center, phase):
    vertices = np.array(list(itertools.product([-1,1],repeat=4)),float)
    angle = phase+0.39
    x, w = vertices[:,0].copy(), vertices[:,3].copy()
    vertices[:,0] = x*np.cos(angle)-w*np.sin(angle)
    vertices[:,3] = x*np.sin(angle)+w*np.cos(angle)
    p = vertices[:,:3] / (1-vertices[:,3,None]/4)
    p = transform(p,0.4,0.28)
    v = project(p,center,23)
    # Binary address differs in exactly one coordinate along each of 32 edges.
    edges = sorted([(i,i^(1<<bit),bit) for i in range(16) for bit in range(4)
                    if i < (i^(1<<bit))],key=lambda e:p[e[0],2]+p[e[1],2])
    for i,j,bit in edges:
        stroke(draw,v[[i,j]],THEME[["violet","wave","cyan","neutral"][bit]],.8)
    for vx,vy in v/SCALE:
        circle(draw,vx,vy,1.25,fill=THEME["primary"])


def lorenz_orbit():
    def vector(p):
        x,y,z = p
        return np.array([10*(y-x),x*(28-z)-y,x*y-8*z/3])
    p = np.array([.1,1.,1.5])
    points = []
    h = .011
    for step in range(4100):
        k1 = vector(p)
        k2 = vector(p+h*k1/2)
        k3 = vector(p+h*k2/2)
        k4 = vector(p+h*k3)
        p += h*(k1+2*k2+2*k3+k4)/6
        if step > 420 and step%2 == 0:
            points.append(p.copy())
    return (np.asarray(points)-[0,0,25])/22


def lorenz(draw, center, phase, orbit):
    view = project(transform(orbit,.14*np.sin(phase),-1.33),center,42)
    for index, chunk in enumerate(np.array_split(view,18)):
        stroke(draw,chunk,mix(rgb("violet"),rgb("cyan"),index/18),.5)
    offset = int(phase/TAU*len(view))
    circle(draw,*(view[offset%len(view)]/SCALE),2.2,fill=THEME["ivory"])


def bulb_distance(points):
    """Power-eight Mandelbulb distance estimator in spherical coordinates."""
    z = points.copy()
    dp = np.ones(points.shape[:-1])
    for _ in range(9):
        radius = np.linalg.norm(z,axis=-1).clip(1e-7)
        active = radius < 2.5
        if not np.any(active):
            break
        r = radius[active]
        theta = 8*np.arccos(np.clip(z[active,2]/r,-1,1))
        phi = 8*np.arctan2(z[active,1],z[active,0])
        dp[active] = 8*r**7*dp[active]+1
        zr = r**8
        z[active] = (zr[:,None]*np.stack([np.sin(theta)*np.cos(phi),np.sin(theta)*np.sin(phi),
                                           np.cos(theta)],axis=-1)+points[active])
    r = np.linalg.norm(z,axis=-1).clip(1e-7)
    return .5*np.log(r)*r/dp


def bulb_geometry():
    """Sphere-trace a compact orthographic image once, then relight each frame."""
    width, height = 128,100
    y,x = np.mgrid[:height,:width]
    origin = np.stack(((x-width/2)/39,-(y-height/2)/39,np.full_like(x,3.0)),axis=-1)
    origin = transform(origin,.28,.43).reshape(-1,3)
    direction = transform(np.array([0.,0.,-1.]),.28,.43)
    distance = np.zeros(len(origin))
    hit = np.zeros(len(origin),bool)
    for _ in range(75):
        mask = (distance<5) & ~hit
        ids = np.flatnonzero(mask)
        if not len(ids):
            break
        step = bulb_distance(origin[ids]+distance[ids,None]*direction)
        hit[ids[step < .004]] = True
        distance[ids] += np.maximum(.0001,step*.83)
    pos = origin[hit]+distance[hit,None]*direction
    eps = .002
    n = np.stack([bulb_distance(pos+d)-bulb_distance(pos-d) for d in np.eye(3)*eps],axis=-1)
    n /= np.maximum(1e-10,np.linalg.norm(n,axis=-1,keepdims=True))
    return width,height,hit,n,distance[hit]


def bulb(image,center,phase,geom):
    width,height,hit,normal,distance = geom
    direction = np.array([-.70+.19*np.cos(phase),.25+.30*np.sin(phase),.82])
    shade = np.maximum(0,normal@direction/np.linalg.norm(direction))
    palette = rgb("violet") + np.clip((normal[:,0]+1)/2,0,1)[:,None]*(rgb("cyan")-rgb("violet"))
    pixels = np.tile(rgb("void"),(width*height,1))
    pixels[hit] = np.clip(palette*(.17+.90*shade[:,None])*np.exp(-.24*(distance[:,None]-2)),0,255)
    out = Image.fromarray(np.uint8(pixels.reshape(height,width,3))).resize((width*SCALE,height*SCALE))
    image.paste(out,(round((center[0]-width/2)*SCALE),round((center[1]-height/2)*SCALE)))


def ideal_polygon_edges():
    """Reflect ideal triangles in Poincaré geodesics, beginning with three roots of unity."""
    def line(a,b):
        det = a.real*b.imag-a.imag*b.real
        if abs(det) < 1e-9:
            return None
        return complex((b.imag-a.imag)/det,(a.real-b.real)/det)
    initial = tuple(np.exp(1j*(k*TAU/3+np.pi/2)) for k in range(3))
    seen = set()
    frontier = [initial]
    arcs = []
    for _ in range(4):
        following = []
        for triangle in frontier:
            for a,b,other in ((triangle[0],triangle[1],triangle[2]),(triangle[1],triangle[2],triangle[0]),
                              (triangle[2],triangle[0],triangle[1])):
                key = tuple(sorted((round(float(np.angle(a)),5),round(float(np.angle(b)),5))))
                if key in seen:
                    continue
                seen.add(key)
                c = line(a,b)
                if c is None:
                    continue
                delta = np.angle((b-c)/(a-c))
                path = c + (a-c)*np.exp(1j*np.linspace(0,delta,28))
                arcs.append(path)
                reflected = c+(abs(c)**2-1)/np.conj(other-c)
                following.append((a,b,reflected))
        frontier = following
    return arcs


def hyperbolic(draw,center,phase,arcs):
    radius = 37
    circle(draw,*center,radius,outline=THEME["violet"])
    for i,arc in enumerate(arcs):
        z = arc*np.exp(1j*.19*np.sin(phase))
        xy = np.stack([center[0]+radius*z.real,center[1]-radius*z.imag],axis=-1)
        stroke(draw,xy*SCALE,THEME["cyan" if i<3 else "wave"],.7)


def well(draw,center,phase):
    r,t = np.meshgrid(np.linspace(1,3.5,16),np.linspace(0,TAU,73),indexing="ij")
    z = 2*np.sqrt(r-1)
    p = np.stack((r*np.cos(t),r*np.sin(t),z-1.7),axis=-1)/2.1
    view = project(transform(p,.22*np.sin(phase),-1.10),center,26)
    for i in range(0,len(view),2):
        stroke(draw,view[i],mix(rgb("violet"),rgb("cyan"),i/len(view)),.6)
    for j in range(0,view.shape[1],4):
        stroke(draw,view[:,j],THEME["neutral"],.5)


def plate(i,orbit,geom,arcs):
    phase = TAU*i/SETTINGS["frames"]
    image = Image.new("RGB",(W*SCALE,H*SCALE),THEME["void"])
    draw = ImageDraw.Draw(image)
    for x in (0,280,450,620,W-1):
        draw.line([(x*SCALE,0),(x*SCALE,H*SCALE)],fill=THEME["border"],width=SCALE)
    for y in (0, H-1):
        draw.line([(0,y*SCALE),(W*SCALE,y*SCALE)],fill=THEME["border"],width=SCALE)
    draw.line([(280*SCALE,190*SCALE),(W*SCALE,190*SCALE)],fill=THEME["border"],width=SCALE)
    label(draw,17,15,"NON-ORIENTABLE SURFACE",13,"cyan")
    label(draw,17,42,"Möbius strip",29,"primary")
    for x in range(18,271,12):
        for y in range(101,290,12):
            draw.point((x*SCALE,y*SCALE),fill=THEME["border"])
    mobius(draw,phase)
    label(draw,17,314,"One half-twist",17,"primary")
    label(draw,17,341,"One side   /   one boundary",14)
    models = [("Klein bottle","Immersion",klein),("Tesseract","4D projection",tesseract),
              ("Lorenz attractor","Phase portrait",lorenz),("Mandelbulb","Power eight",bulb),
              ("Hyperbolic disk","Ideal triangles",hyperbolic),("Flamm surface","Spatial slice",well)]
    for k,(name,caption,draw_model) in enumerate(models):
        x,y = 280+(k%3)*170,(k//3)*190
        center = x+85,y+99
        if k == 2:
            draw_model(draw,center,phase,orbit)
        elif k == 3:
            draw_model(image,center,phase,geom)
        elif k == 4:
            draw_model(draw,center,phase,arcs)
        else:
            draw_model(draw,center,phase)
        label(draw,x+12,y+13,name,18,"primary")
        label(draw,x+12,y+158,caption,14)
    return image.resize((W,H),Image.Resampling.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poster",action="store_true")
    parser.add_argument("--braille",type=Path,help="Export a Braille rendering of the first Möbius view")
    args = parser.parse_args()
    DEST.mkdir(parents=True,exist_ok=True)
    orbit,geom,arcs = lorenz_orbit(),bulb_geometry(),ideal_polygon_edges()
    first = plate(0,orbit,geom,arcs)
    first.save(DEST/"atlas.png",optimize=True)
    if args.braille:
        values = np.asarray(first.crop((15,93,273,302)).convert("L").resize((152,100)))/255
        args.braille.write_text(braille(floyd_steinberg(values**.65,2))+"\n",encoding="utf-8", newline="\n")
    if args.poster:
        return
    palette = first.quantize(colors=112)
    frames = [first.quantize(palette=palette,dither=Image.Dither.NONE)]
    for i in range(1,SETTINGS["frames"]):
        frame = plate(i,orbit,geom,arcs)
        frames.append(frame.quantize(palette=palette,dither=Image.Dither.NONE))
    frames[0].save(DEST/"atlas.gif",save_all=True,append_images=frames[1:],
                   loop=0,duration=SETTINGS["frame_ms"],disposal=1,optimize=True)


if __name__ == "__main__":
    main()
