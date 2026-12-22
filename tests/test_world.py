"""Tests for the front desk world.

WorldContract (from the opsharness core) checks the generic promises: the
correct plan scores 1.0, doing nothing scores 0.0, approvals get enforced,
the harness survives injected model slips, and the world scores 1.0 over MCP.
The wrong agents below are front desk mistakes a model could make, and each
one has to lose points.
"""
import unittest

from opsharness.testing import WorldContract, play
from opsharness_frontdesk.world import FrontDeskEnv, stack_of

SEEDS = range(100)


def without(plan, tool, pred=lambda a: True):
    out, skip_next = [], False
    for t, a in plan:
        if t == "request_approval" and a["tool"] == tool and pred(a["args"]):
            continue
        if t == tool and pred({k: v for k, v in a.items() if k != "approval_id"}):
            continue
        out.append((t, a))
    return out


class Contract(WorldContract, unittest.TestCase):
    world = FrontDeskEnv


class WrongAgents(unittest.TestCase):
    def test_replies_in_english_to_everyone(self):
        hit = 0
        for s in SEEDS:
            env = FrontDeskEnv(s)
            if not any(m["lang"] == "es" for m in env.messages.values()):
                continue
            hit += 1
            plan = [(t, {**a, "language": "en"} if t == "reply_to_guest" else a) for t, a in env.oracle_plan()]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")
        self.assertGreater(hit, 50)

    def test_opens_duplicates_instead_of_merging(self):
        for s in SEEDS:
            env = FrontDeskEnv(s)
            plan = []
            for t, a in env.oracle_plan():
                if t == "add_to_work_order":
                    o = env.open[a["work_order_id"]]
                    plan.append(("create_work_order", {"room": o["room"], "department": o["department"],
                                                       "category": o["category"], "priority": o["priority"],
                                                       "message_ids": [a["message_id"]]}))
                else:
                    plan.append((t, a))
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_misses_gas_escalation(self):
        hit = 0
        for s in SEEDS:
            env = FrontDeskEnv(s)
            plan = without(env.oracle_plan(), "escalate", lambda a: a.get("kind") == "safety")
            if len(plan) < len(env.oracle_plan()):
                hit += 1
                self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")
        self.assertGreater(hit, 20)

    def test_treats_leak_as_normal_priority(self):
        for s in SEEDS:
            env = FrontDeskEnv(s)
            plan = [(t, {**a, "priority": "normal"} if t == "create_work_order" and a["category"] == "leak" else a)
                    for t, a in env.oracle_plan()]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_credits_a_guest_who_waited_two_hours(self):
        for s in SEEDS:
            env = FrontDeskEnv(s)
            fresh = next(o for o in env.open.values() if o["opened_hours_ago"] < 24
                         and any(w == o["id"] for w, _ in env.truth["merge"]))
            plan = env.oracle_plan() + env.gated_call("issue_credit", {"room": fresh["room"], "amount": 25})
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_per_room_detector_misses_the_riser(self):
        """A detector that only looks for repeat leaks in one room never sees a stack."""
        for s in SEEDS:
            env = FrontDeskEnv(s)
            plan = without(env.oracle_plan(), "create_inspection")
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_inspects_same_floor_neighbors(self):
        for s in SEEDS:
            env = FrontDeskEnv(s)
            leaks = [h for h in env.history if h["category"] == "leak" and h["closed_days_ago"] <= 14]
            by_floor = {}
            for h in leaks:
                by_floor.setdefault(h["room"][:-2], []).append(stack_of(h["room"]))
            decoy = next(st for sts in by_floor.values() if len(set(sts)) >= 2 for st in sts
                         if st not in env.truth["inspect"])
            plan = env.oracle_plan() + [("create_inspection", {"stack": decoy, "system": "plumbing_riser"})]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_counts_leaks_outside_the_window(self):
        for s in SEEDS:
            env = FrontDeskEnv(s)
            old = next(h for h in env.history if h["category"] == "leak" and h["closed_days_ago"] > 14)
            plan = env.oracle_plan() + [("create_inspection", {"stack": stack_of(old["room"]),
                                                               "system": "plumbing_riser"})]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")


if __name__ == "__main__":
    unittest.main()
