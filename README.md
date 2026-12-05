# Decision Trace
**Evidence changes. What needs a retest?**

A factory pilot often gets approved against a specific invoice, purchase order, and reviewer assignment. When evidence changes, an all-or-nothing reapproval throws away work; keeping everything silently is worse. Decision Trace shows the **exact dependency path** from revised evidence to each decision that needs rechecking, which approvals or checks can remain in force, and the minimum retest checklist. It never creates or approves an ERP record.

## Run the demo

Requirements: Python 3.9+ (tested here on Linux with the prebuilt Relate wheel). No Neo4j server, network credentials, API key or model is needed; package install uses PyPI.

```sh
python3 -m venv .venv
source .venv/bin/activate     # PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest -v
python decision_trace.py
```

Open <http://127.0.0.1:8847>. The service creates one persistent embedded Relate store, `pilot.rl`. Use `--store ./other-pilot.rl` for a separate sandbox. Use `python decision_trace.py --compare quantity` for the same receipt from a terminal. Supported values: `quantity`, `routing`, `memo`, `combined`. The backend listens locally by default.

### Try these four checks

| Change | Recheck | Keep |
| --- | --- | --- |
| Invoice 250 → 260 | Invoice approval and ERP draft eligibility | Supplier verification and read-only pilot boundary |
| Approver reassigned | ERP draft eligibility and routing retest | Invoice approval under the existing quantities |
| Memo edited | No dependent decisions | All four decisions |
| Quantity + approver | Both paths to the ERP draft gate; one retest entry per check | Unrelated decisions stay independent |

Click **Save JSON receipt** for evidence, changed and retained decisions, and full paths. This is a preview from a bounded, human-authored dependency graph. “Keep” means no modeled dependency changed, not proof of correctness beyond the fixture. Resolving holds, assigning owners, applying a new approval, collecting real evidence and editing ERP are intentionally out of scope.

## Why a graph instead of a list?

Items are evidence fields, verification checks, review decisions and retest tasks. `DEPENDS_ON` points from consumer to prerequisite. Input revision deltas are compared in Python; a parameterized variable-length Cypher match **in the Relate engine** returns all downstream dependents and each chain in source-to-decision order. Duplicate decisions are collapsed without dropping paths. A test adds a dependency to a previously unrelated decision and verifies that the result changes without any UI or application change. Reads of the persistent fixture use a read-only connection and there is no write endpoint. Path depth is capped at eight, sufficient for this fixture; model larger workflows separately.

Use [Relate Python client docs](https://relatedb.ai/docs/guides/embed/python/) for local inspection. Third-party package: Relate embedded engine via `relate-db`; synthetic input, original text/graphics, no external images or sound. AI coding assistance was used to implement and iterate the prototype; no AI model runs at demo/runtime. Before submitting, review the reproducibility instructions and validate the actual project yourself. See [official rules](https://relate.devpost.com/rules) for publication requirements.
