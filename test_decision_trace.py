import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

import relate
from http.server import HTTPServer
from decision_trace import SCENARIOS, compare, initialize, handler_for


class DecisionTraceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = str(Path(directory.name) / "fixture.rl")
        initialize(self.store)

    def test_quantity_revision_precise_impact(self):
        result = compare(self.store, "quantity")
        self.assertEqual((250, 260), (result["changes"][0]["before"], result["changes"][0]["after"]))
        self.assertEqual({"invoice.approval", "draft.eligibility"}, {x["id"] for x in result["impacted"]})
        self.assertEqual({"supplier.active", "pilot.boundary"}, {x["id"] for x in result["retained"]})
        self.assertEqual({"retest.quantity", "retest.approval", "retest.draft"}, {x["id"] for x in result["retests"]})
        path = next(x for x in result["impacted"] if x["id"] == "draft.eligibility")["paths"][0]
        self.assertEqual(["invoice.qty", "quantity.check", "invoice.approval", "draft.eligibility"], path["ids"])

    def test_approver_change_does_not_reopen_quantity_approval(self):
        result = compare(self.store, "routing")
        self.assertEqual(["draft.eligibility"], [x["id"] for x in result["impacted"]])
        self.assertIn("invoice.approval", [x["id"] for x in result["retained"]])
        self.assertEqual({"retest.routing", "retest.draft"}, {x["id"] for x in result["retests"]})

    def test_unlinked_memo_changes_no_decisions(self):
        result = compare(self.store, "memo")
        self.assertEqual([], result["impacted"])
        self.assertEqual([], result["retests"])
        self.assertEqual(4, len(result["retained"]))

    def test_combined_preserves_two_paths_but_dedupes_result(self):
        result = compare(self.store, "combined")
        draft = [x for x in result["impacted"] if x["id"] == "draft.eligibility"]
        self.assertEqual(1, len(draft))
        self.assertEqual({"invoice.qty", "approval.owner"}, {x["ids"][0] for x in draft[0]["paths"]})
        self.assertEqual(4, len(result["retests"]))

    def test_new_graph_edge_changes_result_without_app_change(self):
        with relate.connect(self.store) as db:
            db.execute("MATCH (a:Item {id:'supplier.active'}), (b:Item {id:'invoice.qty'}) CREATE (a)-[:DEPENDS_ON]->(b)")
        data = compare(self.store, "quantity")
        self.assertIn("supplier.active", [x["id"] for x in data["impacted"]])
        self.assertNotIn("supplier.active", [x["id"] for x in data["retained"]])

    def test_repeat_seed_and_read_only_compare(self):
        first = compare(self.store, "quantity")
        initialize(self.store)
        for k in SCENARIOS:
            self.assertEqual("read-only preview", compare(self.store, k)["mode"])
        self.assertEqual(first, compare(self.store, "quantity"))

    def test_real_http_entry_point(self):
        with HTTPServer(("127.0.0.1", 0), handler_for(self.store)) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                origin = f"http://127.0.0.1:{server.server_port}"
                with urlopen(origin + "/") as response:
                    self.assertIn(b"Decision Trace", response.read())
                with urlopen(origin + "/api/compare/routing") as response:
                    self.assertEqual(json.load(response)["engine"], "Relate")
                with self.assertRaises(HTTPError) as failure:
                    urlopen(origin + "/api/compare/invalid")
                self.assertEqual(404, failure.exception.code)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
