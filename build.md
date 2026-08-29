# BUILD.md — Self-Adapting Product Catalog

Companion to `project_spec.md`. This document is about **how it gets built by several people at
once**, not what it does.

---

## 1. The rule that makes parallel work possible

**Contracts before code.**

Everything below is designed so that four people can work simultaneously without blocking each
other. That only holds if the JSON shapes in section 3 are agreed and frozen **before anyone
writes an implementation**. Write the schema file first, commit it, then split.

Every module reads files and writes files. No module imports another module's internals. If you
need something another module produces, you read its output file. This costs a little
performance and buys total independence.

```
   contracts (schemas + fixtures)
        │
        ├──► A. Site + search        ──► site/ , search index
        ├──► B. Personas             ──► personas/*.json
        ├──► C. Red (shopper)        ──► logs/*.jsonl , report.json
        ├──► D. Blue (adapter)       ──► proposals/*.json
        └──► E. Dashboard            ──► reads everything above
```

---

## 2. Tech stack

Chosen for speed of assembly and for being boring. Nothing here should require a decision on the
day.

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.11** for agents/pipeline, **TypeScript** for UI | Split by strength, not preference |
| Storefront | **Next.js** (static export) or **Astro** | Generates real navigable pages from JSON; no server needed |
| Storefront styling | **Tailwind** | Zero design time |
| Search | **sentence-transformers** (`all-MiniLM-L6-v2`) + **FAISS** or numpy cosine | Local, fast, no API dependency in the hot loop |
| Agents | **Anthropic API** direct, or a thin wrapper. No agent framework. | Frameworks cost more debugging time than they save at this scale |
| Orchestration | Plain Python scripts + `Makefile` | Every stage runnable alone |
| Storage | **JSON / JSONL files on disk** | Diffable, inspectable, git-friendly, no DB setup |
| Dashboard | **Next.js** + **Recharts** | Same stack as storefront |
| Config | Single `config.yaml` | One place for model names, counts, thresholds |
| Env | `uv` or `venv` + `requirements.txt`, `.env.example` committed | Nobody loses an hour to setup |

**Explicitly rejected:** LangChain/LlamaIndex/CrewAI (debugging cost), any database (setup cost),
Docker (unless someone is already fluent), vector DB services (network dependency), auth of any
kind.

---

## 3. Contracts — write these first

Put all of these in `contracts/schemas.py` (Pydantic) and mirror as `contracts/schemas.ts`.
Ship `contracts/fixtures/` with 2–3 hand-written examples of each so downstream modules can
build against fake data on minute one.

### 3.1 Product

```jsonc
// products/sku_014.json
{
  "id": "sku_014",
  "name": "Trail Runner Lite",
  "price_sgd": 189,
  "specs": { "weight_g": 210, "drop_mm": 6, "upper": "engineered mesh" },
  "description": "...",              // mutable — blue's write target
  "edit_log": [
    {
      "at": "2026-08-29T14:02:11Z",
      "added": "...",
      "derived_from": ["upper: engineered mesh", "weight_g: 210"],
      "proposal_id": "prop_003"
    }
  ]
}
```

### 3.2 Persona

```jsonc
// personas/var_017.json
{
  "id": "var_017",
  "seed_id": "seed_01",
  "origin": "real" | "variant",
  "set": "seen" | "held_out",
  "frozen_at": "2026-08-29T12:00:00Z",
  "stated_need": "...",
  "hard_constraints": ["budget <= 200 SGD"],
  "soft_preferences": ["prefers lighter"],
  "trade_offs_unresolved": ["wants cushioning and low weight"],
  "context": ["humid climate"],
  "stress_axis": "conflicting_constraints"   // what this variant probes
}
```

### 3.3 Search log line

```jsonc
// logs/before.jsonl — one object per line
{
  "persona_id": "var_017",
  "set": "seen",
  "phase": "before" | "after",
  "query": "...",
  "returned": ["sku_022", "sku_031"],
  "never_returned": ["sku_003", "sku_014"],
  "constraint_matches": { "sku_022": true, "sku_031": false },
  "chosen": "sku_022",
  "run": 1
}
```

### 3.4 Report

```jsonc
// report.json
{
  "generated_at": "...",
  "phase": "before",
  "intent_clusters": [
    { "label": "humidity / breathability", "count": 14, "example_queries": ["..."] }
  ],
  "never_surfaced": [
    { "product_id": "sku_014", "missed_intents": ["humidity / breathability"] }
  ],
  "surfaced_but_lost": [
    { "product_id": "sku_003", "lost_to": "sku_022", "winner_said": "..." }
  ],
  "gaps": [
    {
      "id": "gap_007",
      "product_id": "sku_014",
      "intent": "humidity / breathability",
      "class": "derivable" | "evidence_required" | "not_applicable",
      "supporting_specs": ["upper: engineered mesh"]
    }
  ]
}
```

### 3.5 Proposal

```jsonc
// proposals/prop_003.json
{
  "id": "prop_003",
  "gap_id": "gap_007",
  "product_id": "sku_014",
  "action": "edit" | "evidence_request" | "no_action",
  "new_text": "...",                      // null unless action == edit
  "derived_from": ["upper: engineered mesh"],
  "request": "...",                       // null unless action == evidence_request
  "status": "pending" | "approved" | "rejected"
}
```

---

## 4. Module breakdown

Each module owns a directory, an entry point, and an output. One person per module.

### Module A — Site + Search

**Owns:** `site/`, `search/`
**Entry:** `make site` , `make index`
**Produces:** static storefront, search index
**Depends on:** product schema only

Tasks:
1. Source or write 20–30 products for one thin-description category. Hand-writing is fine and
   faster than scraping.
2. Page generator: JSON → static product pages + a listing page.
3. Search: embed descriptions, expose `search(query, k)` as both a Python function and a local
   HTTP endpoint.
4. Re-index command that runs after blue edits a description.

**Contract to honour:** search takes a string and returns a ranked list of product ids. Nothing
else. Red must not need to know how it works.

### Module B — Onboarding + Persona spawning

**Owns:** `onboarding/`, `personas/`
**Entry:** `make personas`
**Produces:** frozen persona JSON files, split into seen/held-out
**Depends on:** persona schema only

Tasks:
1. Onboarding form — text input is the shipping version, voice is optional polish. Four
   questions.
2. Transcript → structured seed persona.
3. **Persona correction screen.** Show the parsed persona, let the person fix it. Small, high
   value.
4. Spawner: seed → N variants, each tagged with a `stress_axis`. Enforce spread across axes;
   do not let the model produce fifty near-copies.
5. Freeze: timestamp, write to disk, assign seen/held-out. **Never regenerate after a run
   starts.**

**Trap:** never generate variants from the product catalog. Only from the seed and the category
name. Catalog-derived variants ask about what the catalog already answers and the demo produces
no delta.

### Module C — RED (mystery shopper + report)

**Owns:** `red/`
**Entry:** `make shop PHASE=before` , `make report`
**Produces:** `logs/*.jsonl`, `report.json`
**Depends on:** persona files, search endpoint

Tasks:
1. Persona → natural-language query generation.
2. Call search, record returned and (by set difference) never_returned.
3. Constraint checking against specs — mechanical, not model-judged, wherever possible.
4. Log every search as JSONL.
5. **Report builder** — cluster intents, aggregate never-surfaced, classify gaps into the three
   classes.

**Note:** the report is the deliverable. Budget real time for making it readable, not just
valid. It should make sense to someone who never sees the adapter.

### Module D — BLUE (adapter)

**Owns:** `blue/`
**Entry:** `make adapt`
**Produces:** `proposals/*.json`, and on approval, edited product JSON
**Depends on:** `report.json`, product files

Tasks:
1. Batch trigger — reads a whole report, never a single search. This is the anti-cloaking
   property; do not add a per-query path even as a convenience.
2. Three-case triage per gap.
3. For derivable gaps: write new description text, record which spec fields justify it.
4. For evidence-required: write the request, propose no edit.
5. Apply approved proposals to product JSON, append to `edit_log`, trigger re-index.

**Guardrail to implement, not just intend:** if a proposed sentence cannot be traced to a spec
field, the module must downgrade it to `evidence_request` automatically. Do not rely on the
prompt alone.

### Module E — Dashboard

**Owns:** `dashboard/`
**Entry:** `make dashboard`
**Reads:** everything; writes only proposal `status`

Views:
1. **Onboarding** — form and persona correction (may live here or in B; agree early)
2. **Report** — intent clusters, never-surfaced list, gap table
3. **Approval queue** — proposals with approve/reject; evidence requests visibly unapproved
4. **Scoreboard** — before vs after, never-returned count, split seen vs held-out

Build against `contracts/fixtures/` from minute one. Do not wait for real data.

---

## 5. Build order

Sequenced so nobody is blocked.

**Phase 0 — everyone, together, first**
Agree and commit `contracts/`. Write fixtures. Set up repo, `Makefile`, `config.yaml`,
`.env.example`. Nobody starts a module before this is done. It is worth the hour.

**Phase 1 — parallel**
- A: 10 products + page generator + search working end to end
- B: onboarding form + one seed persona by hand
- C: shopper hitting a stub search, writing log lines
- D: triage running against a fixture report
- E: all four views against fixtures

**Phase 2 — first integration**
Wire C to A's real search. Run the seen set. Produce a real `report.json`. **This is the first
moment the project either works or does not** — do not let it arrive late.

**Phase 3 — close the loop**
Wire D to the real report. Approve proposals, edit products, re-index, re-run C in `after`
phase. Scoreboard shows a delta.

**Phase 4 — the guards**
Held-out set run. Seed persona re-run. Refusal case verified to appear in the queue. Variance
check: run twice, confirm the numbers are stable.

**Phase 5 — freeze and rehearse**
Cache a full successful run to disk. Everything must be replayable from cache with no live
model calls.

---

## 6. Interfaces between modules

Six touch points. Everything else is private.

| From | To | Interface |
|---|---|---|
| A | C | `search(query, k) -> [product_id]`, HTTP or import |
| B | C | `personas/*.json` on disk |
| C | D | `report.json` on disk |
| D | A | edited `products/*.json` + re-index trigger |
| D | E | `proposals/*.json` on disk |
| E | D | proposal `status` field flipped in place |

If a fifth person joins, give them the report builder — split it out of C. It is the most
separable piece and the highest-value one.

---

## 7. Repo layout

```
.
├── Makefile
├── config.yaml
├── contracts/
│   ├── schemas.py
│   ├── schemas.ts
│   └── fixtures/
├── products/              # A owns, D writes
├── site/                  # A
├── search/                # A
├── onboarding/            # B
├── personas/              # B, frozen after generation
├── red/                   # C
├── logs/                  # C writes
├── report.json            # C writes
├── blue/                  # D
├── proposals/             # D writes, E updates status
├── dashboard/             # E
└── cache/                 # Phase 5 replay data
```

---

## 8. Makefile targets

```makefile
setup        # deps, env check
site         # generate storefront from products/
index        # (re)build search index
personas     # seed -> variants, freeze
shop         # PHASE=before|after SET=seen|held_out
report       # logs -> report.json
adapt        # report -> proposals
apply        # approved proposals -> products/, then index
scoreboard   # before vs after numbers
demo         # full pipeline from cache, no live calls
```

Every target runs alone. That is what lets five people test without coordinating.

---

## 9. Collaboration conventions

- **Branch per module**, named for the module. Merge to `main` only after the module's target
  runs clean.
- **Never edit another module's directory.** If you need a change, ask the owner. This sounds
  bureaucratic and prevents the most common failure.
- **Contracts change by announcement.** Any schema change is called out to everyone, and
  fixtures are updated in the same commit.
- **Commit outputs, not just code.** `report.json` and a sample log in the repo mean everyone
  can work against real shapes.
- **Config in `config.yaml`, secrets in `.env`.** No model names or counts hardcoded in module
  files.
- Pin model names in config. A silent model change mid-build will produce a variance bug that
  costs hours to find.

---

## 10. Failure modes to design against

| Risk | Mitigation |
|---|---|
| Integration arrives late and nothing works | Phase 2 is a hard gate. Stub aggressively before it. |
| Persona variants are all near-copies | Enforce distinct `stress_axis` values at spawn; assert on distribution. |
| Adapter fabricates claims | Automatic downgrade to `evidence_request` when no spec field traces. Code, not prompt. |
| No measurable before/after | Choose a thin-description category. Verify a delta exists on a 5-product slice before scaling. |
| Live demo fails | `make demo` replays from cache with zero network calls. |
| Search too good already | If products surface fine before adaptation, the demo has no delta. Check this in Phase 1, not Phase 4. |
| Two people edit `products/` | Only A creates, only D modifies, and only via approved proposals. |
