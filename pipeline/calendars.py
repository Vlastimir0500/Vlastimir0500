"""Exchange sessions and clocks. Rule-based holidays, timezone-aware, no dependencies."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NY, LON = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
CLOCKS = [("NEW YORK", "America/New_York"), ("LONDON", "Europe/London"), ("INDIA", "Asia/Kolkata"),
          ("TOKYO", "Asia/Tokyo"), ("UTC", "UTC")]


def nth(year, month, weekday, n):
    if n > 0:
        d = date(year, month, 1)
        return d + timedelta((weekday - d.weekday()) % 7 + 7 * (n - 1))
    d = date(year + month // 12, month % 12 + 1, 1) - timedelta(1)
    return d - timedelta((d.weekday() - weekday) % 7)


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    return date(y, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)


def nyse_holidays(y):
    """Full-day closures. Saturday New Year's Day is not observed on the preceding Friday (NYSE rule 7.2)."""
    def observed(d): return d - timedelta(1) if d.weekday() == 5 else d + timedelta(1) if d.weekday() == 6 else d
    days = {nth(y, 1, 0, 3): "MLK DAY", nth(y, 2, 0, 3): "PRESIDENTS DAY", easter(y) - timedelta(2): "GOOD FRIDAY",
            nth(y, 5, 0, -1): "MEMORIAL DAY", observed(date(y, 6, 19)): "JUNETEENTH", observed(date(y, 7, 4)): "INDEPENDENCE DAY",
            nth(y, 9, 0, 1): "LABOR DAY", nth(y, 11, 3, 4): "THANKSGIVING", observed(date(y, 12, 25)): "CHRISTMAS"}
    new_year = date(y, 1, 1)
    if new_year.weekday() != 5: days[observed(new_year)] = "NEW YEAR'S DAY"
    return days


def nyse_early_close(d):
    """13:00 closes: July 3, the day after Thanksgiving, December 24 (when they are trading days)."""
    return d in (date(d.year, 7, 3), nth(d.year, 11, 3, 4) + timedelta(1), date(d.year, 12, 24)) and d.weekday() < 5 and d not in nyse_holidays(d.year)


def nyse_status(now):
    t = now.astimezone(NY); d, c = t.date(), t.time()
    if d.weekday() > 4: return "CLOSED", "WEEKEND"
    if d in nyse_holidays(d.year): return "CLOSED", nyse_holidays(d.year)[d]
    close = time(13) if nyse_early_close(d) else time(16)
    if time(4) <= c < time(9, 30): return "PRE-MARKET", "OPENS 09:30 ET"
    if time(9, 30) <= c < close: return "OPEN", f"CLOSES {close:%H:%M} ET"
    if close <= c < (time(17) if close == time(13) else time(20)): return "AFTER HOURS", "REGULAR SESSION ENDED"
    return "CLOSED", "OVERNIGHT"


def lse_holidays(y):
    days = {easter(y) - timedelta(2), easter(y) + timedelta(1), nth(y, 5, 0, 1), nth(y, 5, 0, -1), nth(y, 8, 0, -1)}
    n = date(y, 1, 1)
    days.add(n + timedelta({5: 2, 6: 1}.get(n.weekday(), 0)))
    c = date(y, 12, 25)                         # Christmas and Boxing Day with substitute days
    days |= {4: {c, c + timedelta(3)}, 5: {c + timedelta(2), c + timedelta(3)}, 6: {c + timedelta(1), c + timedelta(2)}}.get(c.weekday(), {c, c + timedelta(1)})
    return days


def lse_status(now):
    t = now.astimezone(LON); d, c = t.date(), t.time()
    if d.weekday() > 4: return "CLOSED", "WEEKEND"
    if d in lse_holidays(d.year): return "CLOSED", "HOLIDAY"
    last = [x for x in (date(d.year, 12, 24), date(d.year, 12, 31))]
    close = time(12, 30) if d in last else time(16, 30)
    return ("OPEN", f"CLOSES {close:%H:%M}") if time(8) <= c < close else ("CLOSED", "OVERNIGHT")


def clocks(now):
    return [{"city": n, "time": f"{now.astimezone(ZoneInfo(z)):%H:%M}", "day": f"{now.astimezone(ZoneInfo(z)):%a %d %b}".upper(),
             "zone": now.astimezone(ZoneInfo(z)).tzname()} for n, z in CLOCKS]


def utc_now(): return datetime.now(ZoneInfo("UTC")).replace(microsecond=0)
