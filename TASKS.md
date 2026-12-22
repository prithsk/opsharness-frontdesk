# Tasks

## 1. Separate the models with more nights, not harder ones
Run each model on seeds 0:50 of frontdesk_hard, so a 0.004 gap can be told apart from noise. Also score replies for made-up facts, such as a checkout time the agent never had.
Gate: a ranking with intervals that don't overlap, or a clear statement that the models tie.

## 2. Hotel data
Run stackwatch on hotel work orders with room numbers.
Gate: the same held-out split and the same fixed rules, with the floor control.
