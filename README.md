# opsharness-frontdesk

[![Demo of a hotel leak warning, from one guest message to a check of the shared pipe](docs/demo.webp)](https://cdn.jsdelivr.net/gh/prithsk/opsharness-frontdesk@6396bfaecf/docs/demo.mp4)

[Watch the demo with sound](https://cdn.jsdelivr.net/gh/prithsk/opsharness-frontdesk@6396bfaecf/docs/demo.mp4). Sascha Ende made the music and it comes from [ende.app](https://ende.app/en) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). I trimmed it for length.

An open hotel front desk agent and a leak early-warning study, built on the [opsharness](https://github.com/prithsk/opsharness) agent harness.

The agent reads a night of guest calls and texts in English and Spanish. It opens the right work order for each request, merges repeats into orders that are already open, pages the manager on duty for gas and injuries, credits a guest who has waited a day for the same fix, replies in the guest's language and orders a riser inspection when leaks line up in one vertical stack of rooms. It is inspired by how hotel operations agents such as Lance (YC W26) describe their products in public. It is not their code and has no connection to them.

## Two parts

**1. The front desk world.** `opsharness_frontdesk/world.py` makes a fresh night per seed with a hidden answer key, so every run gets a score with no grader model. The rules live in `world.md`, the same file the agent reads.

**2. stackwatch.** Hotel rooms that share the last two digits of their number sit in one stack and share water risers. A rule that only counts repeat leaks in one room never sees a leak moving between floors. `stackwatch/` tests a stack rule on 191,919 public water-leak complaints from New York City housing records, 2023 to December 2026.

## Results

**Front desk world.** The correct plan scores 1.0 and doing nothing scores 0.0 on all 100 test seeds. 30 tests pass across both worlds, including 16 wrong agents that each have to lose points.

| agent, 10 nights | score | invalid calls |
|---|---|---|
| keyword rules, no model, 100 nights | 0.606 | 0 |
| Claude Haiku 5.5, before the harness fix | 0.916 | 36 |
| Claude Haiku 5.5, after the harness fix | 1.000 | 0 |
| Claude Sonnet 5.5 | 1.000 | 10 |
| Claude Opus 5.5 | 1.000 | 5 |

The first live runs found two bugs in the harness, not in the models. The Anthropic adapter sent a temperature setting that the 5.5 models reject, and it cut every reply off at 2,048 tokens without checking whether the reply was finished. Haiku writes many calls and long Spanish replies in one turn, so its last call often arrived half written, and twice a cut-off sentence ended the night early. With a larger cap and one retry on a cut-off reply, Haiku went from 0.916 to 1.000 and its invalid calls went from 36 to 0. The model did not change.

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

All three Claude models score 1.000 on the standard nights, so that world no longer separates them. The runs no longer set a temperature, so scores can move a little between runs.

**Hard nights.** `frontdesk_hard` keeps the same tools and scoring and adds traps that need reading, not word matching: vague wording with no category word, a guest who says one thing is fine before naming the problem, a message that switches from English to Spanish, a guest who moved rooms and texts from the phone on file for the old one, water through a ceiling from the room above, a second complaint from a guest already owed a credit, and leaks exactly 14 and 15 days old. Each trap has its rule in `hard.md` and a wrong-agent test. The keyword agent drops from 0.606 to 0.451 on these nights, with 4.62 wrong actions per night. On 10 hard nights, Opus scored 1.000, Sonnet 0.998 and Haiku 0.996, all with 0 invalid calls. Haiku's input costs 40 times less than Opus's, for a gap of 0.004. In the first runs, all three misses came from one trap: a riser inspection for water from the room above. In both of those Haiku runs, the model saw its mistake later but had no way to cancel it. `frontdesk_hard_undo` adds a cancel tool on the same nights. On that rerun, Haiku scored 0.996 again, but it never made the inspection mistake, so it never needed the tool. Its two misses were different slips: one approved credit it never posted, and one reply in English to a guest who wrote in Spanish. Across runs, Haiku's mistakes move from night to night, so they look like random slips, not one weak spot.

## Commands

```
pip install -e .
python -m unittest discover -s tests -t .
python -m opsharness_frontdesk.baseline --seeds 0:100
python -m opsharness_frontdesk.baseline --seeds 0:100 --hard
python -m opsharness.run --env frontdesk --seeds 0:10 --max-steps 120 --workers 4 --policy anthropic:claude-haiku-5-5,anthropic:claude-sonnet-5-5,anthropic:claude-opus-5-5
python -m opsharness.run --env frontdesk_hard --seeds 0:10 --max-steps 150 --workers 4 --policy anthropic:claude-haiku-5-5,anthropic:claude-sonnet-5-5,anthropic:claude-opus-5-5
python -m opsharness.agent --project frontdesk --policy anthropic:claude-haiku-5-5

cd stackwatch
bash fetch.sh
python stackwatch.py data_leaks.csv --split 2025-07-01
python checks.py
```

The model runs need `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY` and `OPENAI_BASE_URL` for OpenRouter. Keep keys in your environment and out of the repo.
