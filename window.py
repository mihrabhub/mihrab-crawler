"""Is today inside a month's turn? Exits 0 inside the window, 1 outside.

The window runs from day 28 of the Umm al-Qura month to three days after its day 29: announcements come on the
evening of day 29 (a day earlier or later in some countries), and nothing official changes outside it. The
workflow runs every 15 minutes and stops here outside the window; once a day it runs anyway as a safety net.
"""
import sys
from datetime import date, datetime, timedelta, timezone

import ummalqura


def in_window(today: date) -> bool:
    y, m = ummalqura.month_of(today)
    start = ummalqura.start(y, m)
    if start is None:
        return True
    day29 = start + timedelta(days=28)
    if day29 - timedelta(days=1) <= today:
        return today <= day29 + timedelta(days=3)
    # Early in a month: still within three days after the previous month's day 29.
    py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
    pstart = ummalqura.start(py, pm)
    return pstart is not None and today <= pstart + timedelta(days=28 + 3)


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    daily = now.hour == 3 and now.minute < 15
    inside = in_window(now.date())
    print(f"{now.date()} window={inside} daily={daily}")
    sys.exit(0 if inside or daily else 1)
