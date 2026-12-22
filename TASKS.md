# Tasks

## 1. First live model run
`python -m opsharness.run --env frontdesk --seeds 0:10 --policy anthropic:claude-haiku-4-5-20251001`
Gate: no policy_error stops, and the score lands in FINDINGS.md next to the keyword agent's 0.606.

## 2. Hotel data
Run stackwatch on hotel work orders with room numbers.
Gate: the same held-out split and the same fixed rules, with the floor control.
