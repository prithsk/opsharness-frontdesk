# Findings

Newest first.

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
