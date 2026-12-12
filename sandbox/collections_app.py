"""Synthetic collections service. Intentionally defective base for isolated reviews."""
import sqlite3

# Amounts are in whole synthetic units. A retry is a second delivery of the same ID.
EVENTS = [
    ("north", "a", 300, "posted"), ("north", "b", 200, "posted"),
    ("north", "c", 100, "pending"), ("north", "d", 50, "void"),
    ("south", "e", 300, "posted"), ("south", "f", 300, "posted"),
    ("south", "e", 300, "posted"), ("south", "g", 40, "pending"),
]
LEDGER = {"north": 500, "south": 600}
POLICIES = [
    {"start": 9, "end": 20, "version": "OPS-7 v1", "status": "retired", "zone": "branch local"},
    {"start": 9, "end": 19, "version": "OPS-7 v2", "status": "current", "zone": "branch local"},
]
CONFIG = {"north": 19, "south": 18}
LOG = {"north": "N-18 | GET /collections | 4 rows, includes 2 non-posted",
       "south": "S-41 | retry for payment e | 4 rows, 3 distinct IDs"}
QUERY = "SELECT SUM(amount) FROM payments WHERE region = ?"


def dashboard(region):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE payments(region, payment_id, amount INTEGER, state)")
        db.executemany("INSERT INTO payments VALUES (?,?,?,?)", EVENTS)
        rows = db.execute("SELECT * FROM payments WHERE region = ?", (region,)).fetchall()
        return {"region": region, "total": db.execute(QUERY, (region,)).fetchone()[0] or 0,
                "ledger": LEDGER.get(region, 0), "rows": rows, "log": LOG.get(region, "")}
    finally:
        db.close()


def dial(region, hour):
    current = [p for p in POLICIES if p["status"] == "current"]
    if len(current) != 1:
        return {"conflict": True, "records": POLICIES}
    return {"allowed": 9 <= hour < CONFIG[region],
            "configured_end": CONFIG[region], "policy": current[0],
            "ignored": [p["version"] for p in POLICIES if p["status"] == "retired"],
            "log": f"Dialer | {region} | local hour {hour} | evaluated branch window"}
