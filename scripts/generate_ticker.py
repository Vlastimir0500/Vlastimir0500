"""Render ECB daily euro reference rates from the local snapshot, or refresh it."""

import argparse
import math
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone

from feed_common import C, ROOT, chart_points, label, points_text, read_url, save, snapshot, stroke, svg

FEED = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
SOURCE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
TERMS = "https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html"
PAIRS = ("USD", "JPY", "GBP", "CHF", "CAD", "INR")


def fetch(previous):
    try:
        root = ET.fromstring(read_url(FEED))
    except ET.ParseError as error:
        raise ValueError("Invalid ECB XML") from error
    records = {}
    for day in root.findall(".//{*}Cube[@time]"):
        stamp = date.fromisoformat(day.attrib["time"]).isoformat()
        rates = {}
        for quote in day:
            currency, rate = quote.get("currency"), quote.get("rate", "")
            if currency in PAIRS and math.isfinite(float(rate)) and float(rate) > 0:
                rates[currency] = rate
        if rates:
            records[stamp] = rates
    history = [{"date": key, "rates": records[key]} for key in sorted(records)[-20:]]
    if len(history) < 2:
        raise ValueError("Insufficient ECB reference observations")
    if previous and history[-1]["date"] < previous["history"][-1]["date"]:
        raise ValueError("ECB feed is older than the cached snapshot")
    today = datetime.now(timezone.utc).date()
    if date.fromisoformat(history[-1]["date"]) > today:
        raise ValueError("ECB feed includes a future observation")
    stale = (today - date.fromisoformat(history[-1]["date"])).days > 4
    return {"source": SOURCE, "feed": FEED, "reuse_terms": TERMS, "history": history, "stale": stale}


def instruments(data):
    rows = data["history"]
    result = []
    for name in PAIRS:
        if name not in rows[-1]["rates"] or name not in rows[-2]["rates"]:
            continue
        raw = rows[-1]["rates"][name]
        values = [float(row["rates"][name]) for row in rows if name in row["rates"]]
        delta = 100 * (values[-1] / values[-2] - 1)
        tone = "positive" if delta > 0 else "negative" if delta < 0 else "neutral"
        result.append((name, raw, values, delta, tone))
    return result


def trend(delta):
    arrow = "▲" if delta > 0 else "▼" if delta < 0 else "◆"
    return f"{arrow} {abs(delta):.2f}%"


def ticker(data, width, animate):
    mobile = width < 500
    date_text = data["history"][-1]["date"]
    marks = [stroke(0, 1, width, 1), stroke(0, 87, width, 87),
             label(14, 21, "FX / ECB DAILY", 12, "cyan", weight=650),
             label(width - 14, 21, ("STALE SNAPSHOT  ·  " if data["stale"] else "FIXING  ·  ") + date_text,
                   12, "amber" if data["stale"] else "secondary", "end")]
    quotes = instruments(data)
    if not quotes:
        marks.append(label(14, 61, "No comparable consecutive reference observations", 13))
        return svg(width, 88, "ECB reference rate archive", marks)
    if not animate:
        columns = 2 if mobile else 3
        cell = width // columns
        height = 36 + 56 * math.ceil(len(quotes) / columns)
        marks = [mark for mark in marks if mark != stroke(0, 87, width, 87)]
        for i, (name, raw, values, delta, tone) in enumerate(quotes):
            x, y = i % columns * cell, 32 + i // columns * 56
            pts = points_text(chart_points(values, x + cell - 66, y + 23, 51, 20))
            marks.extend([stroke(x, y + 4, x, y + 44),
                          label(x + 12, y + 16, f"EUR/{name}", 12),
                          label(x + 12, y + 40, raw, 18, "primary", weight=650),
                          label(x + cell - 12, y + 16, trend(delta), 11, tone, "end"),
                          f'<polyline points="{pts}" fill="none" stroke="{C[tone]}" stroke-width="1.5"/>'])
        marks.append(stroke(0, height-1, width, height-1))
        return svg(width, height, f"ECB reference rates on {date_text}. Change from previous fixing.", marks)
    cell = 200 if mobile else 236
    span = cell * len(quotes)
    copies = max(2, math.ceil(width / span) + 1)
    marks.append('<g>')
    if animate:
        marks.append(f'<animateTransform attributeName="transform" type="translate" from="0 0" '
                     f'to="{-span} 0" dur="{len(quotes)*7}s" repeatCount="indefinite"/>')
    for n in range(copies):
        for i, (name, raw, values, delta, tone) in enumerate(quotes):
            x = (n * len(quotes) + i) * cell
            pts = points_text(chart_points(values, x + 129, 46, cell - 146, 23))
            marks.extend([stroke(x, 35, x, 76),
                          label(x + 15, 49, f"EUR/{name}", 13, "secondary"),
                          label(x + 15, 72, raw, 20, "primary", weight=650),
                          label(x + 129, 40, trend(delta), 11, tone),
                          f'<polyline points="{pts}" fill="none" stroke="{C[tone]}" stroke-width="1.6"/>'])
    marks.append("</g>")
    return svg(width, 88, f"ECB reference rates on {date_text}. Percent change versus the previous fixing.", marks)


def small_chart(data, animate):
    width, height = 162, 118
    quotes = instruments(data)
    if not quotes:
        return svg(width, height, "ECB market data", [label(8, 55, "No comparable rates", 11)])
    name, raw, values, delta, tone = quotes[0]
    coords = chart_points(values, 9, 59, 143, 37)
    points = points_text(coords)
    last_x, last_y = coords[-1]
    marks = [label(8, 17, "REFERENCE MARKET", 11, "cyan", weight=650),
             label(8, 35, f"EUR/{name}", 12, "secondary"),
             label(154, 35, trend(delta), 10, tone, "end"),
             label(8, 55, raw, 21, "primary", weight=650),
             stroke(8, 75, 154, 75), stroke(8, 96, 154, 96),
             f'<polygon points="9,98 {points} 152,98" fill="{C["blue"]}" opacity=".13"/>',
             f'<polyline points="{points}" fill="none" stroke="{C["cyan"]}" stroke-width="1.7"/>',
             f'<circle cx="{last_x:.2f}" cy="{last_y:.2f}" r="2.6" fill="{C["ivory"]}">',
             '<animate attributeName="opacity" values="1;.4;1" dur="4s" repeatCount="indefinite"/>' if animate else "",
             '</circle>', label(8, 111, ("STALE" if data["stale"] else "ECB") + " · " + data["history"][-1]["date"], 10)]
    return svg(width, height, f"ECB EUR/{name}. {len(values)} published fixings.", marks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Fetch the ECB 90-day XML feed")
    data = snapshot(ROOT / "data/markets.json", parser.parse_args().refresh, fetch)
    for animate, suffix in ((True, ""), (False, "-static")):
        for width, form in ((960, ""), (380, "-mobile")):
            save(ROOT / f"assets/markets/ticker{form}{suffix}.svg", ticker(data, width, animate))
        save(ROOT / f"assets/markets/market{suffix}.svg", small_chart(data, animate))


if __name__ == "__main__":
    main()
