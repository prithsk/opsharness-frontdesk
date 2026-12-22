# opsharness-frontdesk

An open hotel front desk agent and a leak early-warning study, built on the [opsharness](https://github.com/prithsk/opsharness) agent harness.

The agent reads a night of guest calls and texts in English and Spanish. It opens the right work order for each request, merges repeats into orders that are already open, pages the manager on duty for gas and injuries, credits a guest who has waited a day for the same fix, replies in the guest's language and orders a riser inspection when leaks line up in one vertical stack of rooms. It is inspired by how hotel operations agents such as Lance (YC W26) describe their products in public. It is not their code and has no connection to them.

## Two parts

**1. The front desk world.** `opsharness_frontdesk/world.py` makes a fresh night per seed with a hidden answer key, so every run gets a score with no grader model. The rules live in `world.md`, the same file the agent reads.

**2. stackwatch.** Hotel rooms that share the last two digits of their number sit in one stack and share water risers. A rule that only counts repeat leaks in one room never sees a leak moving between floors. `stackwatch/` tests a stack rule on 191,919 public water-leak complaints from New York City housing records, 2023 to December 2026.

## Results

**Front desk world, 100 seeds.** The correct plan scores 1.0 and doing nothing scores 0.0 on every seed. A keyword agent with no model scores 0.606. It handles 70% of work orders, 87% of escalations and 0% of riser inspections, and it takes 1.43 wrong actions per night. 15 tests pass, including 8 wrong agents that each have to lose points.

**stackwatch, held out from July 2025.** The rules were fixed before the data arrived: a 14-day window and 2 floors.

| rule | alerts | alerts followed by a leak on a new floor within 30 days |
|---|---|---|
| per-unit repeat, 2 leaks in one unit | 3,958 | 4.7% |
| control, 2 lines on one floor | 2,059 | 6.3% |
| stack, 2 floors of one line | 1,277 | 8.3% |

Stack alerts came true 1.79 times as often as per-unit alerts, with a by-building 95% interval of 1.40 to 2.23, and the stack rule sent 68% fewer alerts. The earlier period, 2023 to June 2025, shows the same pattern at 2.36 times.

![stackwatch results](stackwatch/stackwatch_results.png)

## What this does not show yet

The stack rule beats the floor control, but the two intervals overlap, so part of the gain comes from watching more than one unit and part comes from the stack itself. A leak's chance of reaching another floor of the same line within 14 days is only 1.17 times the chance of reaching another line on the same floor, and in the earlier period the ratio is 1.02. New York apartments are a stand-in for hotels. Hotel bathrooms stack far more regularly, so the vertical effect could be stronger there, and only hotel work orders can test that.

No real model has run against the front desk world yet. The keyword agent is the only score so far.

## Commands

```
pip install -e .
python -m unittest discover -s tests -t .
python -m opsharness_frontdesk.baseline --seeds 0:100
python -m opsharness.run --env frontdesk --seeds 0:10 --policy anthropic:claude-haiku-4-5-20251001
python -m opsharness.agent --project frontdesk --policy anthropic:claude-haiku-4-5-20251001

cd stackwatch
bash fetch.sh
python stackwatch.py data_leaks.csv --split 2025-07-01
python checks.py
```

The model runs need `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY` and `OPENAI_BASE_URL` for OpenRouter. Keep keys in your environment and out of the repo.
