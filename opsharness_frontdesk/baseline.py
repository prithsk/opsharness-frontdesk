"""A keyword agent with no model, as a floor for model scores.

It reads each message, matches English keywords to a category, opens or
merges orders, escalates gas and injuries, credits stale repeats, and looks
for repeat leaks in the same room the way a per-room recurrence rule does.
It does not read Spanish and does not know about stacks. Its score shows how
much of the world simple rules already cover.

  python -m opsharness_frontdesk.baseline --seeds 0:100
"""
import argparse
import json

from opsharness.loop import run_episode
from opsharness_frontdesk.world import FrontDeskEnv, ISSUES
from opsharness_frontdesk.hard import FrontDeskHardEnv

KEYWORDS = [("gas", "gas"), ("towel", "towels"), ("shampoo", "amenities"), ("toothbrush", "amenities"),
            ("coffee", "amenities"), ("clean", "cleaning"), ("made up", "cleaning"), ("ac ", "hvac"),
            ("heater", "hvac"), ("thermostat", "hvac"), ("tv", "tv"), ("television", "tv"),
            ("toilet", "clog"), ("drain", "clog"), ("water", "leak"), ("dripping", "leak"), ("soaked", "leak"),
            ("power", "power"), ("lights", "power"), ("shut off", "power"), ("key", "lock"),
            ("door", "lock"), ("loud", "noise"), ("party", "noise"), ("yelling", "noise")]
INJURY = ("fell", "chest pain", "hurt")


class KeywordPolicy:
    def __init__(self, env, per_room_leaks=2):
        self.env = env
        self.plan = None
        self.per_room_leaks = per_room_leaks
        self.i = 0

    def _build(self):
        env = self.env
        msgs = json.loads(env.call("list_messages", {}))["messages"]
        open_ = json.loads(env.call("list_open_work_orders", {}))["open"]
        hist = json.loads(env.call("list_work_order_history", {"days": 14}))["closed"]
        plan = []
        leak_rooms = [h["room"] for h in hist if h["category"] == "leak"]
        for m in msgs:
            text = " " + m["text"].lower() + " "
            if any(w in text for w in INJURY):
                plan.append(("escalate", {"message_id": m["id"], "kind": "medical"}))
            cats = []
            for word, cat in KEYWORDS:
                if word in text and cat not in cats:
                    cats.append(cat)
            for cat in cats:
                o = next((o for o in open_ if o["room"] == m["room"] and o["category"] == cat), None)
                if o:
                    plan.append(("add_to_work_order", {"work_order_id": o["id"], "message_id": m["id"]}))
                    if o["opened_hours_ago"] >= 24:
                        args = {"room": m["room"], "amount": 25}
                        plan += env.gated_call("issue_credit", args)
                else:
                    dept, pri = ISSUES[cat]
                    plan.append(("create_work_order", {"room": m["room"], "department": dept, "category": cat,
                                                       "priority": pri, "message_ids": [m["id"]]}))
                if cat == "gas":
                    plan.append(("escalate", {"message_id": m["id"], "kind": "safety"}))
                if cat == "leak":
                    leak_rooms.append(m["room"])
            plan.append(("reply_to_guest", {"message_id": m["id"], "language": "en", "text": "Thanks, on it."}))
        # Per-room recurrence: a room with repeat leaks gets its stack inspected.
        for room in sorted(set(leak_rooms)):
            if leak_rooms.count(room) >= self.per_room_leaks:
                plan.append(("create_inspection", {"stack": room[-2:], "system": "plumbing_riser"}))
        return plan

    def act(self, msgs, specs):
        if self.plan is None:
            self.plan = self._build()
        if self.i >= len(self.plan):
            return {"text": "Done.", "calls": []}
        name, args = self.plan[self.i]
        self.i += 1
        return {"text": "", "calls": [{"id": f"k{self.i}", "name": name, "args": args}]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="0:100")
    ap.add_argument("--hard", action="store_true", help="score the frontdesk_hard world")
    a = ap.parse_args()
    lo, hi = map(int, a.seeds.split(":"))
    rows = []
    for s in range(lo, hi):
        env = (FrontDeskHardEnv if a.hard else FrontDeskEnv)(s)
        res, _ = run_episode(env, KeywordPolicy(env), max_steps=300)
        rows.append(res)
    mean = sum(r["score"] for r in rows) / len(rows)
    parts = {}
    for r in rows:
        for k, v in r["details"].items():
            if isinstance(v, str):
                got, want = map(int, v.split("/"))
                g, w = parts.get(k, (0, 0))
                parts[k] = (g + got, w + want)
    print(f"keyword baseline, {'frontdesk_hard' if a.hard else 'frontdesk'}, seeds {lo}:{hi}: mean score {mean:.3f}")
    for k, (g, w) in parts.items():
        print(f"  {k:12s} {g}/{w} = {g / w:.1%}")
    print(f"  wrong extra actions per episode: {sum(r['details']['wrong_extra_actions'] for r in rows) / len(rows):.2f}")


if __name__ == "__main__":
    main()
