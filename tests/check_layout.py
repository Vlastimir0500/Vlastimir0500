"""Lay the README out in headless Chrome at desktop and phone width and measure it. check_layout.py CHROME LIVE_DIR [SCREENSHOT]"""
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = "body{margin:0;background:#0d1117;color:#e6edf3;font:16px/1.5 sans-serif}article{padding:16px}img{max-width:100%;box-sizing:content-box;border-style:none}"
PROBE = """<script>async function go(){const out={};for(const f of document.querySelectorAll('iframe')){const d=f.contentDocument,a=d.querySelector('p').getBoundingClientRect(),rows={};
for(let n=0;n<400&&[...d.images].some(i=>!i.complete);n++)await new Promise(r=>setTimeout(r,100));
const imgs=[...d.images].map(i=>{const r=i.getBoundingClientRect();(rows[Math.round(r.top)]??=[]).push([r.width,r.height]);return[i.currentSrc.split('/').pop(),i.naturalWidth]});
out[f.id]={width:a.width,overflow:d.documentElement.scrollWidth-d.documentElement.clientWidth,rows:Object.entries(rows).map(([t,w])=>[+t,w.length,w.reduce((x,y)=>x+y[0],0),Math.max(...w.map(y=>y[1]))-Math.min(...w.map(y=>y[1]))]),height:a.height,imgs}}
document.title='done';const p=document.createElement('pre');p.id='r';p.textContent=JSON.stringify(out);document.body.append(p)}addEventListener('load',()=>setTimeout(go,500))</script>"""


class Quiet(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".avif": "image/avif", ".webp": "image/webp", ".svg": "image/svg+xml"}
    def log_message(self, *a): pass


def main(chrome, live, shot=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        t = Path(t); shutil.copytree(ROOT / "assets", t / "assets", ignore=shutil.ignore_patterns("live")); shutil.copytree(live, t / "live")
        body = re.sub(r"https://raw\.githubusercontent\.com/\w+/\w+/terminal-live/", "live/", (ROOT / "README.md").read_text(encoding="utf-8"))
        (t / "readme.html").write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style><article>{body}</article>", encoding="utf-8")
        (t / "index.html").write_text('<!doctype html><body style="margin:0"><iframe id="desktop" src="readme.html" style="width:878px;height:1500px;border:0"></iframe><iframe id="phone" src="readme.html" style="width:390px;height:1500px;border:0"></iframe>' + PROBE, encoding="utf-8")
        srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(t))); threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_port}/index.html"; base = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=1290,1510", f"--user-data-dir={t / 'u'}"]
        dom = subprocess.run([*base, "--timeout=60000", "--virtual-time-budget=45000", "--dump-dom", url], capture_output=True, timeout=150).stdout.decode("utf-8", "replace")
        if shot: subprocess.run([*base, "--virtual-time-budget=9000", f"--screenshot={Path(shot).resolve()}", url], capture_output=True, timeout=150)
        srv.shutdown()
    m = re.search(r'<pre id="r">(.*?)</pre>', dom, re.S)
    if not m: sys.exit("The page did not report its layout.")
    bad = []
    for name, v in json.loads(html.unescape(m[1])).items():
        broken = [i for i, n in v["imgs"] if not n]; rows = [r for r in v["rows"]]
        if broken: bad.append(f"{name}: not displayed: {broken}")
        if v["overflow"] > 0: bad.append(f"{name}: overflows by {v['overflow']} px")
        if [r[1] for r in sorted(rows)] != [1, 4, 2, 1, 3, 3, 1]: bad.append(f"{name}: tiles per row {[r[1] for r in sorted(rows)]}")
        for top, n, w, step in rows:
            if step > .6: bad.append(f"{name}: tiles in the row at {top} differ by {step:.1f} px in height")
            if abs(w - v["width"]) > 1.5: bad.append(f"{name}: row at {top} is {w:.1f} of {v['width']:.1f} px wide")
        if name == "phone" and not all("-mobile." in i for i, _ in v["imgs"]): bad.append("phone: a desktop image was chosen")
        print(name, f"{v['width']:.0f}x{v['height']:.0f} px,", len(v["imgs"]), "images,", len(rows), "rows,", sum(i.endswith(".avif") for i, _ in v["imgs"]), "AVIF")
    sys.exit("\n".join(bad) if bad else 0)


if __name__ == "__main__": main(*sys.argv[1:])
