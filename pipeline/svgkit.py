"""Shared SVG vocabulary of the terminal: palette, embedded font, text and file output."""
import base64
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C = dict(bg="#000000", amber="#FFB43C", orange="#FF8A1F", dim="#8F6420", faint="#3A2A10", grid="#7A5216", line="#8C8C90", white="#F4F4F6",
         grey="#9A9AA2", green="#2FD25A", red="#F0344E", blue="#2557B8", key="#B42032", go="#28B840", lavender="#A98BFF", ice="#7FC4FF")
FONT = base64.b64encode((ROOT / "assets/fonts/terminal-mono.woff2").read_bytes()).decode()
ADV = .6                                                        # advance width of the mono face, in em


def text(x, y, s, size=16, fill="amber", anchor="start", cls="", extra="", spacing=0):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    k = f' class="{cls}"' if cls else ""
    sp = f' letter-spacing="{spacing}"' if spacing else ""
    return f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{C.get(fill, fill)}"{a}{k}{sp}{extra} xml:space="preserve">{escape(str(s))}</text>'


def rect(x, y, w, h, fill="bg", stroke=None, rx=0, cls="", extra="", sw=1.2):
    s = f' stroke="{C.get(stroke, stroke)}" stroke-width="{sw}"' if stroke else ""
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{C.get(fill, fill)}"{s}' + (f' rx="{rx}"' if rx else "")
            + (f' class="{cls}"' if cls else "") + f"{extra}/>")


def path(d, stroke="line", w=1.2, fill="none", cls="", extra=""):
    return f'<path d="{d}" fill="{C.get(fill, fill)}"' + (f' stroke="{C.get(stroke, stroke)}" stroke-width="{w}"' if stroke else "") + (f' class="{cls}"' if cls else "") + f"{extra}/>"


def document(w, h, title, body, css="", font=True):
    face = f"@font-face{{font-family:T;src:url(data:font/woff2;base64,{FONT}) format('woff2')}}" if font else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img"><title>{escape(title)}</title>'
            f"<style>{face}text{{font-family:T,'IBM Plex Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:500}}{css}"
            "@media(prefers-reduced-motion:reduce){*{animation-duration:0s!important;animation-delay:0s!important;animation-iteration-count:1!important}}</style>"
            f'<rect width="{w}" height="{h}" fill="#000"/>{"".join(body)}</svg>\n')


def write(path_, content):
    path_.parent.mkdir(parents=True, exist_ok=True); data = content.encode("utf-8")
    if path_.exists() and path_.read_bytes() == data: return False
    path_.write_bytes(data); return True
