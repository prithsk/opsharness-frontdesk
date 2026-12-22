"""Robustness checks on the held-out period. Not part of the fixed test.

1. Bootstrap by building: 95% intervals for the lift ratio and for the
   spread rate of the stack rule vs the per-unit rule.
2. Earlier period alone, as a replication.
3. Exploratory: is the signal strongest one floor up or down?
"""
import random, sys
from collections import defaultdict
from datetime import datetime
import stackwatch as sw

data, _ = sw.load("data_leaks.csv", "building_id", "apartment", "received_date")
W = 14
split = datetime(2025, 7, 1).toordinal()

def spread_hits(flags, data, window=W, horizon=30):
    out = {}
    for (b, ln), d in flags.items():
        ev = [(dd, fl) for dd, fl, l2 in data[b] if l2 == ln]
        seen = {fl for dd, fl in ev if d - window <= dd <= d}
        out[(b, ln)] = int(any(d < dd <= d + horizon and fl not in seen for dd, fl in ev))
    return out

def per_building(t0, t1=None):
    sub = {b: [e for e in ev if t1 is None or e[0] < t1] for b, ev in data.items()}
    st = spread_hits(sw.stack_rule(sub, W, 2, t0), sub)
    un = spread_hits(sw.unit_rule(sub, W, 2, t0), sub)
    fl = spread_hits(sw.floor_rule(sub, W, 2, t0), sub)
    byb = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0, 0, 0])
    for (b, _), h in st.items(): byb[b][0] += h; byb[b][1] += 1
    for (b, _), h in un.items(): byb[b][2] += h; byb[b][3] += 1
    for (b, _), h in fl.items(): byb[b][7] += h; byb[b][8] += 1
    for b, ev in sub.items():
        n, sl, sf = sw.lift({b: ev}, W, t0)
        byb[b][4] += n; byb[b][5] += sl; byb[b][6] += sf
    return byb

def summarize(byb, label, reps=2000):
    keys = list(byb)
    def stat(ks):
        t = [0] * 9
        for k in ks:
            for i, v in enumerate(byb[k]): t[i] += v
        return (t[0] / max(1, t[1]), t[2] / max(1, t[3]), t[5] / max(1, t[6]), t[7] / max(1, t[8]))
    point = stat(keys)
    r = random.Random(0)
    boots = [stat([keys[r.randrange(len(keys))] for _ in keys]) for _ in range(reps)]
    def ci(i):
        v = sorted(b[i] for b in boots); return v[int(.025 * reps)], v[int(.975 * reps)]
    ratio = sorted(b[0] / b[1] for b in boots)
    print(f"{label}")
    print(f"  stack spread    {point[0]:.2%}  95% CI {ci(0)[0]:.2%} to {ci(0)[1]:.2%}")
    print(f"  per-unit spread {point[1]:.2%}  95% CI {ci(1)[0]:.2%} to {ci(1)[1]:.2%}")
    print(f"  floor control   {point[3]:.2%}  95% CI {ci(3)[0]:.2%} to {ci(3)[1]:.2%}")
    print(f"  stack / per-unit {point[0] / point[1]:.2f}x  95% CI {ratio[int(.025*reps)]:.2f} to {ratio[int(.975*reps)]:.2f}")
    print(f"  lift same-line vs same-floor {point[2]:.2f}x  95% CI {ci(2)[0]:.2f} to {ci(2)[1]:.2f}")

summarize(per_building(split), "Held-out period, 2025-07-01 onward (by-building bootstrap)")
first = min(e[0] for ev in data.values() for e in ev)
summarize(per_building(first, split), "Earlier period, 2023-01 to 2025-06 (replication)")

# Exploratory: distance in floors of the next same-line leak within W days.
dist = defaultdict(int); n = 0
for ev in data.values():
    for i, (d, fl, ln) in enumerate(ev):
        if d < split: continue
        n += 1
        for dd, f2, l2 in ev[i + 1:]:
            if dd > d + W: break
            if l2 == ln and f2 != fl:
                dist[max(-4, min(4, f2 - fl))] += 1
print("\nExploratory, held-out: next same-line leak on another floor, by floor offset (later minus first):")
for k in sorted(dist): print(f"  {k:+d}: {dist[k]}")
