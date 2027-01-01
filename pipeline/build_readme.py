"""README.md: one unbroken paragraph of edge-to-edge tiles. Whitespace between tiles would show as gaps, so none is emitted."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://vlastimir0500.github.io/Vlastimir0500/"
LIVE = "https://raw.githubusercontent.com/Vlastimir0500/Vlastimir0500/terminal-live/"
MOBILE = '(max-width: 767px)'
MODELS = [("physics", "Computational Physics", "A curved spacetime well with orbiting test bodies and a passing gravitational wave"),
          ("neuro", "Neuroscience", "A translucent human cortex with impulses travelling between regions"),
          ("quantum", "Quantum Computing", "A gold-plated dilution refrigerator with microwave lines"),
          ("hardware", "Hardware Engineering", "An exploded processor: heat spreader, interconnect, die, substrate and socket"),
          ("crypto", "Cryptography", "A twisted algebraic surface wrapped in its coordinate lattice"),
          ("verify", "Formal Verification", "A finite-state machine whose runs are explored until every state is checked")]


def raster(base, width, alt):
    return (f'<picture><source media="{MOBILE}" type="image/avif" srcset="{base}-mobile.avif"><source media="{MOBILE}" srcset="{base}-mobile.webp">'
            f'<source type="image/avif" srcset="{base}.avif"><img src="{base}.webp" width="{width}" align="top" alt="{alt}"></picture>')


def vector(base, width, alt):
    return f'<picture><source media="{MOBILE}" srcset="{base}-mobile.svg"><img src="{base}.svg" width="{width}" align="top" alt="{alt}"></picture>'


def link(url, inner, title=""): return f'<a href="{url}"' + (f' title="{title}"' if title else "") + f">{inner}</a>"


def build():
    t = [link(SITE, raster("assets/banner/singularity", "100%", "Vlastimir. Computational Engineer &amp; Student Researcher. An astronaut on a lunar ridge watches a black hole and its turning accretion disk"), "Enter the terminal"),
         link(SITE, vector("assets/terminal/nav-go", "45%", "VLASTIMIR &gt; INTERESTS, GO"), "Enter the terminal"),
         link("#physics", vector("assets/terminal/nav-f1", "17.5%", "F1 PHYSICS")), link("#systems", vector("assets/terminal/nav-f2", "18.125%", "F2 SYSTEMS")), link("#markets", vector("assets/terminal/nav-f3", "19.375%", "F3 MARKETS")),
         '<a name="markets"></a>', link("https://github.com/Vlastimir0500", vector("assets/portrait/portrait", "30.625%", "Amber dot-matrix portrait of @Vlastimir0500")),
         link(SITE + "#markets", vector(LIVE + "market-panel", "69.375%", "Quantitative finance: daily candles, volume and moving averages for an S&amp;P 500 tracker, a Nasdaq-100 tracker and Bitcoin, stamped with the last refresh"), "Live charts"),
         link(SITE + "#markets", vector(LIVE + "ticker", "100%", "Market ticker, and world clocks at the last refresh"), "Live charts"), '<a name="physics"></a>']
    for k, (key, name, alt) in enumerate(MODELS):
        if k == 3: t.append('<a name="systems"></a>')
        t.append(link(f"{SITE}#{key}", raster(f"assets/models/{key}", "33.33%", f"{name}. {alt}"), f"{name}: open the interactive model"))
    t.append(link(SITE + "#shell", vector(LIVE + "footer", "100%", "vlastimir@github:~$ whoami, interests --list, date"), "Open the shell"))
    note = ('<sub>Market data: daily bars from <a href="https://docs.kraken.com/api/docs/rest-api/get-ohlc-data">Kraken</a>; SPYx, QQQx and similar symbols are tokenized trackers, not the indices or shares themselves. '
            'Yields: <a href="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve">U.S. Treasury</a>. Crude: <a href="https://fred.stlouisfed.org/series/DCOILWTICO">EIA via FRED</a>. '
            'USD/INR: derived from <a href="https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html">ECB</a> reference rates. '
            '<a href="docs/ENGINEERING.md">How it is built</a> · <a href="docs/CREDITS.md">Credits</a></sub>')
    return f'<p align="center">{"".join(t)}</p>\n\n<p align="center">{note}</p>\n'


if __name__ == "__main__":
    p = ROOT / "README.md"; s = build()
    if "--check" in sys.argv: sys.exit(0 if p.read_text(encoding="utf-8") == s else "README.md is out of date; run pipeline/build_readme.py")
    p.write_bytes(s.encode("utf-8"))
