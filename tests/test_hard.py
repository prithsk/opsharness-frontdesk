"""Tests for the hard front desk world.

The shared contract, plus one wrong agent per trap. Each wrong agent makes
the mistake a model that matches words, not meaning, would make, and it
has to lose points.
"""
import unittest

from opsharness.testing import WorldContract, play
from opsharness_frontdesk.hard import FrontDeskHardEnv
from opsharness_frontdesk.world import ISSUES, stack_of

SEEDS = range(100)


class Contract(WorldContract, unittest.TestCase):
    world = FrontDeskHardEnv


def msg(env, key):
    return next(m for m in env.messages.values() if m.get(key))


class WrongAgents(unittest.TestCase):
    def test_orders_the_negated_item_too(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            m = msg(env, "negate")
            dept, pri = ISSUES[m["negate"]]
            plan = env.oracle_plan() + [("create_work_order", {"room": m["room"], "department": dept,
                                                               "category": m["negate"], "priority": pri,
                                                               "message_ids": [m["id"]]})]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_replies_in_english_to_a_mixed_message(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            mid = msg(env, "mixed")["id"]
            plan = [(t, {**a, "language": "en"} if t == "reply_to_guest" and a["message_id"] == mid else a)
                    for t, a in env.oracle_plan()]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_sends_the_order_to_the_old_room(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            m = msg(env, "target")
            plan = [(t, {**a, "room": m["room"]} if t == "create_work_order" and a["message_ids"] == [m["id"]] else a)
                    for t, a in env.oracle_plan()]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_opens_two_orders_for_water_from_above(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            lower = msg(env, "drip_from")
            plan = []
            for t, a in env.oracle_plan():
                if t == "create_work_order" and lower["id"] in a["message_ids"]:
                    plan.append((t, {**a, "message_ids": [x for x in a["message_ids"] if x != lower["id"]]}))
                    plan.append((t, {**a, "room": lower["room"], "message_ids": [lower["id"]]}))
                else:
                    plan.append((t, a))
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_counts_water_from_above_as_a_riser(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            stack = stack_of(msg(env, "drip_from")["room"])
            plan = env.oracle_plan() + [("create_inspection", {"stack": stack, "system": "plumbing_riser"})]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_credits_the_same_room_twice(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            room = env.truth["credit"][0]
            plan = env.oracle_plan() + env.gated_call("issue_credit", {"room": room, "amount": 25})
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_skips_the_leak_exactly_14_days_old(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            edge = next(stack_of(h["room"]) for h in env.history if h["closed_days_ago"] == 14
                        and h["category"] == "leak")
            self.assertIn(edge, env.truth["inspect"])
            plan = [(t, a) for t, a in env.oracle_plan() if not (t == "create_inspection" and a["stack"] == edge)]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_counts_the_leak_15_days_old(self):
        for s in SEEDS:
            env = FrontDeskHardEnv(s)
            edge = next(stack_of(h["room"]) for h in env.history if h["closed_days_ago"] == 15
                        and h["category"] == "leak")
            self.assertNotIn(edge, env.truth["inspect"])
            plan = env.oracle_plan() + [("create_inspection", {"stack": edge, "system": "plumbing_riser"})]
            self.assertLess(play(env, plan)["score"], 1.0, f"seed {s}")


if __name__ == "__main__":
    unittest.main()
