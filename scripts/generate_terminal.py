"""Build responsive instrument panels. SVG base geometry is a complete still frame."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/terminal"
THEME = json.loads((ROOT / "config/theme.json").read_text(encoding="utf-8"))
C = THEME["colors"]
PROFILE = json.loads((ROOT / "config/profile.json").read_text(encoding="utf-8"))
MOTION = THEME["motion"]
ARCH = ET.parse(ROOT / "config/arch-symbol.svg").getroot().find("{*}path").get("d")


def label(x, y, value, size=12, color="secondary", *, sans=False, weight=400, tracking=0):
    family = THEME["sans" if sans else "mono"]
    return (f'<text x="{x}" y="{y}" fill="{C[color]}" font-family="{family}" '
            f'font-size="{size}" font-weight="{weight}" letter-spacing="{tracking}">{escape(str(value))}</text>')


def rule(x, y, end, color="border"):
    return f'<path d="M{x} {y}H{end}" stroke="{C[color]}" fill="none"/>'


def icon(x, y, size):
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="22 16 168 168"><path fill="{C["blue"]}" d="{ARCH}"/></svg>'


def svg(w, h, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img"><title>{escape(title)}</title>'
            f'<rect width="{w}" height="{h}" fill="{C["void"]}"/>{body}</svg>\n')


def pulse(animated, duration):
    if not animated:
        return ""
    return f'<animate attributeName="opacity" values="1;.45;1" dur="{duration}s" repeatCount="indefinite"/>'


def masthead(w, animated, stamp):
    narrow = w < 600
    h = 144 if narrow else 103
    x = 20 if narrow else 30
    logo_size = 23 if narrow else 31
    title_y = 54 if narrow else 66
    body = label(x, 22 if narrow else 26, "00 / SYSTEM INITIALIZATION", 12, "cyan", tracking=1.6)
    body += icon(x, title_y - logo_size + 3, logo_size)
    body += label(x+logo_size+10, title_y, "◆ VLASTIMIR TERMINAL", 24 if narrow else 35, "primary", sans=True, weight=650)
    body += label(x, 77 if narrow else 89, "EVENT HORIZON SPECTRUM", 11, "secondary", tracking=2.2)
    col, line = (x, 100) if narrow else (665, 29)
    body += f'<circle cx="{col+4}" cy="{line-4}" r="3" fill="{C["cyan"]}">{pulse(animated, 3.6)}</circle>'
    body += label(col+14, line, "RESEARCH ARCHIVE / AVAILABLE", 12, "cyan")
    body += label(col, line+20, f'LAST SYNC  {stamp}', 12, "secondary")
    body += label(col, line+38, 'BUILD  ' + PROFILE["release"], 11, "muted")
    body += rule(0, h-2, w)
    glide = (f'<animate attributeName="x" values="-80;{w}" dur="{MOTION["scan_seconds"]}s" repeatCount="indefinite"/>' if animated else "")
    return svg(w,h,"Vlastimir Terminal — system initialization",
               body + f'<rect x="0" y="{h-3}" width="80" height="2" fill="{C["cyan"]}">{glide}</rect>')


def typed(id_, x, baseline, value, size, color, animated, start=0, duration=1, **kwargs):
    width = round(len(value)*size*.82)
    anim = (f'<animate attributeName="width" begin="0s" dur="{start+duration}s" values="0;0;{width}" '
            f'keyTimes="0;{start/(start+duration):.5f};1" fill="freeze"/>' if animated and start else
            f'<animate attributeName="width" from="0" to="{width}" dur="{duration}s" fill="freeze"/>' if animated else "")
    return (f'<defs><clipPath id="{id_}"><rect x="{x}" y="{baseline-size*1.2:.1f}" width="{width}" height="{size*1.5:.1f}">{anim}'
            f'</rect></clipPath></defs><g clip-path="url(#{id_})">{label(x,baseline,value,size,color,**kwargs)}</g>')


def intro(w, animated):
    narrow = w < 600
    x, h = (22, 240) if narrow else (28, 210)
    body = typed("cmd",x,30,"vlastimir@arch ~ $ whoami",14,"cyan",animated,duration=1.25)
    body += typed("name",x,80 if narrow else 88,"YO, I'M VLASTIMIR.",32 if narrow else 46,"primary",
                  animated,start=1.25,duration=1.5,sans=True,weight=650)
    if not narrow:
        body += rule(515,65,930)
        body += label(654,58,"IDENTITY / VLASTIMIR0500",13,"secondary",tracking=1)
    lines = (["Exploring the intersection of computation,",
              "mathematics, intelligence and physical reality.",
              "I build systems to investigate their limits,",
              "understand their behavior and discover",
              "what becomes possible beyond them."] if narrow else
             ["Exploring the intersection of computation, mathematics, intelligence and physical reality.",
              "I build systems to investigate their limits, understand their behavior and discover",
              "what becomes possible beyond them."])
    for i,line in enumerate(lines):
        y = (111 if narrow else 126) + i*24 + (7 if i >= (2 if narrow else 1) else 0)
        body += typed(f"line{i}",x,y,line,15 if narrow else 17,"secondary",animated,
                      start=2.6+i*.48,duration=.9,sans=True)
    return svg(w,h,"Identity — YO, I'M VLASTIMIR.",body)


def schematic(w, animated):
    compact = w < 600
    h = 144 if compact else 79
    stages = [("01","INITIALIZING MODULE"),("02","LOADING ARCHITECTURE"),
              ("03","RENDERING SYSTEM"),("04","PROJECT READY")]
    body = ""
    for i,(num,name) in enumerate(stages):
        col,row = (i%2,i//2) if compact else (i,0)
        x,y = 16+col*(w//(2 if compact else 4)), 20+row*65
        body += label(x,y,num,11,"muted",tracking=1)
        body += label(x,y+24,name,12 if compact else 14,"primary")
        body += rule(x,y+39,x+(w//(2 if compact else 4))-34)
        signal = (f'<animate attributeName="width" values="0;0;48;48" keyTimes="0;{.1+i*.16:.2f};{.20+i*.16:.2f};1" dur="5s" fill="freeze"/>' if animated else "")
        body += f'<rect x="{x}" y="{y+38}" width="48" height="2" fill="{C["cyan"]}">{signal}</rect>'
    return svg(w,h,"Project module reveal sequence",body)


def ending(w, animated):
    narrow = w < 600
    h = 207 if narrow else 210
    cx,cy = (w-45,139) if narrow else (w-160,94)
    body = '<defs><radialGradient id="em"><stop stop-color="#FFB454" stop-opacity=".4"/><stop offset=".22" stop-color="#E87838" stop-opacity=".13"/><stop offset="1" stop-color="#E87838" stop-opacity="0"/></radialGradient></defs>'
    body += f'<ellipse cx="{cx}" cy="{cy}" rx="90" ry="72" fill="url(#em)"/>'
    rng = random.Random(41)
    for i in range(80 if narrow else 188):
        angle = rng.uniform(0, math.tau)
        r = rng.uniform(9,82 if narrow else 165)
        depth = rng.uniform(.1,.82)
        a = angle + .20
        start = (cx+math.cos(a)*r,cy+math.sin(a)*r*.48)
        mid = (cx+math.cos(a+1)*r*.55,cy+math.sin(a+1)*r*.26)
        path = f'M{start[0]:.1f} {start[1]:.1f}Q{mid[0]:.1f} {mid[1]:.1f} {cx} {cy}'
        body += f'<path d="{path}" stroke="{C["copper"]}" stroke-opacity="{depth*.24:.2f}" fill="none" stroke-width=".6"/>'
        if animated:
            t = 6+ i%6
            body += (f'<circle r="{.6+depth:.2f}" fill="{C["amber"]}" opacity="{depth:.2f}">'
                     f'<animateMotion path="{path}" begin="-{rng.uniform(0,t):.2f}s" dur="{t}s" repeatCount="indefinite"/>'
                     f'<animate attributeName="opacity" values="0;{depth:.2f};0" begin="0s" dur="{t}s" repeatCount="indefinite"/></circle>')
        else:
            body += f'<circle cx="{start[0]:.1f}" cy="{start[1]:.1f}" r=".9" fill="{C["amber"]}" opacity="{depth:.2f}"/>'
    body += f'<circle cx="{cx}" cy="{cy}" r="3" fill="{C["ivory"]}"/>'
    x = 20 if narrow else 30
    body += label(x,32,"vlastimir@arch ~ $ cat philosophy.txt",13,"cyan")
    for i,line in enumerate(["The unknown is not a limit.","It is a computational problem."]):
        body += label(x,84+i*36,line,24 if narrow else 33,"ivory",sans=True,weight=550)
    body += label(x,177,"vlastimir@arch ~ $",14,"secondary")
    body += f'<rect x="{x+161}" y="165" width="8" height="15" fill="{C["cyan"]}">{pulse(animated,MOTION["cursor_seconds"])}</rect>'
    return svg(w,h,"The unknown is not a limit. It is a computational problem.",body)


def fragment(path, x, y, w, h):
    """Place a self-contained source SVG without relying on external image references."""
    part = ET.parse(path).getroot()
    part.set("x",str(x))
    part.set("y",str(y))
    part.set("width",str(w))
    part.set("height",str(h))
    return ET.tostring(part,encoding="unicode")


def consoles(animated):
    suffix = "" if animated else "-static"
    body = fragment(ROOT/f"assets/identity/portrait{suffix}.svg",0,0,162,149)
    body += icon(9,156,16) + typed("fetch",30,169,"$ fastfetch",12,"cyan",animated,duration=1.1)
    for i, line in enumerate(["Vlastimir", "Arch-inspired terminal", "Python / RTL / ML"]):
        body += label(10,192+i*18,line,12,"primary" if i==0 else "secondary")
    for i,key in enumerate(["blue","cyan","violet","copper","amber","ivory"]):
        body += f'<rect x="{10+i*19}" y="242" width="16" height="4" fill="{C[key]}"/>'
    left = svg(162,260,"Vlastimir — avatar reconstruction and identity console",body)
    right = svg(162,260,"Market observations and public GitHub activity",
                fragment(ROOT/f"assets/markets/market{suffix}.svg",0,0,162,118)
                +fragment(ROOT/f"assets/activity/dashboard{suffix}.svg",0,118,162,142))
    for name,raw in [("identity-console",left),("intelligence-console",right)]:
        (OUT/f"{name}{suffix}.svg").write_text(raw,encoding="utf-8",newline="\n")
    avatar = fragment(ROOT/f"assets/identity/portrait{suffix}.svg",0,0,169,142)
    ident = avatar + icon(183,18,18) + typed("fetch",209,34,"$ fastfetch",14,"cyan",animated)
    ident += label(184,66,"Vlastimir",23,"primary",sans=True,weight=650)
    ident += label(184,93,"Arch-inspired",15,"secondary")
    ident += label(184,116,"Python / RTL / ML",15,"secondary")
    pair = (fragment(ROOT/f"assets/markets/market{suffix}.svg",5,2,192,145)
            +fragment(ROOT/f"assets/activity/dashboard{suffix}.svg",200,2,194,145))
    for name,body in [("identity-console",ident),("intelligence-console",pair)]:
        (OUT/f"{name}-mobile{suffix}.svg").write_text(svg(400,149,name,body),encoding="utf-8",newline="\n")


def generate():
    OUT.mkdir(exist_ok=True,parents=True)
    ET.register_namespace("","http://www.w3.org/2000/svg")
    ET.register_namespace("xlink","http://www.w3.org/1999/xlink")
    snapshot = json.loads((ROOT/"data/activity.json").read_text(encoding="utf-8"))
    stamp = snapshot["last_success"][:16].replace("T"," ") + " UTC"
    for animated in (True,False):
        consoles(animated)
        for w,form in [(THEME["layout"]["width"],""),(THEME["layout"]["mobile_width"],"-mobile")]:
            for name,func in [("masthead",masthead),("intro",intro),("modules",schematic),("singularity",ending)]:
                content = func(w,animated,stamp) if name=="masthead" else func(w,animated)
                path = OUT/f'{name}{form}{"" if animated else "-static"}.svg'
                path.write_text(content,encoding="utf-8",newline="\n")


if __name__ == "__main__":
    generate()
