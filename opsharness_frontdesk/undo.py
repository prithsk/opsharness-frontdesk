"""Hard nights plus one tool: cancel_inspection.

Same seeds, rules and scoring as frontdesk_hard. The only change is a way
to take back a riser inspection, so a run on both worlds shows how much of
the gap comes from mistakes an agent sees but can't undo.
"""
import random

from opsharness.core import Tool, ToolError
from opsharness_frontdesk.hard import FrontDeskHardEnv


class FrontDeskHardUndoEnv(FrontDeskHardEnv):
    name = "frontdesk_hard_undo"

    def build(self):
        # Seed from the hard world's name so seed N here is the same night as seed N there.
        self.rng = random.Random(f"frontdesk_hard:{self.seed}")
        super().build()

    def cancel_inspection(self, stack):
        before = len(self.inspections)
        self.inspections = [(s, sys) for s, sys in self.inspections if s != stack]
        if len(self.inspections) == before:
            raise ToolError(f"no inspection ordered for stack '{stack}'")
        return {"cancelled": f"inspection in stack {stack}"}

    def env_tools(self):
        return super().env_tools() + [
            Tool("cancel_inspection", "Cancel a riser inspection you ordered tonight.",
                 {"stack": {"type": "string"}}, self.cancel_inspection, ["stack"])]
