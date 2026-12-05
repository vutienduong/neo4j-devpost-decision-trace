"""Read-only, evidence-driven impact previews for one fictional ERP pilot."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import relate

ROOT = Path(__file__).resolve().parent
TITLE = "Decision Trace"
# Stable IDs are evidence keys, not labels entered by clients.
NODES = [
    ("invoice.qty", "evidence", "Invoice quantity", "Invoice INV-091 · line 04"),
    ("po.qty", "evidence", "Purchase order quantity", "PO-208 · line 04"),
    ("approval.owner", "evidence", "Approver assignment", "Approval matrix · case owner"),
    ("invoice.note", "evidence", "Invoice note", "Invoice INV-091 · memo only"),
    ("supplier.id", "evidence", "Approved supplier ID", "Supplier registry · SP-12"),
    ("supplier.active", "decision", "Supplier verification", "Registry still lists SP-12 as active."),
    ("quantity.check", "check", "Quantity comparison", "The approved run compared equal quantities."),
    ("owner.check", "check", "Approval routing", "Route to the accountable reviewer for this record."),
    ("invoice.approval", "decision", "Invoice approval", "Existing approval covered the compared quantities."),
    ("draft.eligibility", "decision", "ERP draft eligibility", "Draft eligibility requires current approval and reviewer routing."),
    ("pilot.boundary", "decision", "Pilot access boundary", "The pilot remains read-only; no ERP write permissions."),
    ("retest.quantity", "retest", "Replay quantity mismatch", "Run the new quantities; the expected outcome is reviewer hold if they differ."),
    ("retest.approval", "retest", "Reconfirm invoice approval", "Ask the reviewer to acknowledge the amended evidence."),
    ("retest.draft", "retest", "Replay ERP draft gate", "Verify no draft advances without current approval and correct routing."),
    ("retest.routing", "retest", "Check the new reviewer route", "Confirm the flow reaches the newly assigned reviewer."),
]
# Every DEPENDS_ON edge is directed downstream -> upstream.
EDGES = [
    ("supplier.active", "supplier.id"),
    ("quantity.check", "invoice.qty"), ("quantity.check", "po.qty"),
    ("owner.check", "approval.owner"), ("invoice.approval", "quantity.check"),
    ("draft.eligibility", "invoice.approval"), ("draft.eligibility", "owner.check"),
    ("retest.quantity", "quantity.check"), ("retest.approval", "invoice.approval"),
    ("retest.draft", "draft.eligibility"), ("retest.routing", "owner.check"),
]
BASE = {"invoice.qty": 250, "po.qty": 250, "approval.owner": "Ops reviewer", "invoice.note": "July shipment"}
SCENARIOS = {
    "quantity": {"label": "Invoice corrected", "revision": "INV-091 R2", "changes": {"invoice.qty": 260}},
    "routing": {"label": "New approval owner", "revision": "MATRIX R2", "changes": {"approval.owner": "AP team lead"}},
    "memo": {"label": "Memo edit only", "revision": "INV-091 R2", "changes": {"invoice.note": "July shipment — dock 2"}},
    "combined": {"label": "Quantity + owner", "revision": "BATCH R2", "changes": {"invoice.qty": 260, "approval.owner": "AP team lead"}},
}
IMPACT = """
MATCH p=(result:Item)-[:DEPENDS_ON*1..8]->(evidence:Item)
WHERE evidence.id IN $changed AND result.kind IN ['decision', 'check', 'retest']
RETURN result.id AS id, result.kind AS kind, result.title AS title, result.detail AS detail,
       evidence.id AS evidence, [item IN reverse(nodes(p)) | item.id] AS ids,
       [item IN reverse(nodes(p)) | item.title] AS path
ORDER BY id, evidence, size(ids), ids
"""
INVENTORY = "MATCH (i:Item) RETURN i.id AS id, i.kind AS kind, i.title AS title, i.detail AS detail ORDER BY id"


def initialize(store):
    with relate.connect(store) as db:
        if db.execute("MATCH (i:Item) RETURN count(i) AS n").single()["n"]:
            return
        db.autocommit = False
        db.execute(
            "UNWIND $items AS x CREATE (:Item {id:x.id,kind:x.kind,title:x.title,detail:x.detail})",
            {"items": [dict(zip(("id", "kind", "title", "detail"), n)) for n in NODES]},
        )
        db.execute(
            "UNWIND $edges AS e MATCH (a:Item {id:e.a}), (b:Item {id:e.b}) CREATE (a)-[:DEPENDS_ON]->(b)",
            {"edges": [{"a": a, "b": b} for a, b in EDGES]},
        )
        db.commit()


def compare(store, name):
    scenario = SCENARIOS[name]
    changed = {k: v for k, v in scenario["changes"].items() if BASE[k] != v}
    with relate.connect(store, read_only=True) as db:
        raw = [dict(r) for r in db.execute(IMPACT, {"changed": list(changed)}).fetchall()]
        inventory = [dict(r) for r in db.execute(INVENTORY).fetchall()]
        edge_count = db.execute("MATCH ()-[edge:DEPENDS_ON]->() RETURN count(edge) AS n").single()["n"]
    lookup = {r["id"]: r for r in inventory}
    impacted = {}
    for row in raw:
        if row["id"] not in impacted:
            impacted[row["id"]] = {k: row[k] for k in ("id", "kind", "title", "detail")}
            impacted[row["id"]]["paths"] = []
        paths = impacted[row["id"]]["paths"]
        if not any(p["ids"] == row["ids"] for p in paths):
            paths.append({"ids": row["ids"], "labels": row["path"]})
    return {
        "engine": "Relate", "revision": scenario["revision"], "label": scenario["label"],
        "changes": [
            {"id": k, "title": lookup[k]["title"], "source": lookup[k]["detail"], "before": BASE[k], "after": v}
            for k, v in changed.items()
        ],
        "checks": [r for r in impacted.values() if r["kind"] == "check"],
        "impacted": [r for r in impacted.values() if r["kind"] == "decision"],
        "retests": [r for r in impacted.values() if r["kind"] == "retest"],
        "retained": [r for r in inventory if r["kind"] == "decision" and r["id"] not in impacted],
        "graph": {"nodes": len(inventory), "edges": edge_count},
        "mode": "read-only preview",
    }


def handler_for(store):
    class Handler(BaseHTTPRequestHandler):
        def send_data(self, status, body, mime):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status, obj):
            self.send_data(status, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            path = urlsplit(self.path).path
            if path.startswith("/api/compare/"):
                scenario = path.removeprefix("/api/compare/")
                if scenario not in SCENARIOS:
                    return self.send_json(404, {"error": "Unknown scenario"})
                try:
                    return self.send_json(200, compare(store, scenario))
                except relate.Error:
                    self.log_error("Relate failed to read the fixture")
                    return self.send_json(503, {"error": "Couldn't read Relate graph"})
            if path == "/api/scenarios":
                return self.send_json(200, [{"id": k, "label": v["label"]} for k, v in SCENARIOS.items()])
            assets = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"), "/app.js": ("app.js", "text/javascript")}
            if path in assets:
                name, mime = assets[path]
                return self.send_data(200, (ROOT / name).read_bytes(), mime + "; charset=utf-8")
            return self.send_json(404, {"error": "Not found"})

    return Handler


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", default=str(ROOT / "pilot.rl"))
    p.add_argument("--compare", choices=SCENARIOS, help="Print one comparison as JSON instead of serving the UI")
    p.add_argument("--port", default=8847, type=int)
    p.add_argument("--host", default="127.0.0.1")
    a = p.parse_args()
    initialize(a.store)
    if a.compare:
        print(json.dumps(compare(a.store, a.compare), indent=2))
        return
    with HTTPServer((a.host, a.port), handler_for(a.store)) as server:
        print(f"{TITLE} at http://{a.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
