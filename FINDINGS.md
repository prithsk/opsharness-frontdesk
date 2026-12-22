# Findings

Newest first.

## 2026-12-22, hard nights
- Opus, 10 hard nights: 1.000, with 0 invalid calls. Final ranking: Opus 1.000, Sonnet 0.998, Haiku 0.996. The gap is too small to rank them with 10 nights.
- Cancel tool (frontdesk_hard_undo, the same nights plus cancel_inspection), Haiku: 0.996. Haiku made no riser mistake this time, so it never called the tool, and the test of the tool is still open. Seed 7 missed because Haiku got approval for a credit and never posted it. Seed 8 missed because Haiku answered a Spanish message in English. In the earlier run, the same seeds missed for other reasons.
- Haiku again told the seed 8 guest checkout was 11:00 AM and then took it back. That's 2 runs out of 2 on the same night.
- New world frontdesk_hard with seven traps: vague wording, negation, mixed language, a moved guest, water from above, a double complaint and the 14-day edge. Oracle 1.0 and noop 0.0 on 100 seeds, and the shared contract passes.
- Live models, 10 hard nights each: Haiku 0.996, Sonnet 0.998, with 0 invalid calls after the v0.2.1 fix. Opus didn't run because the account hit its API spend cap.
- Every miss (Haiku seeds 1 and 8, Sonnet seed 5) is the same mistake: an inspection for the stack of a water-from-above pair. The other six traps produced no misses.
- Haiku noticed the wrong inspection afterwards in both runs and asked a manager to cancel it. The world has no cancel tool, so the mistake stuck.
- Gap in scoring: Haiku seed 8 first told a guest checkout was 11:00 AM, a fact it never had, then corrected the reply itself. Replies are scored on language only, so a made-up fact would not lose points.
- Keyword agent: 0.451 on hard nights against 0.606 on standard nights. Work orders right 43% of the time, riser inspections 0%, 4.62 wrong actions per night.

## 2026-12-22, first live model runs
- Runs runs/20261222-154412 and runs/20261222-155325, 10 seeds each, kept local.
- Two harness bugs surfaced on the first live call. The 5.5 models reject the temperature setting the adapter sent, and the adapter cut replies off at 2,048 tokens without reading stop_reason. Both are fixed in opsharness.
- Haiku 5.5 went from 0.916 with 36 invalid calls to 1.000 with 0 after the fix. Every lost point before the fix traced to a cut-off reply or two model slips: a safety escalation for a leak and an inspection on a stack with one leaking floor.
- Sonnet 5.5 and Opus 5.5 scored 1.000 on all 10 nights. The world no longer separates the three models, so the next step is harder nights.

## 2026-12-22, stackwatch on public leak data
- Data: 191,919 NYC HPD water-leak complaints, Jan 2023 to Dec 22 2026. 75% have an apartment that reads as a floor and a line. Results in stackwatch/results_heldout.txt and results_checks.txt.
- Rules fixed in advance: 14-day window, 2 leaks for the per-unit rule, 2 floors for the stack rule, 2 lines for the floor control.
- Held out from July 2025: stack alerts reached a new floor within 30 days 8.3% of the time, per-unit alerts 4.7%, floor control 6.3%. Stack over per-unit is 1.79x, by-building 95% interval 1.40 to 2.23, with 68% fewer alerts.
- Replication, 2023 to June 2025: 9.5% vs 4.0%, 2.36x.
- Weak spot: raw lift of same line over same floor is 1.17x held out and 1.02x earlier. The vertical effect is small in NYC apartments.
- Exploratory, not tested in advance: the next same-line leak lands one floor up more often than one floor down, 669 to 475.

## 2026-12-22, front desk world
- Oracle 1.0 and noop 0.0 on 100 seeds. Chaos policy and MCP path pass the shared contract.
- Wrong agents that lose points: English replies to Spanish guests, duplicate orders, a missed gas escalation, a leak at normal priority, a credit for a two-hour wait, no riser inspection, inspection of same-floor neighbors, counting a leak older than 14 days.
- Keyword agent: 0.606 mean, 0% of riser inspections, 1.43 wrong actions per night.
