"""A synthetic CSV that tests the code paths, not the hypothesis.

Half the buildings get riser leaks that travel along a line, half get
leaks that land on random units. On the riser half the stack rule must win;
on the random half it must not. Real conclusions need real data.
"""
import csv, random, sys
from datetime import date, timedelta

r = random.Random(0)
rows = []
start = date(2024, 1, 1)
for b in range(400):
    riser = b % 2 == 0
    lines = "ABCDEF"
    for _ in range(r.randint(2, 6)):
        d = start + timedelta(days=r.randint(0, 700))
        fl, ln = r.randint(2, 15), r.choice(lines)
        rows.append((f"B{b}", f"{fl}{ln}", d))
        for _ in range(r.randint(0, 3)):
            d2 = d + timedelta(days=r.randint(1, 20))
            if riser:
                rows.append((f"B{b}", f"{max(2, fl + r.choice([-2, -1, 1, 2]))}{ln}", d2))
            else:
                rows.append((f"B{b}", f"{r.randint(2, 15)}{r.choice(lines)}", d2))
w = csv.writer(sys.stdout)
w.writerow(["building_id", "apartment", "received_date", "major_category"])
for b, apt, d in rows:
    w.writerow([b, apt, d.isoformat(), "WATER LEAK"])
