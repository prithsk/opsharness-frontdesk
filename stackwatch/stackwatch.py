"""stackwatch: do leaks travel up and down a building's stack?

Input is a CSV of leak complaints with a building id, an apartment like 5B or
507, and a date. The script answers two questions on real data.

1. Lift. After a leak in unit (floor f, line L), how much more likely is a new
   leak within W days in the same line on another floor, compared with the
   same floor in another line? If risers carry leaks, the stack wins.

2. Early warning. An "outbreak" is a line where leaks reach 3 or more floors
   within 30 days. A per-unit rule flags a unit after 2 leaks in that unit
   within W days. A stack rule flags a line after leaks on 2 floors of that
   line within W days. For each rule: how many outbreaks it flags before the
   third floor reports, how many days ahead, and what share of its flags are
   followed by an outbreak. Rules are compared at matched alert counts.

Thresholds are fixed before looking at the test period: the script splits
by date and reports the later period only.

  python stackwatch.py leaks.csv --building building_id --apartment apartment --date received_date
"""
import argparse
import bisect
import csv
import re
from collections import defaultdict
from datetime import datetime

APT = [
    re.compile(r"^(\d{1,2})\s*-?\s*([A-Z]{1,2})$"),        # 5B, 12F, 3-A
    re.compile(r"^([A-Z]{1,2})\s*-?\s*(\d{1,2})$"),        # B5 (line first)
    re.compile(r"^(\d{1,2})(\d{2})$"),                     # 507, 1203
]


def parse_apartment(raw):
    """Return (floor, line) or None for units with no clear floor and line."""
    s = re.sub(r"^(APT|APARTMENT|UNIT|#)\s*", "", (raw or "").strip().upper()).replace(" ", "")
    for i, rx in enumerate(APT):
        m = rx.match(s)
        if m:
            a, b = m.groups()
            if i == 1:
                a, b = b, a
            floor = int(a)
            if 1 <= floor <= 60:
                return floor, b
    return None


def parse_date(raw):
    raw = (raw or "").strip()
    for fmt, n in (("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d", 10),
                   ("%m/%d/%Y %I:%M:%S %p", None), ("%m/%d/%Y", 10)):
        try:
            return datetime.strptime(raw[:n] if n else raw, fmt)
        except ValueError:
            continue
    return None


def load(path, bcol, acol, dcol, filt=None):
    """Return {building: [(day, floor, line)]} sorted by day, one row per unit per day."""
    rows = defaultdict(set)
    skipped = 0
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            if filt and not filt(r):
                continue
            u = parse_apartment(r.get(acol))
            d = parse_date(r.get(dcol))
            b = (r.get(bcol) or "").strip()
            if not u or not d or not b:
                skipped += 1
                continue
            rows[b].add((d.toordinal(), u[0], u[1]))
    return {b: sorted(v) for b, v in rows.items()}, skipped


def lift(data, window, t0):
    """Share of leaks followed within `window` days by a leak in the same line on another floor,
    vs the same floor in another line. Only buildings with 2+ lines and 2+ floors count."""
    same_line = same_floor = n = 0
    for events in data.values():
        lines = {e[2] for e in events}
        floors = {e[1] for e in events}
        if len(lines) < 2 or len(floors) < 2:
            continue
        days = [e[0] for e in events]
        for i, (d, fl, ln) in enumerate(events):
            if d < t0:
                continue
            n += 1
            j = bisect.bisect_right(days, d)
            k = bisect.bisect_right(days, d + window)
            later = events[j:k]
            same_line += any(e[2] == ln and e[1] != fl for e in later)
            same_floor += any(e[1] == fl and e[2] != ln for e in later)
    return n, same_line, same_floor


def outbreaks(data, t0, span=30, floors=3):
    """(building, line) -> day the line first reaches `floors` distinct floors within `span` days."""
    out = {}
    for b, events in data.items():
        by_line = defaultdict(list)
        for d, fl, ln in events:
            by_line[ln].append((d, fl))
        for ln, ev in by_line.items():
            for i, (d, _) in enumerate(ev):
                seen = {fl for dd, fl in ev[:i + 1] if d - dd <= span}
                if len(seen) >= floors:
                    if d >= t0:
                        out[(b, ln)] = d
                    break
    return out


def unit_rule(data, window, k, t0):
    """First day each (building, line) gets a flag from some unit with k leaks within `window` days."""
    flags = {}
    for b, events in data.items():
        by_unit = defaultdict(list)
        for d, fl, ln in events:
            by_unit[(fl, ln)].append(d)
        for (fl, ln), ds in by_unit.items():
            for i in range(k - 1, len(ds)):
                if ds[i] - ds[i - k + 1] <= window and ds[i] >= t0:
                    key = (b, ln)
                    flags[key] = min(flags.get(key, ds[i]), ds[i])
                    break
    return flags


def stack_rule(data, window, k, t0):
    """First day each (building, line) has leaks on k distinct floors within `window` days."""
    flags = {}
    for b, events in data.items():
        by_line = defaultdict(list)
        for d, fl, ln in events:
            by_line[ln].append((d, fl))
        for ln, ev in by_line.items():
            for i, (d, _) in enumerate(ev):
                if d < t0:
                    continue
                seen = {fl for dd, fl in ev[:i + 1] if d - dd <= window}
                if len(seen) >= k:
                    flags[(b, ln)] = d
                    break
    return flags


def floor_rule(data, window, k, t0):
    """Control: first day a floor has leaks in k distinct lines within `window` days. Flags every line seen."""
    flags = {}
    for b, events in data.items():
        by_floor = defaultdict(list)
        for d, fl, ln in events:
            by_floor[fl].append((d, ln))
        for fl, ev in by_floor.items():
            for i, (d, _) in enumerate(ev):
                if d < t0:
                    continue
                recent = [(dd, ln) for dd, ln in ev[:i + 1] if d - dd <= window]
                if len({ln for _, ln in recent}) >= k:
                    for _, ln in recent:
                        flags.setdefault((b, ln), d)
                    break
    return flags


def evaluate(flags, outs, data, horizon=30, window=14):
    """For each rule: outbreaks flagged before the third floor reports, median lead days, and the share of
    flags followed within `horizon` days by a leak on a floor of that line that had not leaked yet. The last
    one is the honest number: a flag is only useful if the leak goes on to reach somewhere new."""
    early, leads = 0, []
    for key, d_out in outs.items():
        d_flag = flags.get(key)
        if d_flag is not None and d_flag < d_out:
            early += 1
            leads.append(d_out - d_flag)
    spread = 0
    for (b, ln), d_flag in flags.items():
        ev = [(d, fl) for d, fl, l2 in data[b] if l2 == ln]
        seen = {fl for d, fl in ev if d_flag - window <= d <= d_flag}
        spread += any(d_flag < d <= d_flag + horizon and fl not in seen for d, fl in ev)
    leads.sort()
    med = leads[len(leads) // 2] if leads else 0
    return {"flags": len(flags), "early": early, "outbreaks": len(outs),
            "recall": early / max(1, len(outs)), "median_lead_days": med,
            "spread": spread / max(1, len(flags))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--building", default="building_id")
    ap.add_argument("--apartment", default="apartment")
    ap.add_argument("--date", default="received_date")
    ap.add_argument("--category-col", default="")
    ap.add_argument("--category", default="", help="keep rows whose category column contains this text")
    ap.add_argument("--window", type=int, default=14)
    ap.add_argument("--split", default="", help="YYYY-MM-DD; report only events on or after it")
    a = ap.parse_args()
    filt = None
    if a.category_col and a.category:
        want = a.category.upper()
        filt = lambda r: want in (r.get(a.category_col) or "").upper()
    data, skipped = load(a.csv, a.building, a.apartment, a.date, filt)
    allday = [e[0] for ev in data.values() for e in ev]
    t0 = datetime.strptime(a.split, "%Y-%m-%d").toordinal() if a.split else min(allday)
    print(f"buildings {len(data)}, unit-days {len(allday)}, rows skipped {skipped}")
    n, sl, sf = lift(data, a.window, t0)
    print(f"\nLift, window {a.window} days, {n} leaks:")
    print(f"  same line, other floor : {sl} ({sl / max(1, n):.2%})")
    print(f"  same floor, other line : {sf} ({sf / max(1, n):.2%})")
    print(f"  ratio                  : {sl / max(1, sf):.2f}x")
    outs = outbreaks(data, t0)
    print(f"\nOutbreaks (3+ floors of one line within 30 days): {len(outs)}")
    rows = [("per-unit, 2 leaks", unit_rule(data, a.window, 2, t0)),
            ("per-unit, 3 leaks", unit_rule(data, a.window, 3, t0)),
            ("stack, 2 floors", stack_rule(data, a.window, 2, t0)),
            ("control: floor, 2 lines", floor_rule(data, a.window, 2, t0))]
    print(f"  {'rule':26s} {'flags':>7s} {'early':>6s} {'recall':>7s} {'lead':>5s} {'spreads':>8s}")
    for name, fl in rows:
        r = evaluate(fl, outs, data, window=a.window)
        print(f"  {name:26s} {r['flags']:7d} {r['early']:6d} {r['recall']:7.1%} {r['median_lead_days']:5d} "
              f"{r['spread']:8.1%}")
    print("\nspreads = share of flags followed within 30 days by a leak on a floor of that line with no leak yet."
          "\nThe stack rule flags at 2 floors, so its recall on 3-floor outbreaks is high by construction;"
          "\ncompare rules on spreads and on flags per outbreak caught.")


if __name__ == "__main__":
    main()
