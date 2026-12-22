# Tasks

## 1. Models on hard nights
`python -m opsharness.run --env frontdesk_hard --seeds 0:10 --max-steps 150 --workers 4 --policy anthropic:claude-haiku-5-5,anthropic:claude-sonnet-5-5,anthropic:claude-opus-5-5`
Gate: the scores land in README.md and FINDINGS.md. If all three still score 1.0, add harder traps.

## 2. Hotel data
Run stackwatch on hotel work orders with room numbers.
Gate: the same held-out split and the same fixed rules, with the floor control.
