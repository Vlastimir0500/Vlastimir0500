"""Compose the public README from verified project metadata and the last good observations."""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

from generate_terminal import generate as generate_terminal

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))


def still(path):
    p = Path(path)
    return str(p.with_suffix(".png") if p.suffix == ".gif" else p.with_name(p.stem+"-static.svg")).replace("\\","/")


def mobile_path(path):
    p = Path(path)
    return p.with_name(p.stem+"-mobile"+p.suffix).as_posix()


def picture(path, alt, *, mobile=False, width=None):
    """Keep separate motion and viewport choices in native README picture elements."""
    tags = ["<picture>"]
    if mobile:
        small = mobile_path(path)
        tags += [f'  <source media="(max-width: 767px) and (prefers-reduced-motion: reduce)" srcset="{still(small)}">',
                 f'  <source media="(max-width: 767px)" srcset="{small}">']
    tags.append(f'  <source media="(prefers-reduced-motion: reduce)" srcset="{still(path)}">')
    size = f' width="{width}"' if width else ''
    tags += [f'  <img src="{path}"{size} alt="{html.escape(alt,quote=True)}">',"</picture>"]
    return "\n".join(tags)


def section(number, name, anchor):
    return f'<a name="{anchor}"></a>\n\n## {number:02d} / {name}'


def safe_text(value):
    # Public commit subjects may contain Markdown, autolinks, multiline text or HTML.
    text = " ".join(str(value).split())
    return re.sub(r"([\\\[\]()*_~|#<>!&\x60])",lambda m:f"&#{ord(m[1])};",text)


def source_link(label, url):
    if not url.startswith("https://github.com/") or any(c in url for c in "\r\n \t<>()"):
        raise ValueError("Untrusted event URL")
    return f"[{safe_text(label)}]({url})"


def project(p):
    image = picture(p["asset"],p["alt"],mobile=True,width="100%")
    links = [f'[Repository]({p["url"]})', f'[Evidence]({p["source"]})']
    for ref in p.get("sources",[]):
        if ref["url"] not in {p["url"],p["source"]}:
            links.append(f'[{ref["label"]}]({ref["url"]})')
    return "\n\n".join([f'### {p["name"]}',image,f'*{p["domain"]}* · {p["description"]}',p["architecture"],
                        f'**Reported result.** {p["result"]}',f'**Status.** {p["status"]}'," · ".join(links)])


def tree(projects):
    routes = [("hardware","hardware"),("intelligence","intelligence"),("security","security"),
              ("quantitative","quantitative")]
    rows = ["vlastimir@arch ~ $ tree ~/research", "research/"]
    for key,title in routes:
        rows.append(f"├── {title}/")
        members = [p for p in projects if p["category"]==key]
        for i,p in enumerate(members):
            repo = p["url"].rstrip("/").rsplit("/",1)[-1]
            twig = "└──" if i==len(members)-1 else "├──"
            rows.append(f'│   {twig} <a href="{html.escape(p["url"])}">{html.escape(repo)}/</a>')
    rows.append('└── <a href="#mathematics">mathematics/</a>')
    return "<pre>"+"\n".join(rows)+"</pre>"


def build():
    profile = read("config/profile.json")
    projects = read("config/projects.json")["projects"]
    activity = read("data/activity.json")
    market = read("data/markets.json")
    layout = read("config/theme.json")["layout"]
    art = "assets/terminal/"
    def panel(name,alt):
        return picture(art+name+".svg",alt,mobile=True,width="100%")
    nav = "[Research](#research)　/　[Systems](#hardware)　/　[Markets](#quantitative)　/　[Mathematics](#mathematics)　/　[Archive](#archive)"
    hero = '<p align="center">\n' + "\n".join([
        picture(art+"identity-console.svg","Dotted GitHub avatar and Arch-inspired identity terminal",mobile=True),
        picture("assets/astrophysics/singularity.gif","VLASTIMIR — rotating accretion disk and black-hole shadow. Illustrative optics.",width=str(layout["hero_width"])),
        picture(art+"intelligence-console.svg","ECB reference-rate observations and GitHub research activity",mobile=True)]) + '\n</p>'
    latest = market["history"][-1]["date"] if market.get("history") else None
    as_of = f"Observations dated {latest}." if latest else "Awaiting published observations."
    if market.get("stale"):
        as_of += " The provider refresh is stale."
    calendar = activity["calendar"]["days"]
    repos = activity["repos"]
    total_stars = sum(repo["stars"] for repo in repos)
    total_forks = sum(repo["forks"] for repo in repos)
    achievements = (activity.get("achievements") or {}).get("names",[])
    awards = ", ".join(safe_text(name) for name in achievements)
    stats = (f"{len(repos)} public repositories · {total_stars} received stars · {total_forks} forks. "
             f"GitHub recorded {sum(calendar.values())} contributions from {min(calendar)} through {max(calendar)}.")
    sync_state = "Last successful GitHub snapshot" if activity.get("stale") else "GitHub data synchronized"
    parts = [
        "<!-- Generated by scripts/build_readme.py. Edit config/ and scripts/ to publish changes. -->",
        panel("masthead","Vlastimir Terminal — system initialization and last successful GitHub data synchronization"),
        picture("assets/markets/ticker.svg","ECB foreign exchange reference rates and changes from the previous observation",mobile=True,width="100%"),
        nav,hero,
        f"{as_of} The ticker compares consecutive ECB reference rates, quoted in foreign currency per euro. [Observations](data/markets.json) · [Source](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) · [Reuse terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)",
        section(1,"Identity","identity"),panel("intro","YO, I'M VLASTIMIR. Exploring the intersection of computation, mathematics, intelligence and physical reality. I build systems to investigate their limits, understand their behavior and discover what becomes possible beyond them."),
        section(2,"Featured research","research"),
        panel("modules","Initializing module, loading architecture, rendering system, project ready"),
        "Three questions run through this archive.",
        "- [How much protocol behavior can a tiny chip carry in instruction memory?](#hardware)\n"
        "- [Does a risk score still track prediction error after the water source changes?](#intelligence)\n"
        "- [How much explanatory power survives on a held-out market capture?](#quantitative)",
    ]
    for number,title,anchor,category in [(3,"Hardware architecture","hardware","hardware"),(4,"Computational intelligence","intelligence","intelligence"),
                                    (5,"Cybersecurity","security","security"),(6,"Quantitative systems","quantitative","quantitative")]:
        parts.append(section(number,title,anchor))
        parts += [project(p) for p in projects if p["category"]==category]
    parts.extend([
        section(7,"Mathematical topology","mathematics"),
        picture("assets/mathematics/atlas.gif","Seven mathematical studies, including a turning Möbius band, Klein immersion, tesseract, Lorenz flow, Mandelbulb, hyperbolic geodesics and curved grid",width="100%"),
        "A half-turn identifies the two ends of the Möbius band. Follow either edge through a full circuit to reach the opposite side of the original rectangle. The Klein immersion crosses itself when drawn in three dimensions.",
        "The tesseract projects a four-dimensional cube. The Lorenz trajectory follows a nonlinear flow, and the Mandelbulb uses a power iteration. The Poincaré disk shows hyperbolic geodesics. Flamm’s surface embeds a spatial slice of Schwarzschild geometry. [Full-size atlas](assets/mathematics/atlas.gif) · [Mathematical renderer](scripts/generate_topology.py)",
        section(8,"Research filesystem","archive"),tree(projects),
        "### Package inventory",
        "\x60vlastimir@arch ~ $ pacman -Q --research\x60 · A fictional terminal command for the tools used in these repositories.",
        "| Package | Research application |\n| --- | --- |\n"+"\n".join(
            f'| \x60{name}\x60 | [{desc}]({next(p["url"] for p in projects if p["id"]==pid)}) |'
            for name,desc,pid in profile["inventory"]),
        section(9,"Contribution telemetry","telemetry"),
        picture("assets/activity/activity.svg","Public GitHub activity distribution, repository languages, stars and forks",mobile=True,width="100%"),
        stats,
        f'{sync_state} {activity["last_success"][:16].replace("T"," ")} UTC. [Snapshot and calendar scope](data/activity.json)',
        f'[GitHub achievements]({profile["github"]}?tab=achievements)' + (f' · {awards}' if awards else ''),
        "### Research intelligence feed",
    ])
    feed = []
    for kind, records in [("Commit",activity["commits"][:4]),("Release",activity["releases"][:2])]:
        for event in records:
            feed.append((event["date"],f'- \x60{event["date"][:10]}\x60  {kind} · {safe_text(event["repo"])} · {source_link(event["title"],event["url"])}'))
    parts.append("\n".join(line for _,line in sorted(feed,reverse=True)) or "No public events in the captured interval.")
    parts += [section(10,"The singularity","singularity"),
              panel("singularity","The unknown is not a limit. It is a computational problem."),
              f'[GitHub]({profile["github"]}) · [Portfolio]({profile["portfolio"]}) · [Research repositories]({profile["github"]}?tab=repositories) · [Build notes](docs/ENGINEERING.md)']
    return "\n\n".join(parts)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Check Markdown without rewriting files")
    args = parser.parse_args()
    target = ROOT/"README.md"
    content = build()
    if args.check:
        if target.read_text(encoding="utf-8")!=content:
            raise SystemExit("README is out of date")
    else:
        generate_terminal()
        target.write_text(content,encoding="utf-8",newline="\n")


if __name__=="__main__":
    main()
