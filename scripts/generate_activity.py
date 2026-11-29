"""Render verified GitHub activity and refresh with the official GraphQL endpoint."""

import argparse
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser

from feed_common import C, ROOT, label, read_url, save, snapshot, stroke, svg

OWNER = "Vlastimir0500"
PROFILE = f"https://github.com/{OWNER}"
API = "https://api.github.com/graphql"
ACHIEVEMENTS = PROFILE + "?tab=achievements"
QUERY = """
query Profile($login: String!, $from: DateTime!, $to: DateTime!, $cursor: String) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: [OWNER], privacy: PUBLIC) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name url pushedAt stargazerCount forkCount primaryLanguage { name }
        defaultBranchRef { target { ... on Commit { oid committedDate messageHeadline url } } }
        latestRelease { name tagName publishedAt url isDraft }
      }
    }
  }
}
"""


class AchievementNames(HTMLParser):
    def __init__(self):
        super().__init__()
        self.names = set()

    def handle_starttag(self, tag, attrs):
        alt = dict(attrs).get("alt") or ""
        if tag == "img" and alt.startswith("Achievement: "):
            self.names.add(alt.removeprefix("Achievement: ").strip())


def read_achievements(previous):
    # GitHub exposes these on the public profile, outside its GraphQL schema.
    try:
        parser = AchievementNames()
        parser.feed(read_url(ACHIEVEMENTS).decode("utf-8"))
        names = sorted(n for n in parser.names if n)
        if names:
            if previous and previous["names"] == names:
                return previous
            return {"names": names, "source": ACHIEVEMENTS, "observed_on": date.today().isoformat()}
    except (OSError, ValueError):
        pass
    return previous


def fetch(previous):
    now = datetime.now(timezone.utc)
    # Sunday at the start of the oldest displayed week.
    end = now.date() - timedelta(days=1)
    start = end - timedelta(days=(end.weekday() + 1) % 7 + 12 * 7)
    variables = {"login": OWNER, "from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z", "cursor": None}
    repos, commits, releases, days = [], [], [], {}
    while True:
        result = json.loads(read_url(API, {"query": QUERY, "variables": variables}))
        if result.get("errors") or not (result.get("data") or {}).get("user"):
            raise ValueError("GitHub GraphQL returned incomplete profile data")
        user = result["data"]["user"]
        if variables["cursor"] is None:
            weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
            days = {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]
                    if start.isoformat() <= d["date"] <= end.isoformat()}
        collection = user["repositories"]
        for repo in collection["nodes"]:
            name = repo["name"]
            # Updating this profile is itself a push. Exclude its push timestamp
            # so that dispatching the same refresh twice cannot feed back on itself.
            pushed_at = None if name.casefold() == OWNER.casefold() else repo["pushedAt"]
            repos.append({"name": name, "html_url": repo["url"], "stars": repo["stargazerCount"],
                          "forks": repo["forkCount"], "primary_language": (repo["primaryLanguage"] or {}).get("name"),
                          "pushed_at": pushed_at})
            commit = (repo["defaultBranchRef"] or {}).get("target") or {}
            if name != OWNER and commit.get("oid"):
                commits.append({"repo": name, "sha": commit["oid"], "date": commit["committedDate"],
                                "title": commit["messageHeadline"], "url": commit["url"]})
            release = repo["latestRelease"]
            if release and release["publishedAt"] and not release["isDraft"]:
                releases.append({"repo": name, "date": release["publishedAt"], "url": release["url"],
                                 "title": release["name"] or release["tagName"]})
        if not collection["pageInfo"]["hasNextPage"]:
            break
        variables["cursor"] = collection["pageInfo"]["endCursor"]
    if (len(days) != (end - start).days + 1
            or any(not isinstance(value, int) or value < 0 for value in days.values())):
        raise ValueError("Incomplete GitHub contribution calendar")
    return {"source": API, "repos": sorted(repos, key=lambda r: r["name"].casefold()),
            "commits": sorted(commits, key=lambda r: r["date"], reverse=True),
            "releases": sorted(releases, key=lambda r: r["date"], reverse=True),
            "achievements": read_achievements(previous.get("achievements")),
            "calendar": {"source": API, "scope": "GitHub profile contributions",
                         "days": dict(sorted(days.items()))}}


def dashboard(data, animate):
    repos = data["repos"]
    recent = data["commits"][0] if data["commits"] else None
    latest = recent["repo"] if recent else "—"
    if len(latest) > 19:
        latest = latest[:18] + "…"
    marks = [stroke(0, 1, 162, 1), label(8, 18, "RESEARCH INDEX", 11, "cyan", weight=650),
             label(8, 48, len(repos), 28, "primary", weight=650), label(8, 65, "PUBLIC REPOS", 10),
             stroke(88, 28, 88, 66), label(98, 48, sum(r["stars"] for r in repos), 24, "ivory"),
             label(98, 65, "STARS", 10), stroke(8, 75, 154, 75),
             label(8, 91, "LATEST COMMIT", 10, "neutral"), label(8, 107, latest, 12, "primary")]
    if recent:
        marks.append(label(8, 122, recent["date"][:10], 10))
    state = "CACHED" if data["stale"] else "SYNC"
    marks.append(label(8, 137, f"{state} / {data['last_success'][:10]}", 10, "amber" if data["stale"] else "cyan"))
    if animate:
        marks.append(f'<path d="M149 13h5" stroke="{C["cyan"]}" stroke-width="2">'
                     '<animate attributeName="opacity" values=".4;1;.4" dur="5s" repeatCount="indefinite"/></path>')
    return svg(162, 142, "GitHub research index. Public repositories, stars and latest default-branch commit.", marks)


def calendar_cells(days, x, y, step, size):
    marks = []
    start = date.fromisoformat(min(days))
    start -= timedelta(days=(start.weekday() + 1) % 7)
    for stamp, count in sorted(days.items()):
        day = date.fromisoformat(stamp)
        row = (day.weekday() + 1) % 7
        col = (day - start).days // 7
        tone = ("graphite" if count == 0 else "muted" if count <= 2 else
                "blue" if count <= 5 else "cyan" if count <= 10 else "ivory")
        marks.append(f'<rect x="{x+col*step}" y="{y+row*step}" width="{size}" height="{size}" '
                     f'fill="{C[tone]}"><title>{stamp}: {count} contributions</title></rect>')
    return marks


def activity(data, width, animate):
    days = data["calendar"]["days"]
    repos = data["repos"]
    languages = Counter(r["primary_language"] for r in repos if r["primary_language"])
    languages = sorted(languages.items(), key=lambda t: (-t[1], t[0]))
    start, end = min(days), max(days)
    mobile = width < 500
    char = "amber" if data["stale"] else "cyan"
    marks = [stroke(0, 1, width, 1), label(16, 25, "GITHUB / OBSERVATIONS", 13, char, weight=650),
             label(width - 16, 25, ("CACHED " if data["stale"] else "") + data["last_success"][:10], 12, char, "end"),
             stroke(16, 38, width-16, 38)]
    if mobile:
        marks.extend([label(16, 65, f"{len(repos)} repos", 19, "primary", weight=650),
                      label(144, 65, f"{sum(r['stars'] for r in repos)} stars", 16),
                      label(253, 65, f"{sum(r['forks'] for r in repos)} forks", 16),
                      label(16, 91, "GITHUB CONTRIBUTIONS", 12, "cyan"),
                      label(363, 91, sum(days.values()), 15, "ivory", "end", 650)])
        marks.extend(calendar_cells(days, 16, 103, 17, 14))
        marks.append(label(250, 111, "DAILY COUNT", 12))
        for i, (band, tone) in enumerate((("0", "graphite"), ("1–2", "muted"), ("3–5", "blue"),
                                          ("6–10", "cyan"), ("11+", "ivory"))):
            y = 122 + i * 19
            marks.extend([f'<rect x="250" y="{y}" width="10" height="10" fill="{C[tone]}"/>',
                          label(268, y+10, band, 12)])
        marks.append(label(16, 248, start + "  —  " + end, 12))
        height = 262
    else:
        marks.extend([label(21, 69, "PUBLIC INVENTORY", 13, "cyan"),
                      label(18, 137, len(repos), 64, "primary", weight=650, sans=True),
                      label(23, 160, "owned repositories", 15),
                      label(23, 201, f"{sum(r['stars'] for r in repos)} stars   /   {sum(r['forks'] for r in repos)} forks", 15),
                      stroke(224, 55, 224, 218), label(245, 69, "CONTRIBUTION CALENDAR", 13, "cyan"),
                      label(565, 69, str(sum(days.values())) + " TOTAL", 13, "ivory", "end")])
        marks.extend(calendar_cells(days, 245, 83, 18, 15))
        marks.extend([label(245, 230, start + "  —  " + end, 12), stroke(596, 55, 596, 218),
                      label(620, 69, "PRIMARY LANGUAGE / REPOS", 13, "cyan")])
        for i, (name, count) in enumerate(languages[:4]):
            y = 98 + i * 31
            marks.extend([label(620, y, name, 15, "primary"), label(929, y, count, 14, "secondary", "end"),
                          f'<rect x="621" y="{y+7}" width="309" height="2" fill="{C["graphite"]}"/>',
                          f'<rect x="621" y="{y+7}" width="{309*count/max(len(repos),1):.1f}" height="2" fill="{C["blue"]}"/>'])
        for i, (text, tone) in enumerate((("0", "graphite"), ("1–2", "muted"), ("3–5", "blue"),
                                          ("6–10", "cyan"), ("11+", "ivory"))):
            y = 90 + i * 23
            marks.extend([f'<rect x="498" y="{y}" width="10" height="10" fill="{C[tone]}"/>',
                          label(516, y+10, text, 12)])
        height = 246
    if animate:
        marks.append(f'<path d="M16 {height-1}h{width-32}" stroke="{C["cyan"]}" opacity=".5" '
                     'stroke-dasharray="30 960"><animate attributeName="stroke-dashoffset" '
                     'values="990;0" dur="16s" repeatCount="indefinite"/></path>')
    return svg(width, height, f"GitHub contributions from {start} through {end}. {sum(days.values())} total.", marks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Query GitHub using GITHUB_TOKEN")
    data = snapshot(ROOT / "data/activity.json", parser.parse_args().refresh, fetch)
    for animate, suffix in ((True, ""), (False, "-static")):
        save(ROOT / f"assets/activity/dashboard{suffix}.svg", dashboard(data, animate))
        for form, width in (("", 960), ("-mobile", 380)):
            save(ROOT / f"assets/activity/activity{form}{suffix}.svg", activity(data, width, animate))


if __name__ == "__main__":
    main()
