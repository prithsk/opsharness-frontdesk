"""The undo world: same answer key as hard nights, plus cancel_inspection."""
import unittest

from opsharness.testing import WorldContract, play
from opsharness_frontdesk.hard import FrontDeskHardEnv
from opsharness_frontdesk.undo import FrontDeskHardUndoEnv
from opsharness_frontdesk.world import stack_of


class Contract(WorldContract, unittest.TestCase):
    world = FrontDeskHardUndoEnv

    def test_every_write_tool_is_used(self):
        # cancel_inspection only undoes a mistake, so a correct plan never needs it.
        # Undo.test_cancel_restores_full_score covers it.
        pass


class Undo(unittest.TestCase):
    def test_same_nights_as_hard(self):
        for s in range(20):
            self.assertEqual(FrontDeskHardEnv(s).truth, FrontDeskHardUndoEnv(s).truth)

    def test_cancel_restores_full_score(self):
        for s in range(50):
            env = FrontDeskHardUndoEnv(s)
            m = next(m for m in env.messages.values() if m.get("drip_from"))
            stack = stack_of(m["room"])
            plan = env.oracle_plan() + [("create_inspection", {"stack": stack, "system": "plumbing_riser"}),
                                        ("cancel_inspection", {"stack": stack})]
            self.assertEqual(play(env, plan)["score"], 1.0, f"seed {s}")

    def test_wrong_inspection_still_costs_without_cancel(self):
        env = FrontDeskHardUndoEnv(0)
        m = next(m for m in env.messages.values() if m.get("drip_from"))
        plan = env.oracle_plan() + [("create_inspection", {"stack": stack_of(m["room"]), "system": "plumbing_riser"})]
        self.assertLess(play(env, plan)["score"], 1.0)


if __name__ == "__main__":
    unittest.main()
