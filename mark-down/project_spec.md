# Project Spec — Self-Adapting Product Catalog

**Pitch:** One agent shops your catalog and finds what it can't answer. Another proves the
findings are specific enough to act on without a human.

**Frame:** Red team and blue team for a brand's online shop.

---

## 0. What is the product, and what is the proof

This distinction governs everything below and should be explicit in the pitch.

| | Role | Status |
|---|---|---|
| **RED** — mystery shoppers | Search the site as real buyers would; return a report of what was asked and what failed to surface | **The deliverable.** This is what a brand buys. |
| **BLUE** — adapter agent | Reads the report and edits the site unsupervised | **The proof.** Demonstrates the report is specific enough to act on. |

You are not selling autonomous site editing. You are selling a diagnosis, and blue is the
strongest available argument for its quality: an agent can act on it without a human
interpreting it first.

Consequences:

- **The report must stand alone.** It has to be legible to a human who never sees the adapter.
  It is not a log the adapter consumes; it is the artifact.
- **The approval queue is the honest shape**, not a safety bolt-on. The report goes to a human,
  the human decides, and the auto-edit shows what happens if you trust it.
- **Refusals are part of the proof.** A gap the adapter *cannot* act on shows the report
  separates problems fixable with words from problems needing evidence or a product change.
  That separation is what makes the report worth paying for.

One line: *the shoppers produce the report, and the adapter proves the report is good enough to
act on without a human in the loop.*

---

## 1. The loop

```
   ┌────────────────────────────────────────────────────────────┐
   │  ONBOARDING                                                │
   │  One real person describes how they shop the category.     │
   │  → seed persona → N adversarial variants                   │
   └───────────────────────────┬────────────────────────────────┘
                               ▼
   ┌────────────────────────────────────────────────────────────┐
   │  RED — MYSTERY SHOPPERS                                    │
   │  Search the site in natural language, probing for failure.  │
   │  Log: query, products returned, products never returned.    │
   │  Output: THE REPORT.                                       │
   └───────────────────────────┬────────────────────────────────┘
                               ▼
   ┌────────────────────────────────────────────────────────────┐
   │  THE SITE                                                  │
   │  Locally generated storefront. Real product pages.         │
   │  NLP search over page content.                             │
   └───────────────────────────┬────────────────────────────────┘
                               ▼
   ┌────────────────────────────────────────────────────────────┐
   │  BLUE — ADAPTER AGENT (dormant)                            │
   │  Wakes on a batch. Reads the report. Edits pages —          │
   │  permanently, for everyone. Refuses unsupported claims.     │
   └───────────────────────────┬────────────────────────────────┘
                               ▼
   ┌────────────────────────────────────────────────────────────┐
   │  RE-SHOP                                                   │
   │  Held-out personas search. Previously invisible products    │
   │  now surface.                                              │
   └────────────────────────────────────────────────────────────┘
```

Why both halves belong in one system: **you cannot defend what you have not attacked.** Without
red, blue is just an LLM rewriting descriptions with no signal about what was broken. That is
the answer to "why not improve the descriptions directly," and the red/blue frame delivers it in
one line.

---

## 2. Components

### 2.1 Onboarding

A dashboard where one real person spends ~90 seconds on the category. Voice or text; text
fallback required.

Questions that produce usable structure: what you last bought, what you almost bought instead,
why you didn't, what you would never compromise on.

Output is a structured seed persona. **Show it back and let them correct it** — thirty seconds of
build, turns a black box into a verified input.

```jsonc
{
  "id": "seed_01",
  "origin": "real",
  "stated_need": "...",
  "hard_constraints": ["budget <= 200 SGD"],
  "soft_preferences": ["prefers lighter", "dislikes bright colours"],
  "trade_offs_unresolved": ["wants cushioning and low weight"],
  "context": ["humid climate", "training for half marathon"]
}
```

### 2.2 Persona spawning — make them adversarial

The seed becomes N variants. Volume is required: a single search tells the adapter nothing, and
adapting to one person is overfitting by definition. Patterns across many queries are findings;
one query is an anecdote.

**Variants must actively probe for failure, not browse.** In real red teaming the attacker hunts
for weakness; a shopper that merely shops and happens to fail does not earn the word. This is a
spawn-prompt change, not a new component — but without it, a judge who works in security will
notice the gap immediately.

Spawn for stress, spread deliberately:

- unusual and edge-case contexts
- conflicting requirements (cheap and durable, minimal and cushioned)
- constraints the catalog is unlikely to address
- varied budget, urgency, experience level, category knowledge
- varied opening move — what the shopper leads with

Without spread, fifty near-copies ask the same thing, the adapter fixes it once, and the demo
goes flat.

Split before any run:

| Set | Use |
|---|---|
| **Seen** (~40) | The adapter observes these and adapts to them |
| **Held-out** (~10) | Never observed. Tests whether improvement generalised. |

Freeze and timestamp both before the first search.

### 2.3 The site

A locally generated storefront. Real, navigable product pages — not a scored JSON pool.

This matters beyond appearance: a rendered site with real markup is much closer to what an agent
actually encounters, which shrinks the "it's only a simulator" objection. It also makes
never-returned products visible — you can point at pages nobody reached.

Each page carries name, price, specs, and a description. **The description is the mutable
surface** — what the adapter edits and what search matches against.

```jsonc
{
  "id": "sku_014",
  "name": "...",
  "price_sgd": 189,
  "specs": { "weight_g": 210, "drop_mm": 6, "upper": "engineered mesh" },
  "description": "...",          // mutable — the adapter's write target
  "edit_log": [
    { "at": "...", "added": "...", "derived_from": ["upper: engineered mesh"] }
  ]
}
```

Search: embedding similarity over descriptions is sufficient. Do not over-engineer it.

### 2.4 RED — mystery shopper agent

Takes a persona, issues a natural-language query, reads what the site returns, records the
outcome. Shops the public page content only — never any internal representation.

```jsonc
{
  "persona_id": "var_017",
  "set": "seen" | "held_out",
  "phase": "before" | "after",
  "query": "...",
  "returned": ["sku_022", "sku_031"],
  "never_returned": ["sku_003", "sku_014", "sku_019"],
  "constraint_matches": { "sku_022": true, "sku_031": false },
  "chosen": "sku_022"
}
```

`never_returned` is the load-bearing field. A product surfacing in zero searches has a
discoverability failure — a different problem from one that surfaced and lost.

### 2.5 The report — the actual deliverable

Aggregated from the search logs. **Must read as a standalone document for a human who never
sees the adapter.** Polish this; it is the thing a brand would pay for.

Contents:

- **What shoppers asked** — clustered intents, with counts
- **What never surfaced** — products returned in zero searches, and against which intents
- **What surfaced but lost** — and what the winning product said that it didn't
- **Gaps, sorted:**
  - **Derivable** — the answer exists in the specs, it just isn't in the description
  - **Evidence-required** — plausible but nothing in the product data supports it
  - **Not applicable** — the product genuinely does not fit; this is a product fact, not a
    content gap

The sorting is the value. It tells a brand which problems are fixable with words, which need
substantiation, and which are not content problems at all.

### 2.6 BLUE — adapter agent

Dormant. Wakes on a **batch**, not on individual searches.

Batch is not an optimisation detail — it is what keeps this legitimate. An agent rewriting pages
in response to a single incoming query is cloaking, banned by search engines for twenty years,
and a judge with a commerce background will name it. Batch adaptation responds to an aggregate
pattern.

**Non-negotiable: edits are written for everyone.** No per-query tailoring, no variant served to
one shopper. The page changes once, publicly; the previous shopper would now see the same page.

For each gap in the report:

| Case | Action |
|---|---|
| **Derivable** | Write it into the description, log the source spec fields |
| **Evidence-required** | Post an evidence request. Do not edit the page. |
| **Not applicable** | Flag as a product gap. No action. |

The refusal cases are not exceptions to the proof — they are part of it. An agent told to make
products win will write whatever makes them win; without refusal, the system invents marketing
claims and then verifies its own inventions. **A page the adapter declines to edit is worth more
than three it improves.** Everyone will show a system that improves things.

Edits land in the approval queue rather than going live blind. The queue holds approved edits
alongside unapproved evidence requests.

---

## 3. Measurement

### Primary

**Products never returned to anyone.** Binary, visible, no judgement call. N products appeared
in zero searches before; after adaptation they appear.

### Supporting

- Constraint match rate — do returned products satisfy the stated hard constraints, checked
  against specs rather than model opinion
- Position of the best-fit product
- Gap counts by class — derivable / evidence-required / not applicable

### Guarding against self-grading

Blue writes content and red evaluates it; nothing outside the loop checks anything. The held-out
set does that job.

- **Seen set improves** → the adapter did something
- **Held-out set improves** → it generalised rather than overfitting to observed queries

Report both. If held-out does not move, say so — an honest overfitting result reads as rigour.

### Second proof, cheap

After adaptation, re-run the **original seed persona's** query against the changed page. Same
public page, a real human's words, visible improvement. One call, and it uses the one input with
genuine provenance.

---

## 4. Scope

### Build

- Onboarding dashboard with persona correction
- Adversarial persona spawner, deliberate spread, seen/held-out split, frozen
- Generated storefront with product pages and NLP search
- Mystery shopper agent with full search logging
- **The report**, as a standalone human-readable artifact
- Dormant adapter with batch trigger and three-case triage
- Approval queue holding edits and evidence requests
- Before/after scoreboard on never-returned products

### Do not build

Competitor products or a competitor site. Accounts or multi-tenancy. Platform integrations.
Multi-agent orchestration beyond red and blue. Graph database or graph UI. Chat interface.
Checkout, stock, negotiation. Fine-tuning. A second product category.

### Watch for

**Context injection drift.** Persona context builds the shopper *before* the search. It must
never steer results mid-flow. If context biases what the site returns, this becomes a
personalization tool and the brand-facing story disappears.

**Variants derived from the catalog.** Generate from the seed persona and the category, never
from product data. Catalog-derived variants ask about what the catalog already covers, the
adapter finds nothing, and there is no before/after.

**Category choice.** Pick one where descriptions are thin, and say so openly — that is where
there is something to find. Stating the criterion is honest; hiding it loses the room.

---

## 5. Anticipated questions

| Question | Answer |
|---|---|
| Isn't this cloaking? | No. Batch-triggered, permanent, public. The previous shopper would see the same page. |
| What stops it inventing claims? | Three-case triage. Unsupported claims become evidence requests; the page is untouched. |
| Doesn't it grade its own work? | Held-out personas the adapter never observed. Both numbers reported. |
| Is the shopper really a red team? | Variants are spawned to probe — edge contexts, conflicting constraints, cases the catalog is unlikely to handle. |
| Is the adapter autonomous? | It wakes on its own trigger, decides which gaps are actionable, and chooses between editing and refusing. |
| Why not just ask an LLM to rewrite descriptions? | A blind rewrite has no signal about what was broken. You cannot defend what you have not attacked. |
| So you're selling automated site editing? | No. The report is the product; the adapter proves the report is specific enough to act on unsupervised. |
| Are the personas real? | One real seed with provenance, spread into variants. We do not claim N humans. |

---

## 6. Known weaknesses — state these first

1. **One seed persona.** Variants inherit its blind spots. No claim of population coverage.
2. **The site is our reconstruction** of what an agent encounters, not an observation of a real
   shopping agent in the wild.
3. **No competitor baseline** — "better" means better than its own prior state, not market share.
4. **No revenue link.** Discoverability is a leading indicator, not sales.
5. **Category chosen deliberately** for thin content, stated openly.

Naming these first is worth more than hoping nobody asks.
