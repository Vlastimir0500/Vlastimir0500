"""Recompose the project instruments for narrow README viewports."""
from xml.etree import ElementTree as ET

from generate_projects import (
    C, DEST, NS, OBS, PROJECTS, XLINK, dot, freeze, line, path, pulse, rect, txt,
)

WIDTH = 380


def caption(y, text, ink="cyan"):
    return txt(16, y, text, 13, ink, weight=600)


def window(x, y, width, crop):
    """Window into original geometry. One source group serves every view."""
    left, top, sw, sh = crop
    return (f'<svg x="{x}" y="{y}" width="{width}" height="{width*sh/sw:.2f}" '
            f'viewBox="{left} {top} {sw} {sh}" overflow="hidden">'
            '<use xlink:href="#desktop"/></svg>')


def original(project_id):
    source = ET.parse(DEST / f"{project_id}.svg").getroot()
    group = ET.Element(f"{{{NS}}}g", {"id": "desktop"})
    for child in source:
        if child.tag not in (f"{{{NS}}}title", f"{{{NS}}}desc"):
            group.append(child)
    return "<defs>" + ET.tostring(group, encoding="unicode") + "</defs>"


def make(project_id, title, domain, accent, height, marks, footer, uses_original=True):
    project = PROJECTS[project_id]
    source = original(project_id) if uses_original else ""
    footer_y = height-15
    status = ""
    for i, state in enumerate(("INITIALIZING MODULE", "LOADING ARCHITECTURE", "RENDERING SYSTEM")):
        status += (f'<g opacity="0"><set attributeName="opacity" to="1" begin="{i}s" dur="1s"/>'
                   + txt(364, footer_y, state, 11, accent, anchor="end") + '</g>')
    status += ('<g><set attributeName="opacity" to="0" begin="0s" dur="3s"/>'
               + txt(364, footer_y, "PROJECT READY", 11, accent, anchor="end") + '</g>')
    title_el = ET.Element("title")
    title_el.text = project["name"]
    desc = ET.Element("desc")
    desc.text = project["alt"]
    return (f'<svg xmlns="{NS}" xmlns:xlink="{XLINK}" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" role="img">'
            + ET.tostring(title_el, encoding="unicode") + ET.tostring(desc, encoding="unicode") + source
            + rect(.5, .5, 379, height-1, "void", "border") + rect(0, 0, 4, 62, accent)
            + txt(16, 22, domain, 12, accent) + txt(16, 50, title, 23, "primary", sans=True, weight=650)
            + line(16, 64, 364, 64) + "".join(marks) + line(16, height-33, 364, height-33)
            + txt(16, footer_y, footer, 11, "neutral") + status + "</svg>")


def morph():
    marks = [caption(88, "ROUTED TOP CELL", "amber"),
             window(15, 96, 350, (26, 101, 549, 311)),
             txt(16, 311, "GDSII 8/10/30/50 · spacing illustrative", 13),
             line(16, 328, 364, 328), caption(353, "CAPTURE / COMPILE / REPLAY", "blue"),
             window(16, 363, 348, (606, 99, 327, 119)),
             caption(515, "PULSE LINK / SPECIFIED PIN EDGES"),
             window(16, 526, 348, (607, 257, 327, 107)),
             line(16, 653, 364, 653), caption(679, "SERIAL TIMING STUDIES", "amber"),
             txt(16, 702, "Schematic timing · normalized units", 13),
             window(16, 715, 319, (25, 477, 286, 77)),
             window(16, 804, 319, (341, 477, 284, 77)),
             window(16, 895, 319, (652, 477, 284, 77))]
    return make("morph", "MORPH", "PHYSICAL DESIGN  /  IHP SG13CMOS5L", "amber", 1035, marks, "GDSII + TIMING")


def drst():
    marks = [caption(89, "RISK VS. TARGET ERROR", "violet"),
             txt(16, 110, "Percentile ranks · measured effluent transfer", 12),
             window(12, 119, 355, (27, 102, 435, 151)),
             caption(272, "SELECTIVE PREDICTION"),
             txt(16, 292, "Mean absolute error by retained coverage", 13),
             window(13, 303, 353, (508, 102, 407, 150)),
             line(16, 447, 364, 447), caption(471, "DOMAIN-ADVERSARIAL CONTROL", "violet"),
             window(13, 479, 354, (27, 302, 474, 83)),
             caption(566, "ILLUSTRATIVE EMBEDDING", "blue"),
             window(35, 574, 305, (615, 298, 255, 96))]
    return make("drst", "Adaptive-DRST", "MODEL RELIABILITY  /  TRANSFER", "violet", 740, marks, "TRANSFER STUDY")


def qselect():
    data = OBS["qselect"]
    selected = data["selected"]
    marks = [caption(89, "42 INPUTS", "blue"), txt(229, 89, "QAOA SUBSET", 13, "violet", weight=600)]
    for i, name in enumerate(data["features"]):
        x, y = 23+i%7*18, 113+i//7*20
        chosen = name in selected
        marks.append(rect(x-4, y-4, 8, 8, "violet" if chosen else "graphite", "violet" if chosen else "border"))
        if chosen:
            j = selected.index(name)
            ey = 121+j*30
            route = [(x+5, y), (147+j*5, y), (189+j*5, ey), (218, ey)]
            marks.extend([path(route, "violet", 1.1), pulse(route, "ivory", 7, j*1.6)])
    for i, name in enumerate(selected):
        y = 121+i*30
        marks.extend([dot(219, y, 3, "violet"), txt(229, y+5, name, 15, "primary")])
    marks += [line(16, 239, 364, 239), caption(266, "HELD-OUT F1"),
              window(16, 279, 348, (660, 105, 271, 119))]
    return make("qselect", "Q-CyberSelect", "DEFENSIVE CLASSIFICATION  /  UNSW-NB15", "violet",
                487, marks, "FEATURE SELECTION")


def shield():
    marks = [caption(90, "UNTRUSTED PROMPT", "cyan")]
    for i, width in enumerate((137, 105, 119)):
        marks.append(rect(17, 106+i*9, width, 2, "muted" if i == 0 else "border"))
    for x, name in [(97, "Rule-based"), (282, "Model-based")]:
        ingress = [(166, 117), (191, 117), (191, 149), (x, 149), (x, 175)]
        egress = [(x, 221), (x, 243), (190, 243), (190, 269)]
        marks.extend([path(ingress, "blue", 1.3), pulse(ingress, "cyan", 7, x/93),
                      rect(x-79, 175, 158, 46, "surface", "border"),
                      txt(x, 204, name, 17, "primary", sans=True, anchor="middle"),
                      path(egress, "violet", 1.3), pulse(egress, "ivory", 8, x/80)])
    marks.extend([rect(172, 270, 36, 32, "surface", "violet"), txt(190, 293, "Σ", 20, "violet", anchor="middle"),
                  caption(335, "THREAT ASSESSMENT", "violet"),
                  txt(16, 362, "Risk score · category · explanation", 16, "primary", sans=True)])
    return make("shield", "Prompt Shield", "DEFENSIVE SYSTEMS  /  SCANNER", "blue", 425, marks, "SCANNER DESIGN", False)


def hawkes():
    marks = [caption(88, "BTCUSDT / HISTORICAL TRADES"),
             txt(16, 110, "Price in USDT · 10-second candles", 13),
             window(16, 122, 348, (73, 98, 495, 137))]
    prices = [x for _, candle, _, _ in OBS["hawkes"]["bins"] if candle for x in candle]
    marks += [txt(16, 240, f"Low {min(prices):,.2f}", 13),
              txt(364, 240, f"High {max(prices):,.2f}", 13, anchor="end"),
              line(16, 258, 364, 258), caption(285, "L1 ORDER-FLOW IMBALANCE", "blue"),
              window(16, 298, 347, (622, 101, 297, 55)),
              caption(393, "BUY INTENSITY / DEMO KERNEL", "amber"),
              window(16, 406, 347, (622, 182, 297, 55)),
              txt(16, 499, "Book and trade observations from capture 04.", 13),
              txt(16, 521, "Intensity parameters are illustrative.", 13)]
    return make("hawkes", "Hawkes–OFI", "MARKET MICROSTRUCTURE  /  CAPTURE 04", "cyan", 580, marks, "HISTORICAL CAPTURE")


def tails():
    marks = [caption(89, "ILLUSTRATIVE RETURN DENSITY", "violet"),
             window(15, 101, 350, (38, 99, 469, 152)),
             caption(245, "EMPIRICAL ASYMMETRY"),
             window(14, 257, 352, (572, 105, 357, 146)),
             line(16, 415, 364, 415), caption(443, "HILL THRESHOLD DIAGNOSTIC", "amber"),
             txt(16, 469, "Seeded Pareto sample · true α = 3", 14),
             window(16, 483, 348, (447, 275, 475, 79)),
             txt(16, 563, "k = 8", 13), txt(364, 563, "90 upper order statistics", 13, anchor="end")]
    return make("tails", "Real-Return Tail Index", "EXTREME VALUES  /  MONTHLY S&P 500", "cyan", 624, marks, "TAIL ESTIMATION")


def greeks():
    marks = [caption(89, "GBM TRAJECTORIES / ILLUSTRATIVE"), window(16, 103, 348, (26, 102, 291, 146)),
             caption(302, "ILLUSTRATIVE VOLATILITY SURFACE", "violet"),
             window(16, 314, 348, (354, 97, 313, 151)),
             line(16, 492, 364, 492), caption(519, "DIGITAL DELTA / PUBLISHED RMSE", "amber")]
    for x, name, key, tone in ((16, "Pathwise AD", "PathwiseAD", "amber"), (190, "Likelihood ratio", "LRM", "cyan")):
        marks += [txt(x, 549, name, 15, "secondary", sans=True),
                  txt(x, 578, f'{OBS["greeks"]["digital_delta_rmse"][key]:.7f}', 19, tone, weight=600)]
    marks += [txt(16, 605, "30 benchmark replicates", 13),
              line(16, 624, 364, 624), caption(652, "PATHWISE AD / EUROPEAN CALL")]
    nodes = [(16, 669, "Spot S₀"), (204, 669, "Terminal Sₜ"), (204, 734, "max(Sₜ − K, 0)"), (16, 734, "Discount + mean")]
    for x, y, name in nodes:
        marks += [rect(x, y, 160, 40, "surface", "border"), txt(x+80, y+25, name, 16, "primary", sans=True, anchor="middle")]
    for points in [[(176,689),(204,689)],[(284,709),(284,734)],[(204,754),(176,754)]]:
        marks += [path(points, "cyan", 1.5), pulse(points,"ivory",6,points[0][0]/200)]
    for head in [[(199,686),(203,689),(199,692)],[(281,729),(284,733),(287,729)],
                 [(181,751),(177,754),(181,757)]]:
        marks.append(path(head, "cyan", 1.2))
    return make("greeks", "Monte Carlo Greeks", "NUMERICAL METHODS  /  SENSITIVITY", "cyan", 832, marks, "ESTIMATOR STUDY")


def main():
    for renderer in (morph, drst, qselect, shield, hawkes, tails, greeks):
        source = renderer()
        ET.fromstring(source)
        for suffix, body in (("", source), ("-static", freeze(source))):
            target = DEST / f"{renderer.__name__}-mobile{suffix}.svg"
            target.write_text(body+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
