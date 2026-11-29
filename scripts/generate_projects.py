"""Render seven offline research figures. SVG contains no scripts or network references."""
from __future__ import annotations

import base64
import html
import json
import math
import random
import struct
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "scripts/project_data"
DEST = ROOT / "assets/projects"
THEME = json.loads((ROOT / "config/theme.json").read_text(encoding="utf-8"))
C = THEME["colors"]
PROJECTS = {p["id"]: p for p in json.loads((ROOT / "config/projects.json").read_text(encoding="utf-8"))["projects"]}
OBS = json.loads((DATA / "observations.json").read_text(encoding="utf-8"))
NS = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", NS)
ET.register_namespace("xlink", XLINK)


def color(name):
    return C.get(name, name)


def txt(x, y, value, size=14, ink="secondary", *, sans=False, weight=400, anchor="start", spacing=None):
    font = THEME["sans" if sans else "mono"]
    tracking = "" if spacing is None else f' letter-spacing="{spacing}"'
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{color(ink)}"{tracking}>{html.escape(str(value))}</text>')


def rect(x, y, w, h, fill="surface", stroke="none", more=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color(fill)}" stroke="{color(stroke)}" {more}/>'


def line(x1, y1, x2, y2, ink="border", width=1, more=""):
    return f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="{color(ink)}" stroke-width="{width}" {more}/>'


def path(coords, ink, width=1.5, *, fill="none", more=""):
    d = "M" + "L".join(f"{x:.2f},{y:.2f}" for x,y in coords)
    return f'<path d="{d}" fill="{color(fill)}" stroke="{color(ink)}" stroke-width="{width}" {more}/>'


def dot(x, y, r, ink, more=""):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{color(ink)}" {more}/>'


def label(x,y,value,ink="neutral",anchor="start"):
    return txt(x,y,value,12,ink,spacing="1.0",anchor=anchor)


def grid(x,y,w,h,nx=6,ny=4):
    return "".join(line(x+i*w/nx,y,x+i*w/nx,y+h,"graphite") for i in range(nx+1)) + "".join(
        line(x,y+j*h/ny,x+w,y+j*h/ny,"graphite") for j in range(ny+1))


def pulse(points, ink, period=7, phase=0):
    motion = "M"+" L".join(f"{x:.1f},{y:.1f}" for x,y in points)
    return (f'<g data-motion-only="true"><circle cx="0" cy="0" r="3.2" fill="{color(ink)}">'
            f'<animateMotion path="{motion}" dur="{period}s" begin="-{phase}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;.95;.95;0" keyTimes="0;.07;.9;1" dur="{period}s" begin="-{phase}s" repeatCount="indefinite"/>'
            f'</circle></g>')


def frame(project_id, heading, topic, foot, body, *, h=292):
    """Readable first frame. Only the status line cycles on initial load."""
    project=PROJECTS[project_id]
    accent={"hardware":"amber","intelligence":"violet","security":"blue","quantitative":"cyan"}[project["category"]]
    status=""
    for word,start in (("INITIALIZING MODULE",0),("LOADING ARCHITECTURE",1),("RENDERING SYSTEM",2)):
        status+=f'<g opacity="0"><set attributeName="opacity" to="1" begin="{start}s" dur="1s"/>'+label(930,h-13,word,accent,"end")+"</g>"
    ready=label(930,h-13,"PROJECT READY",accent,"end")
    status+=f'<g><set attributeName="opacity" to="0" begin="0s" dur="3s"/>{ready}</g>'
    return (f'<svg xmlns="{NS}" xmlns:xlink="{XLINK}" width="960" height="{h}" viewBox="0 0 960 {h}" role="img">'
            f'<title>{html.escape(project["name"])}</title><desc>{html.escape(project["alt"])}</desc>'
            +rect(.5,.5,959,h-1,"void","border")+rect(0,0,5,64,accent)
            +txt(26,38,heading,28,"primary",sans=True,weight=600)
            +label(932,35,topic,accent,"end")+line(24,60,936,60)+body
            +line(24,h-34,936,h-34)+label(26,h-13,foot)+status+"</svg>")


def rgba_png(width,height,rgba):
    def chunk(name,payload):
        return struct.pack(">I",len(payload))+name+payload+struct.pack(">I",zlib.crc32(name+payload)&0xffffffff)
    scan=b"".join(b"\0"+rgba[y*width*4:(y+1)*width*4] for y in range(height))
    image=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(scan,9))+chunk(b"IEND",b"")
    return base64.b64encode(image).decode()


def morph():
    layout=json.loads((DATA/"morph-layout.json").read_text())
    w,h=layout["width"],layout["height"]
    out=[label(28,88,"A   ROUTED TOP CELL","amber"),label(610,88,"B   CAPTURE / REPLAY","blue"),line(591,78,591,426)]
    # Orthographic projection of a 1724.160 by 710.640 µm die; each plane uses
    # its actual top-cell geometry, area-averaged to a 400 x 165 texture.
    ax,ay,bx,by=0.99,-.28,.79,.42
    x0,base=32,342
    def point(x,y,z):
        return (x0+x*ax+y*bx,base+x*ay+y*by-z)
    def face(points,fill,stroke="border"):
        return path(points+[points[0]],stroke,1,fill=fill)
    corners=[(0,0),(w,0),(w,h),(0,h)]
    top=[point(x,y,0) for x,y in corners]
    bottom=[(x,y+10) for x,y in top]
    out.extend([face([top[2],top[3],bottom[3],bottom[2]],"graphite"),
                face([top[1],top[2],bottom[2],bottom[1]],"surface"),face(top,"graphite")])
    for i in range(13):
        x=24+i*28
        out.append(line(*point(x,h,0),*point(x,h,-7),"muted",.7))
    for depth,(layer,ink) in enumerate(zip((8,10,30,50),("blue","copper","amber","ivory")),1):
        z=depth*28
        base_rgba=bytes.fromhex(C[ink][1:])
        raw=zlib.decompress(base64.b64decode(layout["planes"][str(layer)]))
        # Area densities are contrast-expanded for the subpixel tracks.
        texture=rgba_png(w,h,b"".join(base_rgba+bytes([min(255,round(255*(v/255)**.45))]) for v in raw))
        layercorners=[point(x,y,z) for x,y in corners]
        offsets=[0,0,-.70*z,-.70*z,0,0]
        anim=(f'<animateTransform attributeName="transform" type="translate" values="'
              +";".join(f'0 {-o:.2f}' for o in offsets)+'" keyTimes="0;.42;.58;.67;.86;1" dur="19s" repeatCount="indefinite"/>')
        panel=face(layercorners,"surface","border").replace('fill="'+C["surface"]+'"','fill="'+C["surface"]+'" fill-opacity=".68"')
        out.append("<g>"+anim+panel+f'<image x="0" y="0" width="{w}" height="{h}" transform="matrix({ax} {ay} {bx} {by} {x0} {base-z})" xlink:href="data:image/png;base64,{texture}"/>'
                   +line(*layercorners[2],*layercorners[3],ink,.85)+"</g>")
    out.extend([label(28,422,"LAYERS  8 / 10 / 30 / 50"), label(562,422,"GDSII","amber","end")])
    for j,(tag,title,sub) in enumerate([("01","Capture","8 change events"),("02","Compile","Temporal IR → V2 words"),("03","Replay","64 × 16-bit program RAM")]):
        y=116+43*j
        out += [rect(613,y-12,27,21,"surface","border"),txt(626,y+3,tag,12,"amber",anchor="middle"),
                txt(652,y+3,title,18,"primary",sans=True,weight=600),txt(930,y+3,sub,13,"secondary",anchor="end")]
        if j<2:
            out += [line(626,y+10,626,y+30,"copper"),pulse([(626,y+10),(626,y+29)],"ivory",4,j*1.4)]
    out += [line(608,229,932,229),label(610,252,"PULSE LINK   /   SPECIFIED EDGES","cyan")]
    spec=OBS["morph"]
    for pin,name in enumerate(["REQ","DATA","CLK","ACK"]):
        y=278+25*pin
        out.append(txt(610,y+3,name,12,"secondary"))
        x=lambda t:663+t*5.42
        levels=[(0,0)]+[(e["cycle"],e["value"]) for e in spec["events"] if e["pin"]==pin]
        points=[(654,y)]
        old=0
        for t,v in levels:
            points.extend([(x(t),y-old*10),(x(t),y-v*10)])
            old=v
        points.append((928,y-old*10))
        out += [path(points,("amber","blue","cyan","violet")[pin])]
    out += [f'<g data-motion-only="true">{line(660,260,660,359,"ivory",.8)}<animateTransform attributeName="transform" type="translate" values="0 0;266 0;266 0" keyTimes="0;.82;1" dur="8s" repeatCount="indefinite"/></g>',
            txt(609,389,"UART  /  SPI  /  I²C",17,"primary",weight=600),
            txt(609,414,"Scoped protocol demonstrations",14)]
    out += [line(25,438,934,438),label(28,464,"C   SERIAL TIMING STUDIES","amber"),
            label(934,464,"SCHEMATIC TIMING   /   NORMALIZED UNITS","neutral","end")]
    def digital(x,y,levels,width,ink):
        points=[(x,y-levels[0]*9)]
        for j,v in enumerate(levels):
            left=x+j*width/len(levels)
            points+=[(left,points[-1][1]),(left,y-v*9),(x+(j+1)*width/len(levels),y-v*9)]
        return path(points,ink,1.6)
    bits=[int(c) for c in "10100101"]
    for x,title in ((29,"UART  /  8N1"),(345,"SPI  /  MODE 0"),(656,"I²C  /  WRITE")):
        out.append(txt(x,493,title,15,"primary",weight=600))
    out += [txt(29,519,"TX",12),digital(67,520,[1,0]+bits[::-1]+[1,1],222,"amber"),
            txt(29,547,"start · 0xA5 · stop",12),
            txt(345,518,"CLK",12),digital(389,518,[0,1]*8,222,"blue"),
            txt(345,546,"MOSI",12),digital(389,546,bits,222,"cyan"),
            txt(656,518,"SCL",12),digital(698,518,[0,1]*9,226,"blue"),
            txt(656,546,"SDA",12),digital(698,546,[0,1,1,1,1,0,0,0,0],226,"copper")]
    for x in (66,389,698):
        out.append(f'<g data-motion-only="true">{line(x,501,x,550,"ivory",.7)}<animateTransform attributeName="transform" type="translate" values="0 0;219 0;219 0" keyTimes="0;.85;1" dur="11s" repeatCount="indefinite"/></g>')
    return frame("morph","MORPH   /   Silicon cross-section","PHYSICAL DESIGN   /   IHP SG13CMOS5L",
                 "CI 44727701671   ·   TOP-CELL ROUTES   ·   VERTICAL SPACING ILLUSTRATIVE","".join(out),h=611)


def drst():
    values=OBS["drst"]
    out=[label(28,88,"TARGET ERROR VS. ESTIMATED RISK","violet"),grid(67,110,385,116),
         label(493,88,"SELECTIVE PREDICTION","cyan"),grid(533,110,353,116,4,3)]
    for risk,error in values["risk_error_percentiles"]:
        out.append(dot(67+risk*3.85,226-error*1.16,2.65,"violet",'opacity=".72"'))
    out += [line(67,226,452,110,"violet",1,'opacity=".45" stroke-dasharray="4 5"'),
            txt(65,247,"0",12,"neutral"),txt(452,247,"100",12,"neutral",anchor="end"),txt(260,247,"risk percentile",13,"secondary",anchor="middle"),
            txt(56,117,"100",11,"neutral",anchor="end"),txt(56,227,"0",11,"neutral",anchor="end")]
    vals=values["selective"]; points=[]
    for coverage,mae in vals:
        x=533+(coverage-.25)*470.67
        y=226-mae*10
        points.append((x,y))
        out += [txt(x,247,f"{coverage:.0%}",12,"secondary",anchor="middle"),dot(x,y,4,"cyan"),txt(x,y-10,f"{mae:.2f}",13,"cyan",anchor="middle")]
    out += [path(points,"cyan",2.2),pulse(points,"ivory",11),label(912,174,"MAE","neutral","end")]
    out += [f'<g data-motion-only="true">{line(70,112,70,225,"violet",1.2)}<animateTransform attributeName="transform" type="translate" values="0 0;378 0;378 0" keyTimes="0;.8;1" dur="15s" repeatCount="indefinite"/></g>']
    out.extend([line(28,260,930,260),label(28,283,"DANN CONTROL   /   ARCHITECTURAL VIEW","violet"),
                label(622,283,"ILLUSTRATIVE EMBEDDING","blue")])
    layers=[[(45,317),(45,339),(45,361)],[(140,313),(140,335),(140,357),(140,379)],[(233,328),(233,358)]]
    for inputs,outputs in zip(layers,layers[1:]):
        for start in inputs:
            for end in outputs:
                out.append(line(*start,*end,"border"))
    for pts in layers:
        for x,y in pts:
            out.append(dot(x,y,4.3,"violet"))
    for end,y,name in ((layers[-1][0],317,"Task prediction"),(layers[-1][1],365,"Domain discriminator")):
        connection=[end,(266,end[1]),(290,y),(310,y)]
        out.extend([path(connection,"violet",1.25),pulse(connection,"cyan",5,y/100),
                    txt(325,y+5,name,16,"primary",sans=True)])
    out += [pulse([layers[0][1],layers[1][2],layers[-1][1]],"cyan",7,1)]
    rng=random.Random(872)
    for ink,cx,cy in (("blue",694,339),("violet",772,345)):
        for _ in range(40):
            k=rng.gauss(0,1);j=rng.gauss(0,1)
            out.append(dot(cx+24*k+9*j,cy-8*k+12*j,2.4,ink,'opacity=".7"'))
    out.extend([txt(635,386,"source",12,"blue"),txt(805,386,"target",12,"violet")])
    return frame("drst","Adaptive-DRST","MODEL RELIABILITY   /   TRANSFER STUDY",
                 "TOP  MEASURED EFFLUENT TRANSFER   ·   BOTTOM  DOMAIN-ADVERSARIAL CONTROL","".join(out),h=432)


def qselect():
    data=OBS["qselect"]
    selected=data["selected"]
    out=[label(28,90,"INPUT FEATURE SPACE"),label(387,90,"LOCKED QAOA SUBSET","violet"),label(666,90,"HELD-OUT F1","cyan")]
    for i,f in enumerate(data["features"]):
        col,row=i%7,i//7
        x,y=41+33*col,121+22*row
        chosen=f in selected
        out.append(rect(x-5,y-5,10,10,"violet" if chosen else "graphite","violet" if chosen else "border"))
        if chosen:
            target=selected.index(f); end_y=124+30*target
            points=[(x+7,y),(267+6*target,y),(323+6*target,end_y),(377,end_y)]
            out.extend([path(points,"violet",1.1,more='opacity=".65"'),pulse(points,"ivory",7,target*1.6)])
    for i,f in enumerate(selected):
        y=124+30*i
        out.extend([dot(381,y,3,"violet"),txt(397,y+5,f,17,"primary"),line(396,y+12,566,y+12,"graphite")])
    for i,method in enumerate(("All-42","QAOA-4","MI-4")):
        y=132+38*i
        value=data["test_f1"][method]
        ink="violet" if i==1 else "cyan"
        out.extend([txt(666,y-6,method,14),txt(924,y-6,f"{value:.4f}",14,ink,anchor="end"),
                    rect(666,y,258,4,"graphite"),rect(666,y,round(258*value,2),4,ink)])
    return frame("qselect","Q-CyberSelect","DEFENSIVE CLASSIFICATION   /   UNSW-NB15",
                 "42 INPUTS   ·   4 SELECTED   ·   90.48% REDUCTION","".join(out))


def shield():
    out=[label(28,89,"UNTRUSTED INPUT","cyan"),label(330,89,"PARALLEL ANALYSIS","blue"),label(683,89,"REPORT OUTPUT","violet")]
    for i,width in enumerate((148,102,128,69)):
        out += [rect(32,118+i*17,width,3,"muted" if i==0 else "border")]
    for y,name in [(120,"Rule-based analysis"),(187,"Model-based analysis")]:
        pts=[(195,155),(259,155),(285,y+7),(316,y+7)]
        out += [path(pts,"blue"),pulse(pts,"cyan",8,y/50),rect(317,y-12,205,39,"surface","border"),
                txt(419,y+12,name,16,"primary",sans=True,anchor="middle"),
                path([(522,y+7),(558,y+7),(587,155),(617,155)],"violet")]
    out += [rect(617,138,34,34,"surface","violet"),txt(634,161,"Σ",21,"violet",anchor="middle"),
            line(652,155,677,155,"violet"),txt(685,137,"Threat assessment",20,"primary",sans=True,weight=600),
            txt(685,165,"Risk score",15,"secondary"),txt(685,188,"Category + explanation",15,"secondary"),
            label(30,228,"PROMPT TEXT"),label(315,228,"SCANNER DESIGN"),label(685,228,"ANALYST REVIEW")]
    return frame("shield","Prompt Shield","DEFENSIVE SYSTEMS   /   SCANNER",
                 "ARCHITECTURAL VIEW   ·   RESEARCH PROTOTYPE","".join(out),h=279)


def hawkes():
    bins=OBS["hawkes"]["bins"]
    out=[label(28,87,"BTCUSDT   /   TRADE CANDLES","cyan"),label(623,87,"L1 ORDER-FLOW IMBALANCE","blue"),
         grid(76,104,488,127,6,3),grid(625,108,291,43,6,2),grid(625,188,291,44,6,2)]
    prices=[v for _,c,_,_ in bins if c for v in c]
    lo,hi=min(prices),max(prices)
    y=lambda price:231-127*(price-lo)/(hi-lo)
    for j,(_,c,_,_) in enumerate(bins):
        if not c:
            continue
        o,h,l,cl=c
        x=76+j*488/(len(bins)-1)
        ink="positive" if cl>o else ("negative" if cl<o else "neutral")
        out += [line(x,y(h),x,y(l),ink,1),rect(x-2.35,min(y(cl),y(o)),4.7,max(1,abs(y(cl)-y(o))),ink)]
    out += [txt(65,112,f"{hi:.0f}",12,"secondary",anchor="end"),txt(65,231,f"{lo:.0f}",12,"secondary",anchor="end"),
            txt(76,249,"0 s",12),txt(564,249,"capture time / s",12,anchor="end")]
    out.append(f'<g transform="translate(73 101)" data-motion-only="true"><rect width="0" height="132" fill="{C["void"]}"><animate attributeName="x" values="0;492" dur="3.4s" fill="freeze"/><animate attributeName="width" values="492;0" dur="3.4s" fill="freeze"/></rect></g>')
    ofi=[v[2] for v in bins]; kernel=[v[3] for v in bins]
    ofi_points=[(625+i*291/(len(ofi)-1),129.5-v/max(abs(n) for n in ofi)*21) for i,v in enumerate(ofi)]
    lam_points=[(625+i*291/(len(kernel)-1),232-(v-min(kernel))/(max(kernel)-min(kernel))*42) for i,v in enumerate(kernel)]
    out += [path(ofi_points,"blue",1.5),path(lam_points,"amber",1.5),pulse(lam_points,"ivory",12),
            label(623,177,"BUY INTENSITY   /   DEMO KERNEL","amber"),txt(916,249,"10-second bins",12,anchor="end")]
    return frame("hawkes","Hawkes–OFI","MARKET MICROSTRUCTURE   /   CAPTURE 04",
                 "HISTORICAL TRADES + BOOK UPDATES   ·   INTENSITY PARAMETERS ILLUSTRATIVE","".join(out))


def tails():
    out=[label(28,88,"ILLUSTRATIVE HEAVY-TAILED RETURNS","violet"),label(576,88,"EMPIRICAL ASYMMETRY","cyan"),grid(43,106,459,124)]
    def xy(x):
        return (43+(x+5)*45.9,230-112*(1+x*x/3)**-2)
    curve=[xy(-5+i/14) for i in range(141)]
    tail=[xy(-5+i/14) for i in range(43)]
    out.extend([path([(tail[0][0],230)]+tail+[(tail[-1][0],230),(tail[0][0],230)],"none",0,fill="copper"),
                path(curve,"violet",2),line(*xy(-2),xy(-2)[0],230,"amber",1.5),label(113,170,"TAIL CUT","amber"),
                txt(43,247,"−5",12),txt(273,247,"standardized return",12,anchor="middle"),txt(502,247,"+5",12,anchor="end")])
    # Class counts are the published result, not fabricated time ordering.
    for i,(name,n,ink) in enumerate([("Left heavier",52,"amber"),("Symmetric",117,"cyan"),("Right heavier",19,"violet")]):
        y=125+39*i
        out.extend([txt(578,y,name,15,"primary",sans=True),txt(924,y,str(n),17,ink,anchor="end"),
                    rect(578,y+8,346,4,"graphite"),rect(578,y+8,round(346*n/188,2),4,ink)])
    out += [pulse(curve[:60],"ivory",10),txt(578,246,"188 rolling 120-month windows",13)]
    # Hill estimates on a seeded Pareto sample illustrate finite-threshold variation.
    rng=random.Random(298)
    magnitudes=sorted((rng.paretovariate(3) for _ in range(380)),reverse=True)
    estimates=[]
    for k in range(8,91):
        alpha=k/sum(math.log(v/magnitudes[k]) for v in magnitudes[:k])
        estimates.append(alpha)
    low,high=min(estimates+[3.0]),max(estimates+[3.0])
    def hill_y(alpha):
        return 344-(alpha-low)*57/(high-low)
    trace=[(450+i*5.7,hill_y(alpha)) for i,alpha in enumerate(estimates)]
    out += [line(28,263,930,263),label(28,289,"HILL THRESHOLD DIAGNOSTIC","amber"),
            txt(28,321,"α̂(k) = k / Σ log[Xᵢ / Xₖ₊₁]",18,"primary"),
            txt(28,347,"Seeded Pareto sample  ·  true α = 3",13),
            grid(450,281,467,68,5,2),line(450,hill_y(3),917,hill_y(3),"muted",1,'stroke-dasharray="3 5"'),
            path(trace,"amber",1.6),pulse(trace,"ivory",11),txt(450,368,"k = 8",12),txt(917,368,"90 upper order statistics",12,anchor="end")]
    return frame("tails","Real-Return Tail Index","EXTREME VALUES   /   MONTHLY S&P 500",
                 "DENSITY AND HILL CURVE ILLUSTRATIVE   ·   ASYMMETRY COUNTS EMPIRICAL","".join(out),h=416)


def greeks():
    out=[label(27,88,"GBM TRAJECTORIES","cyan"),label(361,88,"SYNTHETIC VOLATILITY SURFACE","violet"),label(693,88,"DIGITAL DELTA RMSE","amber"),
         grid(34,110,273,106,4,4)]
    rng=random.Random(142)
    tracks=[]
    for _ in range(16):
        p=100.
        track=[p]
        for j in range(48):
            p*=math.exp((.02-.5*.2**2)/48+.2*math.sqrt(1/48)*rng.gauss(0,1))
            track.append(p)
        tracks.append(track)
    low=min(map(min,tracks));high=max(map(max,tracks))
    for i,track in enumerate(tracks):
        coords=[(34+j*273/48,216-(v-low)/(high-low)*106) for j,v in enumerate(track)]
        ink="cyan" if i%4==0 else "blue"
        out += [path(coords,ink,1,more='opacity=".67"')]
        if i in (1,10):
            out.append(pulse(coords,"ivory",9,i/2))
    def projected(i,j,angle):
        moneyness=(i-7)/7
        tenor=j/10
        sigma=.17+.13*(moneyness-.17)**2*math.exp(-tenor)+.025*tenor
        x,y=95*moneyness,76*(tenor-.5)
        a=math.radians(angle)
        return (500+x*math.cos(a)-y*math.sin(a),
                210+(x*math.sin(a)+y*math.cos(a))*.31-(sigma-.17)*430)
    def mesh_line(nodes,ink):
        states=[]
        for angle in (16,38,16,-6,16):
            states.append("M"+" L".join("%.2f,%.2f"%projected(i,j,angle) for i,j in nodes))
        animation='<animate attributeName="d" values="'+";".join(states)+'" dur="18s" repeatCount="indefinite"/>'
        return f'<path d="{states[0]}" fill="none" stroke="{C[ink]}" stroke-width="1.2">{animation}</path>'
    for i in range(15):
        out.append(mesh_line([(i,j) for j in range(11)],"violet"))
    for j in range(11):
        out.append(mesh_line([(i,j) for i in range(15)],"blue"))
    out += [txt(34,241,"S₀ = 100  ·  σ = 0.20",13),txt(370,241,"moneyness × tenor   /   smile study",13)]
    for i,(name,key) in enumerate([("Pathwise AD","PathwiseAD"),("Likelihood ratio","LRM")]):
        y=122+i*55
        val=OBS["greeks"]["digital_delta_rmse"][key]
        out += [txt(694,y,name,15,"secondary",sans=True),txt(694,y+25,f"{val:.7f}",22,"amber" if i==0 else "cyan",weight=600)]
    out += [txt(694,238,"30 benchmark replicates",13)]
    out += [line(27,260,932,260),label(27,285,"PATHWISE AD   /   EUROPEAN CALL","cyan")]
    for x,title,sub in ((28,"Spot S₀","seed derivative"),(255,"Terminal Sₜ","GBM reparameterization"),
                        (488,"max(Sₜ − K, 0)","payoff"),(734,"Discount + mean","sample sensitivity")):
        out += [rect(x,304,182,43,"surface","border"),txt(x+91,331,title,17,"primary",sans=True,anchor="middle"),
                txt(x+91,369,sub,12,anchor="middle")]
    for a,b in ((210,255),(437,488),(670,734)):
        edge=[(a,326),(b,326)]
        out.extend([path(edge,"cyan"),pulse(edge,"ivory",5,a/250)])
    return frame("greeks","Monte Carlo Greeks","NUMERICAL METHODS   /   ESTIMATOR SELECTION",
                 "ILLUSTRATIVE PATHS + VOLATILITY SURFACE   ·   PUBLISHED RMSE","".join(out),h=420)


def freeze(source):
    root=ET.fromstring(source)
    for parent in root.iter():
        for child in list(parent):
            if child.tag.rsplit("}",1)[-1] in {"animate","animateMotion","animateTransform","set"} or child.get("data-motion-only"):
                parent.remove(child)
    return ET.tostring(root,encoding="unicode")


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    for renderer in (morph,drst,qselect,shield,hawkes,tails,greeks):
        source=renderer()
        ET.fromstring(source)
        target=DEST/renderer.__name__
        target.with_suffix(".svg").write_text(source+"\n",encoding="utf-8", newline="\n")
        target.with_name(target.name+"-static.svg").write_text(freeze(source)+"\n",encoding="utf-8", newline="\n")


if __name__=="__main__":
    main()
