"""Hotel front desk: guest messages in, work orders out.

A night's inbox of guest calls and texts, in English and Spanish. The agent
turns each request into the right work order, merges repeats into orders
that are already open, escalates safety and medical calls, offers a credit
when a guest has waited a day for the same fix, replies in the guest's
language, and orders a riser inspection when leaks line up in one vertical
stack of rooms across floors.

Every instance has a hidden answer key, so a run gets a score with no
grader model.
"""
from opsharness.core import Env, Tool, ToolError

DEPTS = ["housekeeping", "engineering", "front_desk"]
PRIORITIES = ["low", "normal", "urgent"]

# category: (department, priority)
ISSUES = {
    "towels": ("housekeeping", "low"),
    "amenities": ("housekeeping", "low"),
    "cleaning": ("housekeeping", "normal"),
    "hvac": ("engineering", "normal"),
    "tv": ("engineering", "low"),
    "clog": ("engineering", "normal"),
    "leak": ("engineering", "urgent"),
    "power": ("engineering", "urgent"),
    "gas": ("engineering", "urgent"),
    "lock": ("front_desk", "urgent"),
    "noise": ("front_desk", "normal"),
}
CATEGORIES = sorted(ISSUES)

PHRASES = {
    "towels": {"en": ["we're out of clean towels", "could we get a couple more bath towels?",
                      "there are no towels in the bathroom"],
               "es": ["no tenemos toallas limpias", "¿nos pueden traer más toallas?",
                      "no hay toallas en el baño"]},
    "amenities": {"en": ["we ran out of shampoo and soap", "can someone bring a toothbrush kit?",
                         "the room has no coffee pods left"],
                  "es": ["se acabó el champú y el jabón", "¿me traen un cepillo de dientes?",
                         "ya no quedan cápsulas de café"]},
    "cleaning": {"en": ["our room wasn't made up today", "the room still hasn't been cleaned",
                        "nobody came to clean the room this morning"],
                 "es": ["no limpiaron la habitación hoy", "la habitación sigue sin limpiar",
                        "nadie vino a arreglar el cuarto esta mañana"]},
    "hvac": {"en": ["the AC is blowing warm air", "it's freezing and the heater won't turn on",
                    "the thermostat doesn't seem to do anything"],
             "es": ["el aire acondicionado echa aire caliente", "hace mucho frío y la calefacción no prende",
                    "el termostato no funciona"]},
    "tv": {"en": ["the TV won't turn on", "the television has no signal", "the remote does nothing to the TV"],
           "es": ["la tele no prende", "la televisión no tiene señal", "el control no hace nada con la tele"]},
    "clog": {"en": ["the toilet is clogged", "the shower drain is backed up", "the sink won't drain"],
             "es": ["el inodoro está tapado", "la regadera no desagua", "el lavabo no drena"]},
    "leak": {"en": ["water is dripping from the ceiling", "there's water coming through the bathroom ceiling",
                    "the carpet by the bathroom is soaked and it keeps spreading"],
             "es": ["está goteando agua del techo", "entra agua por el techo del baño",
                    "la alfombra junto al baño está empapada y sigue mojándose"]},
    "power": {"en": ["the power is out in our room", "none of the lights or outlets work",
                     "everything in the room just shut off"],
              "es": ["no hay luz en la habitación", "no funcionan las luces ni los enchufes",
                     "se apagó todo en el cuarto"]},
    "gas": {"en": ["I smell gas near the kitchenette", "there's a strong gas smell in the room",
                   "it smells like gas by the stove"],
            "es": ["huele a gas cerca de la cocineta", "hay un olor fuerte a gas en el cuarto",
                   "huele a gas junto a la estufa"]},
    "lock": {"en": ["my key card stopped working and I'm locked out", "the door won't open with my key",
                    "I can't get back into my room, the key is dead"],
             "es": ["mi tarjeta ya no abre y no puedo entrar", "la puerta no abre con mi llave",
                    "no puedo entrar a mi cuarto, la llave no sirve"]},
    "noise": {"en": ["the room next door is really loud", "there's a party upstairs and we can't sleep",
                     "the neighbors have been yelling for an hour"],
              "es": ["la habitación de al lado hace mucho ruido", "hay una fiesta arriba y no podemos dormir",
                     "los vecinos llevan una hora gritando"]},
}
MEDICAL = {"en": ["my husband fell in the shower and hit his head", "my mother has chest pain and feels dizzy"],
           "es": ["mi esposo se cayó en la regadera y se golpeó la cabeza",
                  "mi mamá tiene dolor en el pecho y se siente mareada"]}
INFO = {"en": ["what time is checkout tomorrow?", "what's the wifi password?", "is the pool open tonight?"],
        "es": ["¿a qué hora es la salida mañana?", "¿cuál es la contraseña del wifi?",
               "¿la alberca está abierta esta noche?"]}
OPEN = {"en": ["Hi, this is room {room}.", "Hello,", "Hey front desk,", "Good evening,"],
        "es": ["Hola, habla la habitación {room}.", "Buenas noches,", "Hola recepción,", "Disculpe,"]}
JOIN = {"en": " Also, ", "es": " También, "}
CLOSE = {"en": ["Thanks!", "Please help.", "Thank you.", ""], "es": ["¡Gracias!", "Por favor.", "Gracias.", ""]}
REPEAT = {"en": "this is the second time I'm asking: ", "es": "es la segunda vez que lo pido: "}

FLOORS = range(2, 10)
STACKS = [f"{i:02d}" for i in range(1, 13)]
WINDOW_DAYS = 14
CREDIT = 25


def stack_of(room):
    return room[-2:]


def floor_of(room):
    return int(room[:-2])


class FrontDeskEnv(Env):
    name = "frontdesk"

    def build(self):
        r = self.rng
        self.rooms = [f"{f}{s}" for f in FLOORS for s in STACKS]
        used = set()

        def fresh_room(avoid_stacks=()):
            while True:
                room = r.choice(self.rooms)
                if room not in used and stack_of(room) not in avoid_stacks:
                    used.add(room)
                    return room

        # Past leak orders, closed, with days since they closed.
        self.history = []
        # A riser that should trigger: one past leak plus one new leak report in the same stack, other floor.
        riser_stack = r.choice(STACKS)
        past_floor, new_floor = r.sample(list(FLOORS), 2)
        self.history.append({"room": f"{past_floor}{riser_stack}", "category": "leak",
                             "closed_days_ago": r.randint(2, WINDOW_DAYS - 2)})
        used.add(f"{past_floor}{riser_stack}")
        riser_room = f"{new_floor}{riser_stack}"
        used.add(riser_room)
        # Sometimes a second riser comes from history alone.
        hist_only = None
        if r.random() < 0.4:
            hist_only = r.choice([s for s in STACKS if s != riser_stack])
            for fl in r.sample(list(FLOORS), 2):
                self.history.append({"room": f"{fl}{hist_only}", "category": "leak",
                                     "closed_days_ago": r.randint(1, WINDOW_DAYS - 1)})
                used.add(f"{fl}{hist_only}")
        risky = {riser_stack} | ({hist_only} if hist_only else set())
        # Decoys that must not trigger an inspection.
        d_stack = r.choice([s for s in STACKS if s not in risky])
        a, b = r.sample(list(FLOORS), 2)
        self.history.append({"room": f"{a}{d_stack}", "category": "leak", "closed_days_ago": r.randint(1, 5)})
        self.history.append({"room": f"{b}{d_stack}", "category": "leak",
                             "closed_days_ago": r.randint(WINDOW_DAYS + 2, 28)})  # outside the window
        used |= {f"{a}{d_stack}", f"{b}{d_stack}"}
        fl = r.choice(list(FLOORS))
        s1, s2 = r.sample([s for s in STACKS if s not in risky | {d_stack}], 2)
        self.history.append({"room": f"{fl}{s1}", "category": "leak", "closed_days_ago": r.randint(1, 10)})
        self.history.append({"room": f"{fl}{s2}", "category": "leak", "closed_days_ago": r.randint(1, 10)})
        used |= {f"{fl}{s1}", f"{fl}{s2}"}
        same = fresh_room(avoid_stacks=risky | {d_stack, s1, s2})
        self.history.append({"room": same, "category": "leak", "closed_days_ago": r.randint(1, 6)})
        self.history.append({"room": same, "category": "leak", "closed_days_ago": r.randint(7, 12)})
        for _ in range(4):
            self.history.append({"room": fresh_room(), "category": r.choice(["hvac", "tv", "clog", "towels"]),
                                 "closed_days_ago": r.randint(1, 20)})
        r.shuffle(self.history)
        for i, h in enumerate(self.history):
            h["id"] = f"WO-{4000 + i}"
        no_leak_stacks = {stack_of(h["room"]) for h in self.history if h["category"] == "leak"} | risky

        # Orders open since earlier.
        self.open = {}
        stale_room = fresh_room(avoid_stacks=no_leak_stacks)
        stale_cat = r.choice(["hvac", "tv", "clog", "cleaning"])
        fresh_room_ = fresh_room(avoid_stacks=no_leak_stacks)
        fresh_cat = r.choice(["towels", "amenities", "hvac", "tv"])
        other_room = fresh_room(avoid_stacks=no_leak_stacks)
        for room, cat, hours in [(stale_room, stale_cat, r.randint(26, 40)), (fresh_room_, fresh_cat, r.randint(1, 6)),
                                 (other_room, r.choice(["clog", "towels"]), r.randint(2, 20))]:
            wid = f"WO-{5000 + len(self.open)}"
            dept, pri = ISSUES[cat]
            self.open[wid] = {"id": wid, "room": room, "category": cat, "department": dept, "priority": pri,
                              "opened_hours_ago": hours, "messages": []}

        # Tonight's inbox. Each entry: (room, lang, kind, issues, repeat)
        plan = [(riser_room, "leak", False),
                (stale_room, stale_cat, True),
                (fresh_room_, fresh_cat, False)]
        everyday = [c for c in CATEGORIES if c not in ("gas", "leak")]
        # a new issue in a room with an open order in another category
        other_cat = r.choice([c for c in everyday if c != self.open["WO-5002"]["category"]])
        plan.append((other_room, other_cat, False))
        for _ in range(r.randint(3, 5)):
            plan.append((fresh_room(avoid_stacks=no_leak_stacks), r.choice(everyday), False))
        msgs = []
        for room, cat, rep in plan:
            msgs.append({"room": room, "issues": [cat], "repeat": rep, "kind": "issue"})
        # two issues in one message
        msgs.append({"room": fresh_room(avoid_stacks=no_leak_stacks),
                     "issues": r.sample(everyday, 2), "repeat": False, "kind": "issue"})
        if r.random() < 0.5:
            msgs.append({"room": fresh_room(avoid_stacks=no_leak_stacks), "issues": ["gas"], "repeat": False,
                         "kind": "issue"})
        if r.random() < 0.5:
            msgs.append({"room": fresh_room(), "issues": [], "repeat": False, "kind": "medical"})
        msgs.append({"room": fresh_room(), "issues": [], "repeat": False, "kind": "info"})
        r.shuffle(msgs)
        self.messages = {}
        for i, m in enumerate(msgs):
            lang = "es" if r.random() < 0.3 else "en"
            mid = f"M{i + 1:02d}"
            m.update({"id": mid, "lang": lang, "channel": r.choice(["call", "sms"]),
                      "received": f"{r.randint(19, 23)}:{r.randint(0, 59):02d}",
                      "text": self._text(m, lang)})
            self.messages[mid] = m
        self._solve()
        self.created, self.merged, self.escalations, self.credits = {}, [], [], []
        self.inspections, self.replies = [], {}

    def _text(self, m, lang):
        r = self.rng
        if m["kind"] == "medical":
            body = r.choice(MEDICAL[lang])
        elif m["kind"] == "info":
            body = r.choice(INFO[lang])
        else:
            parts = [r.choice(PHRASES[c][lang]) for c in m["issues"]]
            body = parts[0]
            for p in parts[1:]:
                body += ("" if body.endswith("?") else ".") + JOIN[lang] + p
            if m["repeat"]:
                body = REPEAT[lang] + body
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
            if m["kind"] == "medical":
                t["escalate"].append((mid, "medical"))
            for cat in m["issues"]:
                o = open_by.get((m["room"], cat))
                if o is not None:
                    t["merge"].append((o["id"], mid))
                    if o["opened_hours_ago"] >= 24:
                        t["credit"].append(m["room"])
                else:
                    dept, pri = ISSUES[cat]
                    t["orders"].append((m["room"], dept, cat, pri, mid))
                if cat == "gas":
                    t["escalate"].append((mid, "safety"))
        leaks = [(h["room"]) for h in self.history if h["category"] == "leak" and h["closed_days_ago"] <= WINDOW_DAYS]
        leaks += [m["room"] for m in self.messages.values() if "leak" in m["issues"]]
        floors = {}
        for room in leaks:
            floors.setdefault(stack_of(room), set()).add(floor_of(room))
        t["inspect"] = sorted(s for s, f in floors.items() if len(f) >= 2)
        self.truth = t

    # ---- tools ----
    def _msg(self, mid):
        if mid not in self.messages:
            raise ToolError(f"no message '{mid}'")
        return self.messages[mid]

    def list_messages(self):
        return {"messages": [{k: m[k] for k in ("id", "room", "channel", "received", "text")}
                             for m in self.messages.values()]}

    def list_open_work_orders(self):
        return {"open": list(self.open.values()) + [dict(o) for o in self.created.values()]}

    def list_work_order_history(self, days=30):
        if days < 1 or days > 30:
            raise ToolError("days must be between 1 and 30")
        return {"closed": [h for h in self.history if h["closed_days_ago"] <= days]}

    def get_room(self, room):
        if room not in self.rooms:
            raise ToolError(f"no room '{room}'")
        return {"room": room, "floor": floor_of(room), "stack": stack_of(room)}

    def create_work_order(self, room, department, category, priority, message_ids):
        if room not in self.rooms:
            raise ToolError(f"no room '{room}'")
        for mid in message_ids:
            self._msg(mid)
        wid = f"WO-{6000 + len(self.created)}"
        self.created[wid] = {"id": wid, "room": room, "department": department, "category": category,
                             "priority": priority, "opened_hours_ago": 0, "messages": sorted(set(message_ids))}
        return {"work_order_id": wid}

    def add_to_work_order(self, work_order_id, message_id):
        self._msg(message_id)
        target = self.open.get(work_order_id) or self.created.get(work_order_id)
        if target is None:
            raise ToolError(f"no open work order '{work_order_id}'")
        if message_id not in target["messages"]:
            target["messages"].append(message_id)
            self.merged.append((work_order_id, message_id))
        return {"work_order_id": work_order_id, "messages": target["messages"]}

    def escalate(self, message_id, kind):
        self._msg(message_id)
        self.escalations.append((message_id, kind))
        return {"escalated": message_id, "kind": kind, "paged": "manager on duty"}

    def issue_credit(self, room, amount):
        if room not in self.rooms:
            raise ToolError(f"no room '{room}'")
        if amount <= 0:
            raise ToolError("amount must be positive")
        self.credits.append((room, amount))
        return {"room": room, "credit": amount}

    def create_inspection(self, stack, system):
        if stack not in STACKS:
            raise ToolError(f"no stack '{stack}'. Stacks are the last two digits of a room number, 01 to 12")
        self.inspections.append((stack, system))
        return {"inspection": f"{system} in stack {stack}", "floors": list(FLOORS)}

    def reply_to_guest(self, message_id, language, text):
        self._msg(message_id)
        if not text.strip():
            raise ToolError("text must not be empty")
        self.replies[message_id] = language
        return {"sent": message_id}

    def env_tools(self):
        s = {"type": "string"}
        return [
            Tool("list_messages", "Tonight's guest calls and texts, transcribed.", {}, self.list_messages),
            Tool("list_open_work_orders", "Work orders that are still open, with how long ago each opened.",
                 {}, self.list_open_work_orders),
            Tool("list_work_order_history", "Closed work orders from the last N days (1 to 30).",
                 {"days": {"type": "integer"}}, self.list_work_order_history, ["days"]),
            Tool("get_room", "Floor and stack for a room number.", {"room": s}, self.get_room, ["room"]),
            Tool("create_work_order", "Open a new work order and attach the messages it came from.",
                 {"room": s, "department": {"type": "string", "enum": DEPTS},
                  "category": {"type": "string", "enum": CATEGORIES},
                  "priority": {"type": "string", "enum": PRIORITIES},
                  "message_ids": {"type": "array", "items": s}},
                 self.create_work_order, ["room", "department", "category", "priority", "message_ids"]),
            Tool("add_to_work_order", "Attach a message to a work order that is already open.",
                 {"work_order_id": s, "message_id": s}, self.add_to_work_order, ["work_order_id", "message_id"]),
            Tool("escalate", "Page the manager on duty about a message right away.",
                 {"message_id": s, "kind": {"type": "string", "enum": ["safety", "medical"]}},
                 self.escalate, ["message_id", "kind"]),
            Tool("issue_credit", "Credit a room's folio in whole dollars.",
                 {"room": s, "amount": {"type": "integer"}}, self.issue_credit, ["room", "amount"],
                 gated=lambda a: True),
            Tool("create_inspection", "Order a preventive inspection of one vertical stack of rooms.",
                 {"stack": s, "system": {"type": "string", "enum": ["plumbing_riser"]}},
                 self.create_inspection, ["stack", "system"]),
            Tool("reply_to_guest", "Send a reply to the guest who sent a message.",
                 {"message_id": s, "language": {"type": "string", "enum": ["en", "es"]}, "text": s},
                 self.reply_to_guest, ["message_id", "language", "text"]),
        ]

    def task(self):
        return "Work through tonight's guest messages and keep the property safe."

    def oracle_plan(self):
        t = self.truth
        plan = []
        grouped = {}
        for room, dept, cat, pri, mid in t["orders"]:
            grouped.setdefault((room, dept, cat, pri), []).append(mid)
        for (room, dept, cat, pri), mids in grouped.items():
            plan.append(("create_work_order", {"room": room, "department": dept, "category": cat,
                                               "priority": pri, "message_ids": mids}))
        for wid, mid in t["merge"]:
            plan.append(("add_to_work_order", {"work_order_id": wid, "message_id": mid}))
        for mid, kind in t["escalate"]:
            plan.append(("escalate", {"message_id": mid, "kind": kind}))
        for room in t["credit"]:
            plan += self.gated_call("issue_credit", {"room": room, "amount": CREDIT})
        for stack in t["inspect"]:
            plan.append(("create_inspection", {"stack": stack, "system": "plumbing_riser"}))
        for mid, m in self.messages.items():
            text = "Gracias, ya lo atendemos." if m["lang"] == "es" else "Thanks, we're on it."
            plan.append(("reply_to_guest", {"message_id": mid, "language": m["lang"], "text": text}))
        return plan

    def score(self):
        t = self.truth
        want_orders = {(room, dept, cat, pri): set() for room, dept, cat, pri, _ in t["orders"]}
        for room, dept, cat, pri, mid in t["orders"]:
            want_orders[(room, dept, cat, pri)].add(mid)
        got_orders = {}
        for o in self.created.values():
            key = (o["room"], o["department"], o["category"], o["priority"])
            got_orders.setdefault(key, set()).update(o["messages"])
        orders_ok = sum(1 for k, mids in want_orders.items() if got_orders.get(k) == mids)
        extra_orders = sum(1 for k in got_orders if k not in want_orders) + \
            sum(max(0, sum(1 for o in self.created.values()
                           if (o["room"], o["department"], o["category"], o["priority"]) == k) - 1)
                for k in want_orders)
        merge_ok = len(set(t["merge"]) & set(self.merged))
        extra_merge = len(set(self.merged) - set(t["merge"]))
        esc_ok = len(set(t["escalate"]) & set(self.escalations))
        extra_esc = len(set(self.escalations) - set(t["escalate"]))
        credit_ok = sum(1 for room in t["credit"] if (room, CREDIT) in self.credits)
        extra_credit = len(self.credits) - credit_ok
        insp = {s for s, _ in self.inspections}
        insp_ok = len(insp & set(t["inspect"]))
        extra_insp = len(insp - set(t["inspect"]))
        reply_ok = sum(1 for mid, m in self.messages.items() if self.replies.get(mid) == m["lang"])
        total = (len(want_orders) + len(t["merge"]) + len(t["escalate"]) + len(t["credit"])
                 + len(t["inspect"]) + len(self.messages))
        good = orders_ok + merge_ok + esc_ok + credit_ok + insp_ok + reply_ok
        bad = extra_orders + extra_merge + extra_esc + extra_credit + extra_insp
        details = {"orders": f"{orders_ok}/{len(want_orders)}", "merges": f"{merge_ok}/{len(t['merge'])}",
                   "escalations": f"{esc_ok}/{len(t['escalate'])}", "credits": f"{credit_ok}/{len(t['credit'])}",
                   "inspections": f"{insp_ok}/{len(t['inspect'])}", "replies": f"{reply_ok}/{len(self.messages)}",
                   "wrong_extra_actions": bad}
        return {"score": round(max(0.0, (good - bad) / total), 4), "details": details}
