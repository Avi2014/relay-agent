"""Single-node SQLite state store. CAS prevents stale approvals across browser tabs."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time

import agent


class Stale(Exception):
    pass


class Store:
    def __init__(self, root, use_model=False):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.use_model = use_model
        self.path = self.root / "relay.sqlite"
        with closing(self.connect()) as db, db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, case_id INTEGER,
                    revision INTEGER, entry TEXT NOT NULL);
            """)
        keyfile = self.root / "access.json"
        if not keyfile.exists():
            keyfile.write_text(json.dumps({k: secrets.token_urlsafe(20) for k in agent.ROLES},
                                          indent=2), encoding="utf-8")
        self.keys = json.loads(keyfile.read_text(encoding="utf-8"))

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    @staticmethod
    def read(db):
        return [json.loads(row[0]) for row in db.execute("SELECT body FROM cases ORDER BY id DESC")]

    @staticmethod
    def save(db, c, start):
        c["revision"] += 1
        db.execute("INSERT OR REPLACE INTO cases VALUES (?,?)", (c["id"], json.dumps(c)))
        for entry in c["events"][start:]:
            db.execute("INSERT INTO audit(case_id,revision,entry) VALUES (?,?,?)",
                       (c["id"], c["revision"], json.dumps(entry)))

    def list(self, who):
        with closing(self.connect()) as db:
            return [dict(c, actions=agent.permissions(c, who)) for c in self.read(db)]

    def change(self, who, request):
        if who not in agent.ROLES:
            raise PermissionError("Sign in first.")
        text = request.get("text", "")
        if not isinstance(text, str) or len(text) > 2400:
            raise ValueError("Use up to 2,400 characters.")
        text = text.strip()
        action = request.get("action")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prior = self.read(db)
            if action == "create":
                if agent.ROLES[who] != "requester":
                    raise PermissionError("Only a requester can open a case.")
                if not text:
                    raise ValueError("Describe the issue first.")
                c = agent.create(prior[0]["id"]+1 if prior else 1, who, text)
                start = 0
                agent.intake(c, who, text, prior, self.root, self.use_model)
            else:
                c = next((x for x in prior if x["id"] == request.get("id")), None)
                if not c or c["revision"] != request.get("revision"):
                    raise Stale("This case changed. Refresh before acting.")
                start = len(c["events"])
                agent.apply(c, who, action, text, request.get("field"), prior, self.root, self.use_model)
            self.save(db, c, start)
            return c["id"]

    def tick(self):
        # Follow-ups survive restarts. An overdue case generates one reminder per interval.
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            cases = {c["id"]: c for c in self.read(db)}
            for c in cases.values():
                n = len(c["events"])
                if c["status"] == "Watching":
                    parent = cases[c["parent"]]
                    if parent["status"] == "Closed":
                        agent.move(c, "Validate", "Original case closed. Please verify: " + parent["resolution"])
                    elif c.get("last_parent") != parent["status"]:
                        c["last_parent"] = parent["status"]
                        agent.event(c, "Relay", "update", f"Original #{parent['id']} → {parent['status']}")
                elif c["status"] != "Closed" and c["due"] <= time.time():
                    prompt = agent.QUESTIONS.get(c["pending"], c["status"])
                    agent.event(c, "Relay", "reminder", f"Follow-up for {c['owner']}: {prompt}")
                    c["due"] = time.time() + float(os.getenv("RELAY_REMIND_SECONDS", "86400"))
                if n != len(c["events"]):
                    self.save(db, c, n)
