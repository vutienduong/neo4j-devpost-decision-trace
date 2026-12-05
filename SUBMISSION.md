# Decision Trace · Devpost draft
Relate by Neo4j · Official deadline: December 12, 2026 at 09:00 ICT (December 11, 18:00 PST) · https://relate.devpost.com/rules

**One-liner:** When pilot evidence changes, reopen only the decisions that depended on it.

**Project description:** A factory team approves an invoice-to-ERP pilot against exact quantities and a specific reviewer. After the invoice changes, a generic checklist cannot say what to reopen. Decision Trace uses a real embedded Relate graph to trace the revision through a quantity check, an approval and draft eligibility. It groups retests without losing alternative evidence paths and keeps independent decisions unchanged. The browser shows side-by-side evidence and exports a read-only receipt; no ERP, real data, key, or LLM is needed.

## Demo order · aim for 1:40, keep under 2:00
- **0:00–0:15** Set the scene: a reviewer approved a read-only pilot using the 250-unit version. The new invoice says 260.
- **0:15–0:50** Open the quantity scenario. Follow Invoice quantity → Quantity comparison → Invoice approval → ERP draft eligibility. Show the retest checklist. Supplier verification and pilot access stay independent.
- **0:50–1:05** Switch to Memo edit only. Same invoice document, different field: zero decisions reopen.
- **1:05–1:26** Choose Quantity + owner. Show the two distinct paths leading into the ERP draft gate. One checklist item, both reasons.
- **1:26–1:40** Save the JSON receipt and reveal the Cypher traversal. Explain the local graph is real; the pilot data is fictional, and no ERP write runs.

## Release checklist
- [ ] Entrant reviews/has rights to all media and final repo, and has joined via Devpost.
- [ ] Public GitHub repository with the required topic `relate` and a suitable license once approved.
- [ ] Compare fresh install commands against the public repo. State Relate dependency and significant AI coding assistance.
- [ ] Provide a working demo or an entrant-created, judge-accessible video under 2 minutes. Do not treat internal evidence footage as the qualification video.
- [ ] Review exact submission and submit before the deadline. This draft is not registration or submission.
