"""Check generated assets, local references, motion alternatives and the README payload."""
import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SVG = "{http://www.w3.org/2000/svg}"
MOTION = {"animate","animateTransform","animateMotion","set"}


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.media, self.links, self.anchors = set(), set(), set()

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag in ("img","source"):
            self.media.add(attr.get("src") or attr["srcset"])
        if tag=="img" and not attr.get("alt"):
            raise ValueError("Missing image description")
        if tag=="a" and "name" in attr:
            self.anchors.add(attr["name"])
        if tag=="a" and "href" in attr:
            self.links.add(attr["href"])


def check_svg(path):
    tree = ET.parse(path)
    root = tree.getroot()
    if root.tag!=SVG+"svg" or not root.get("viewBox"):
        raise ValueError(f"Invalid SVG canvas in {path}")
    ids = set()
    references = set()
    motion = False
    for node in root.iter():
        kind = node.tag.split("}")[-1]
        motion |= kind in MOTION
        if kind in {"script","foreignObject","iframe"}:
            raise ValueError(f"External content in {path}")
        for key,value in node.attrib.items():
            if key=="id":
                if value in ids:
                    raise ValueError(f"Duplicate SVG ID {value} in {path}")
                ids.add(value)
            if key.split("}")[-1]=="href":
                if value.startswith("#"):
                    references.add(value[1:])
                elif not value.startswith("data:image/"):
                    raise ValueError(f"External image reference in {path}")
            references.update(re.findall(r"url\(#([^)]+)\)",value))
    if references-ids:
        raise ValueError(f"Unresolved SVG references in {path}: {references-ids}")
    if motion and path.stem.endswith("-static"):
        raise ValueError(f"Motion found in still image {path}")
    return motion


def check_remote(url):
    request = Request(url,headers={"User-Agent":"Vlastimir-README-link-check"})
    try:
        with urlopen(request,timeout=30) as response:
            if response.status>=400:
                return (url,response.status)
    except (HTTPError,OSError) as error:
        return (url,str(error))
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--links",action="store_true",help="Also request external README link targets")
    args = parser.parse_args()
    md = (ROOT/"README.md").read_text(encoding="utf-8")
    refs = References()
    refs.feed(md)
    refs.links.update(re.findall(r"\]\(([^)\s]+)\)",md))
    web = []
    for link in sorted(refs.links | refs.media):
        if link.startswith("#"):
            if link[1:] not in refs.anchors:
                raise ValueError(f"Missing local anchor {link}")
        elif urlsplit(link).scheme:
            if link in refs.media or urlsplit(link).scheme!="https":
                raise ValueError(f"Non-local image or insecure link {link}")
            web.append(link)
        else:
            path=(ROOT/link).resolve()
            if not path.is_relative_to(ROOT) or not path.is_file():
                raise FileNotFoundError(link)
    motion_files = set()
    files = list(ASSETS.rglob("*.svg"))
    for path in files:
        # Legacy assets are preserved verbatim in the original commit and in place.
        if path.parent == ASSETS:
            ET.parse(path)
        elif check_svg(path):
            motion_files.add(path)
    for path in ASSETS.rglob("*"):
        if path.suffix.lower() not in (".gif",".png",".jpg",".jpeg"):
            continue
        with Image.open(path) as im:
            frames = getattr(im,"n_frames",1)
            for i in range(frames):
                im.seek(i)
                im.load()
            if frames>1:
                if im.info.get("loop")!=0:
                    raise ValueError(f"Animation does not loop: {path}")
                motion_files.add(path)
    rendered = {(ROOT/p).resolve() for p in refs.media}
    weight = sum(p.stat().st_size for p in motion_files & rendered)
    if weight>8_000_000:
        raise ValueError(f"README animation alternatives exceed 8 MB: {weight:,}")
    backup = (ROOT/"archive/README.pre-terminal.md").read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(backup)).encode()+b"\0"+backup).hexdigest()
    if blob!="bfa9a1ee1cedf7bf4452b7460ceaee4a6f7b02d0":
        raise ValueError("Original README backup failed its Git blob check")
    projects=json.loads((ROOT/"config/projects.json").read_text(encoding="utf-8"))["projects"]
    for p in projects:
        if not p["url"].startswith("https://github.com/Vlastimir0500/") or not p["source"] or not p["status"]:
            raise ValueError(f"Incomplete project provenance: {p['id']}")
    if args.links:
        with ThreadPoolExecutor(max_workers=5) as pool:
            failed = [failure for failure in pool.map(check_remote,web) if failure]
        if failed:
            raise SystemExit(f"Link checks failed: {failed}")
    print(f"{len(files)} SVGs parsed; {len(refs.media)} README image alternatives; "
          f"{weight:,} bytes of linked animation; {len(web)} HTTPS link targets.")


if __name__=="__main__":
    main()
