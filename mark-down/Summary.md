# Summary — NLP Search, RED, BLUE

Status snapshot of what's been built so far, against `build.md` and `project_spec.md`.

---

## agents/search/ — Module A (NLP search)

- `keywords.py` — breaks a raw query into keywords (stopword-stripped) and mechanical constraints (budget, weight thresholds parsed out of phrasing like "under 200 sgd").
- `vectorizer.py` / `index.py` — TF-IDF ranking over **name + description only**. Specs are deliberately excluded from the index — project_spec.md 2.3 says the description is "the mutable surface... what search matches against"; if specs leaked into ranking, every product would already be discoverable before BLUE ever edited anything, and there'd be no before/after delta (build.md's "search too good already" failure mode).
- Exposed three ways per the build.md contract (`search(query, k) -> [product_id]`, nothing else): Python (`SearchIndex.search`), HTTP (`POST /search`), CLI.
- 6 fixture products (thin-description running-shoe catalog) stand in for Module A's real catalog until one exists.

## agents/red/ — Module C (mystery shopper + report)

- `query_gen.py` — persona → natural-language query, real OpenAI call, restricted to only the persona's own fields (stated need, constraints, preferences, context) — never catalog vocabulary, per project_spec.md's no-catalog-leakage rule.
- `shopper.py` — shops via `agents.search` directly, the one cross-module import build.md's interfaces table explicitly sanctions. Logs every query as JSONL (`persona_id`, `returned`, `never_returned`, `constraint_matches`, `chosen`).
- `constraints.py` — mechanical constraint checking against specs (budget/weight), not model-judged, per build.md task 3.
- `report.py` / `classify.py` — builds `report.json`: intent clusters, the primary never-surfaced metric (kept strictly binary/judgement-free — pure log aggregation, per project_spec.md 3: "no judgement call"), and a `gaps` list classified derivable / evidence_required / not_applicable.
- 8 hand-written adversarial personas (6 seen / 2 held-out, one seed, spread across stress axes) stand in for Module B, which doesn't exist yet.
- **Verified on real data**: real search + real OpenAI query generation + real OpenAI classification produced an actual `report.json` at repo root (3 never-surfaced products, 18 gaps).

## agents/blue/ — Module D (adapter)

- `guardrail.py` — the centerpiece. Independently re-derives which spec claims are real from `product.specs` and re-checks that drafted text actually uses them; anything that fails is auto-downgraded to `evidence_request`, in code, regardless of what the report classified or what the drafter wrote (build.md: "code, not prompt").
- `drafter.py` — real OpenAI backend + an offline mechanical fallback (no network, deterministic — used by tests and available for `make demo` later).
- `triage.py` / `apply.py` — three-case triage per gap, approval-queue-shaped (`status` starts `"pending"`; `apply()` only ever touches `products/*.json` for `approved` + `edit` proposals), triggers a search re-index on change.
- **Verified on RED's real report.json**, not just fixtures: correctly turned real derivable gaps into edits, passed through real not_applicable cases, and — unscripted — the guardrail caught and downgraded one gap where RED's classifier said `derivable` but nothing in the specs actually traced.

## contracts/schemas.py

Consolidated `Product`, `Persona`, `SearchLogLine`, `Report`/`Gap`, `Proposal` into one canonical file all three modules import from, replacing the per-module duplicates each module started with.

## Tests

82 passing across all three modules (`make test`).

## Not yet built

- Module B — onboarding + persona spawning (RED currently runs against hand-written fixture personas standing in for this)
- Module E — approval-queue dashboard
- Any orchestration/sequencing layer (see below)

---

## Open question — orchestration

Raising this rather than deciding it solo, since it changes how the pieces connect.

**What the docs say:** build.md is explicit that there's no live orchestrator — "Orchestration: Plain Python scripts + Makefile. Every stage runnable alone" (section 2), "Every target runs alone. That is what lets five people test without coordinating" (section 8). project_spec.md's "Do not build" list separately excludes "Multi-agent orchestration beyond red and blue." Neither doc describes a loop that keeps refining until output is "optimal" for a given query+result — the described cycle is one before/after pass (shop → report → adapt → approve → apply → reshop → scoreboard).

**What's actually still missing**, which is a smaller thing than "an orchestrator": build.md section 8 already names `demo # full pipeline from cache, no live calls` as an intended Makefile target, and nobody's written it — just a plain script chaining the phases in order, no framework, no decision-making of its own.

Questions for the team:

1. Is "orchestration" meant as that plain sequencing script (`make demo`), or something with actual runtime decision-making (retry logic, branching on results)? The docs only support the former.
2. On "keep refining via RED/BLUE until optimal for a given query and result" — does this mean re-running the *whole batch* loop for multiple rounds until a round produces no more actionable gaps (batch-triggered each round, consistent with the spec), or tuning a page in response to *one specific query*? The second is close to what project_spec.md 2.6 calls cloaking and explicitly guards against ("an agent rewriting pages in response to a single incoming query... a judge with a commerce background will name it").
3. Who owns this piece — is it part of Module C, Module D, or its own thing, given build.md's module list doesn't currently have a slot for it?
