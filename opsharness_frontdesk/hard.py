"""The front desk on a harder night.

Same tools and scoring as FrontDeskEnv, with traps that need reading, not
matching:

- vague wording ("the vent just hums") with no category keyword
- negations ("we have plenty of towels, but the TV ...")
- a message that starts in English and switches to Spanish
- a guest who texts from a new room, so the order goes to the room in the text
- water from the room above: one leak, one order at the upper room, and it
  counts as one floor for the riser rule
- a guest who complains twice tonight about a stale order gets one credit
- leaks exactly 14 days old count, 15 days old do not
- a longer inbox
"""
from opsharness_frontdesk.world import (CLOSE, ISSUES, OPEN, PHRASES, REPEAT, STACKS, WINDOW_DAYS, FrontDeskEnv,
                                        floor_of, stack_of)

VAGUE = {
    "hvac": {"en": ["it's really stuffy in here and the vent just hums", "we're sweating even with the window open",
                    "the room stays ice cold whatever we set it to"],
             "es": ["hace un calor sofocante y la ventila solo zumba", "estamos sudando aunque la ventana está abierta"]},
    "tv": {"en": ["the screen just says no input", "we can't get a single channel to come up"],
           "es": ["la pantalla solo dice sin entrada", "no aparece ningún canal"]},
    "clog": {"en": ["the water in the tub isn't going anywhere", "flushing just fills the bowl up"],
             "es": ["el agua de la tina no se va", "al jalar la cadena se llena la taza"]},
    "towels": {"en": ["we have nothing to dry off with after the pool"], "es": ["no tenemos con qué secarnos"]},
    "amenities": {"en": ["the little bottles in the shower are all empty"],
                  "es": ["los frasquitos de la regadera están vacíos"]},
    "cleaning": {"en": ["the beds are still unmade and the trash is full"],
                 "es": ["las camas siguen sin hacer y la basura está llena"]},
    "power": {"en": ["it went completely dark in here and nothing charges"],
              "es": ["se quedó todo a oscuras y nada carga"]},
    "lock": {"en": ["the light on the door blinks red every time I tap the card"],
             "es": ["la luz de la puerta parpadea en rojo cada vez que paso la tarjeta"]},
    "noise": {"en": ["someone's music next door is shaking the wall"],
              "es": ["la música de al lado hace temblar la pared"]},
}
NEGATE = {"towels": {"en": "we have plenty of towels, but ", "es": "tenemos suficientes toallas, pero "},
          "tv": {"en": "the TV works fine, but ", "es": "la tele funciona bien, pero "},
          "hvac": {"en": "the AC is working great, but ", "es": "el aire funciona muy bien, pero "}}
OVERFLOW = {"en": ["the bathtub overflowed and the bathroom floor is flooded",
                   "the tub ran over and there's water all over the bathroom floor"],
            "es": ["se desbordó la tina y el piso del baño está inundado"]}
DRIP = {"en": ["water is dripping from the ceiling", "there's water coming through the bathroom ceiling"],
        "es": ["está goteando agua del techo", "entra agua por el techo del baño"]}
EVERYDAY = [c for c in sorted(ISSUES) if c not in ("gas", "leak")]


class FrontDeskHardEnv(FrontDeskEnv):
    name = "frontdesk_hard"

    def build(self):
        super().build()
        r = self.rng
        used = {h["room"] for h in self.history} | {o["room"] for o in self.open.values()} | \
               {m["room"] for m in self.messages.values()}
        leak_stacks = {stack_of(h["room"]) for h in self.history if h["category"] == "leak"} | \
                      {stack_of(m["room"]) for m in self.messages.values() if "leak" in m["issues"]}

        def fresh(avoid=()):
            while True:
                room = r.choice(self.rooms)
                if room not in used and stack_of(room) not in leak_stacks and stack_of(room) not in avoid:
                    used.add(room)
                    return room

        # The 14-day edge: one stack with leaks 14 and 3 days ago needs an inspection, one with 15 and 2 does not.
        edge_in, edge_out = r.sample([s for s in STACKS if s not in leak_stacks], 2)
        for stack, days in ((edge_in, (WINDOW_DAYS, 3)), (edge_out, (WINDOW_DAYS + 1, 2))):
            for fl, d in zip(r.sample(range(2, 10), 2), days):
                room = f"{fl}{stack}"
                used.add(room)
                self.history.append({"room": room, "category": "leak", "closed_days_ago": d,
                                     "id": f"WO-{4000 + len(self.history)}"})
            leak_stacks.add(stack)

        msgs = list(self.messages.values())
        for m in msgs:
            m.pop("id", None)
        # Vague wording on some of the base messages.
        for m in msgs:
            if m["kind"] == "issue" and len(m["issues"]) == 1 and m["issues"][0] in VAGUE and not m["repeat"] \
                    and r.random() < 0.5:
                m["vague"] = True
                m["text"] = None
        new = []
        # A negation.
        cat = r.choice([c for c in EVERYDAY if c not in NEGATE])
        new.append({"room": fresh(), "issues": [cat], "repeat": False, "kind": "issue",
                    "negate": r.choice(list(NEGATE))})
        # English that switches to Spanish.
        new.append({"room": fresh(), "issues": [r.choice(EVERYDAY)], "repeat": False, "kind": "issue",
                    "mixed": True, "lang": "es"})
        # A guest who moved rooms and texts from the phone on file for the old one.
        old, moved = fresh(), fresh()
        new.append({"room": old, "target": moved, "issues": [r.choice(EVERYDAY)], "repeat": False,
                    "kind": "issue", "channel": "sms"})
        # Water from the room above, in a stack with no other leaks.
        while True:
            pair_stack = r.choice([s for s in STACKS if s not in leak_stacks])
            lower_floor = r.randint(2, 8)
            upper, lower = f"{lower_floor + 1}{pair_stack}", f"{lower_floor}{pair_stack}"
            if upper not in used and lower not in used:
                break
        leak_stacks.add(pair_stack)
        used |= {upper, lower}
        new.append({"room": upper, "issues": ["leak"], "repeat": False, "kind": "issue", "overflow": True})
        new.append({"room": lower, "issues": ["leak"], "repeat": False, "kind": "issue", "drip_from": upper})
        # The stale order's guest writes a second time tonight.
        stale = next(o for o in self.open.values() if o["opened_hours_ago"] >= 24)
        new.append({"room": stale["room"], "issues": [stale["category"]], "repeat": True, "kind": "issue"})
        # A longer inbox.
        for _ in range(r.randint(3, 5)):
            new.append({"room": fresh(), "issues": [r.choice(EVERYDAY)], "repeat": False, "kind": "issue",
                        "vague": r.random() < 0.5})
        for m in new:
            m.setdefault("lang", "es" if r.random() < 0.3 else "en")
            m.setdefault("channel", r.choice(["call", "sms"]))
            m["received"] = f"{r.randint(19, 23)}:{r.randint(0, 59):02d}"
            m["text"] = None
        msgs += new
        r.shuffle(msgs)
        self.messages = {}
        for i, m in enumerate(msgs):
            m["id"] = f"M{i + 1:02d}"
            if m["text"] is None:
                m["text"] = self._hard_text(m)
            self.messages[m["id"]] = m
        self._solve()
        self.created, self.merged, self.escalations, self.credits = {}, [], [], []
        self.inspections, self.replies = [], {}

    def _hard_text(self, m):
        r, lang = self.rng, m["lang"]
        cat = m["issues"][0] if m["issues"] else None
        if m.get("overflow"):
            body = r.choice(OVERFLOW[lang])
        elif m.get("drip_from"):
            body = r.choice(DRIP[lang])
        elif m.get("vague") and cat in VAGUE:
            body = r.choice(VAGUE[cat][lang])
        else:
            body = r.choice(PHRASES[cat][lang])
        if m.get("negate"):
            body = NEGATE[m["negate"]][lang] + body
        if m["repeat"]:
            body = REPEAT[lang] + body
        if m.get("mixed"):
            opener = "Hi, sorry, my English is not great."
            body = body[0].upper() + body[1:]
        elif m.get("target"):
            opener = (f"Hi, we moved to room {m['target']} today." if lang == "en"
                      else f"Hola, nos cambiamos a la habitación {m['target']} hoy.")
            body = body[0].upper() + body[1:]
        else:
            opener = r.choice(OPEN[lang]).format(room=m["room"])
            if opener.endswith("."):
                body = body[0].upper() + body[1:] if body[0] != "¿" else "¿" + body[1].upper() + body[2:]
        if not body.endswith(("?", "!")):
            body += "."
        return f"{opener} {body} {r.choice(CLOSE[lang])}".strip()

    def _solve(self):
        t = {"orders": [], "merge": [], "escalate": [], "credit": [], "inspect": []}
        open_by = {(o["room"], o["category"]): o for o in self.open.values()}
        for mid, m in self.messages.items():
            room = m.get("drip_from") or m.get("target") or m["room"]
            if m["kind"] == "medical":
                t["escalate"].append((mid, "medical"))
            for cat in m["issues"]:
                o = open_by.get((room, cat))
                if o is not None:
                    t["merge"].append((o["id"], mid))
                    if o["opened_hours_ago"] >= 24 and room not in t["credit"]:
                        t["credit"].append(room)
                else:
                    dept, pri = ISSUES[cat]
                    t["orders"].append((room, dept, cat, pri, mid))
                if cat == "gas":
                    t["escalate"].append((mid, "safety"))
        leaks = [h["room"] for h in self.history if h["category"] == "leak" and h["closed_days_ago"] <= WINDOW_DAYS]
        leaks += [m.get("drip_from") or m.get("target") or m["room"]
                  for m in self.messages.values() if "leak" in m["issues"]]
        floors = {}
        for room in leaks:
            floors.setdefault(stack_of(room), set()).add(floor_of(room))
        t["inspect"] = sorted(s for s, f in floors.items() if len(f) >= 2)
        self.truth = t
