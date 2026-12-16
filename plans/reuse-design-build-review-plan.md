# Reuse, Design, Build and Review — Implementation Plan

Status: draft v2 · Covers Phases 5 and 6 of `agent-corps-plan.md` (minus UX and Tester) · Base: BMad Method v7.2.0 · Date: 2026-12-09, updated 2026-12-12 after the first live run · Shipped so far: the Build route and the first slice of `corps-setup` (v0.4.0, section 6.0)

## 1. Outcome

When a feature reaches the architect, every later agent already knows what exists, what may be touched, and what it costs to touch it. The stages in scope:

| Stage | Delivered as | New or layered |
|---|---|---|
| Impact & Reuse Analyst | `corps-impact-analyst` skill | new |
| Reuse ladder | one reference, carried into every feature by `feature-context.md` | new |
| Architect | overrides on `bmad-agent-architect` plus one document template | layered on BMad |
| Architecture Reviewer | `corps-agent-arch-reviewer` agent | new |
| Build lead | `corps-build` skill: story tickets, one subagent per story, independent review, commit question | new (brought forward; shipped in v0.4.0) |
| Senior Developer | overrides on `bmad-build` and `bmad-agent-dev` | layered on BMad |
| Senior Code Reviewer | `corps-agent-code-reviewer` agent plus review lenses on `bmad-code-review` | new persona, layered lenses |
| Crew wiring | a first slice of `corps-setup` that installs the overrides | new (brought forward from Phase 7; its first override shipped in v0.4.0) |

Out of scope here: UX designer, Tester, orchestrator, standards pack. Each is named where this plan depends on it.

Done means: on a sample project with planted problems, the crew reuses the existing helper instead of writing a second one, keeps every caller of a changed shared function working, records an ADR for the one departure from existing patterns, and the reviewer catches the planted duplicate, breaking change and pattern violation.

## 2. What the existing code and BMad force on the design

These are facts read from this repository and the BMad checkout, and each changes what we build.

| # | Fact | Consequence |
|---|---|---|
| F1 | A module cannot ship overrides for an official BMad skill. Overrides are read only from `_bmad/custom/` in the project, and a skill may not write there; `bmad-customize` writes. | The "Architect" and "Senior Developer" cannot exist until something installs their overrides. A minimal `corps-setup` is part of this work, not Phase 7. |
| F2 | `bmad-build`'s implementer on the full route is a context-free subagent that receives **only the plan**. The dev agent's persona and facts do not reach it. | "Senior Developer" behaviour must be written into the plan (Code Map, Design Notes, the plan's `context:` list) or into `workflow.implementation_handoff`. A persona override alone would do nothing. |
| F3 | `bmad-build` leaves a local commit when it finishes (its step 5). | **Resolved (v0.4.0):** `corps-setup` installs the `uncommitted` fact on `bmad-build`, and `corps-build` asks after each reviewed story (decision 1, section 10). |
| F4 | `bmad-code-review` defaults to `fixes = "apply"`: the reviewer patches the code itself. | Its entry point sets `fixes = handoff` for a `no-code` review and `interactive = false` for a review another workflow runs, so `corps-build` asks for both at invocation and needs no override. The reviewer stays a reviewer. |
| F5 | `bmad-code-review` triage **discards the severity a lens assigns** and re-verifies each claim itself. | A corps lens cannot force a blocker. Anything that must block (a broken caller, a weakened assertion) is decided by a script, not by a lens's opinion. |
| F6 | Review lenses are arrays of tables keyed by `id`, so new ones can be appended in `_bmad/custom/bmad-code-review.toml`. Lenses run as context-free subagents and get file paths, never pasted text. | The four corps lenses are delivered as override entries. Each lens is told the path of a facts file a script wrote, so it verifies facts instead of searching. |
| F7 | `bmad-code-review` writes its findings into the plan's `## Code Review` section, and persists nothing when there is no plan. | The handoff contract changes: the review lives in the plan. `code-review.md` becomes a short summary the reviewer agent writes for the user. |
| F8 | `bmad-build` already has its own review step with the same lens mechanism. | Avoid reviewing twice at full cost: the build's own review stays `quick` (a self-check), and the independent senior review is a separate `bmad-code-review` run at `thorough`. |
| F9 | The architect (Winston) writes nothing himself: documents are authored by `bmad-facilitate` from templates in the module record, and "review" is `bmad-facilitate` with intent `validate` against `rubric-architecture.md`. | The Architecture Reviewer reuses that rubric and adds the checks it lacks. Extra design sections are added with a template that `extends` `solution-design`, kept in `bmod-corps/doc-templates/`. |
| F10 | A module that includes an agent must have `roster.toml` beside its `bmod.toml`. | Add `roster.toml` with the two new agents and the `feature-crew` group. Whether a group may list another module's agents (Winston, Amelia) is unconfirmed; check in M0. |
| F11 | A skill may never reference a path inside another skill. | The reuse ladder cannot be a shared file that four skills load. The analyst writes a compact ladder legend into each `feature-context.md`, so the file every stage already reads carries the rule. |
| F12 | `graph_query.py` already offers `callers`, `implementations`, `affected-tests`, `similar` and `hotspots`, and is declared a module script. | The analyst and reviewer call it from `_bmad/corps/scripts/`; no new graph code is needed for the first version. |
| F13 | `bmad-build-auto` commits every reviewed file at the end and HALTs `blocked` when the tree is left dirty. | A no-commit override would break it. Headless builds use it only after the user's recorded yes to local commits on the feature's own branch, never a push (decision 1). |
| F14 | `bmad-agent-po` adopts a `prd-epic` `Chunky story slice map` verbatim, with no slicing questions; a refined story carries `context:` paths that `bmad-build` copies into its plan. | The spec's S1–S3 become tickets without re-deciding scope, and the spec and architecture reach the context-free implementer through the story's `context:` (F2). On the repo store Sofia commits tickets on the user's yes, so the brief asks her to leave them uncommitted. |
| F15 | A plan's review diffs everything since its `baseline_revision`, untracked files included. | A story left uncommitted rides into the next story's diff and review, so the commit question comes after each story, before the next starts. |
| F16 | `tickets.py` and `bmad-build` resolve a bare ticket id against `core.active_initiative`; a fresh project has none, so every call without a folder fails ("no active initiative"). Each command also takes a folder, and `find` a ticket file's path. | `corps-build` records the epic's folder and passes it on every call, and hands builders the ticket file's path. Found in the SKTechV2 run. |
| F17 | Left the epic's place, `bmad-agent-po` defaults to `{output_folder}/epic-<slug>/` and asks the user where it goes; the SKTechV2 user asked why it lives in the output folder and that the skill stay generic. | `corps-build` fixes the place itself: `{output_folder}/epic-<slug>/` for a feature, `{output_folder}/backlog/bug-<slug>.md` for a bug, passed to the PO stage with no question and no `active_initiative` written. A recorded `tickets` value wins on resume; another feature's epic already there stops the run for the user. Moving tickets means changing `core.output_folder`. Found in the SKTechV2 run. |

## 3. Principles adopted, and how each is enforced

A principle that only appears in a prompt is a hope. Each one below names the thing that checks it.

### 3.1 Already this repository's philosophy (kept)

- **Understand once, slice per feature (D1).** The analyst's output is capped at about 3k tokens and is the only code discovery later stages do by default.
- **Scripts do the mechanical work, prompts do the judgment (D5).** Callers, affected tests, name similarity, diff statistics and baseline comparison are scripts. Whether a candidate truly fits is judgment.
- **Every handoff is a file with a contract (D7).** Each stage below has a "ready when" that a script can check.
- **The project's habits beat our standards (D4).** A departure from `patterns.md` needs an ADR; our standards never override a house rule.
- **Every claim cites `path:line`, and unknowns are written down.** The analyst marks low-confidence graph edges; nothing is guessed.
- **Graceful fallback (D6).** No graph: targeted search, and the file says so. No subagents: roles run one at a time.

### 3.2 From wider industry practice

| Principle | Source | What it means here | Enforced by |
|---|---|---|---|
| Reuse before create | this plan's ladder; DRY | Stop at the first rung that works | Rung recorded per change; reviewer's reuse lens; `similar` query |
| …but not the wrong abstraction | Sandi Metz, "duplication is far cheaper than the wrong abstraction"; Fowler's rule of three | Do not bend an existing helper to serve an unrelated concept. Two similar pieces may stay separate; the third is the signal to consolidate | Ladder has an explicit "does not fit" exit with a required reason; reviewer checks the reason, not just the rung |
| Any observable behaviour is depended on | Hyrum's Law | Blast radius covers behaviour, error types, ordering and timing, not only signatures | Analyst lists callers *and* what each relies on; blast-radius lens |
| Understand before changing | Chesterton's fence | Before modifying shared code, read why it is the way it is | Analyst records the tests and history notes for each shared symbol to be changed |
| Open for extension, substitutable | Open/closed, Liskov | Rungs 3 and 4: extend through the existing seam; a subtype must honour the base contract | `implementations` query; architecture reviewer checks overrides |
| Change shared behaviour in three steps | Parallel change (expand, migrate, contract) | Rung 5 never edits in place: add the new path, move callers, remove the old | Design must show the three steps; reviewer rejects an in-place edit |
| Pin behaviour before touching untested code | Michael Feathers, characterisation tests | If a shared symbol to be changed has no tests, write tests that capture today's behaviour first | Analyst flags "changed and unreached by tests"; developer's first task |
| Deep modules, hidden detail | Ousterhout; Parnas | New interfaces are small relative to what they hide; no pass-through layers | Architecture reviewer checklist |
| No speculative generality | YAGNI; Google's review guide on over-engineering | Build what the approved spec needs, nothing more generic | Reviewer's complexity check against requirement IDs |
| Design against quality attributes | ISO/IEC 25010; ATAM's scenarios, risks and trade-off points, scaled down | The design names the two or three attributes that matter for this feature and a concrete scenario for each | Architecture reviewer walks each scenario through the design |
| Record decisions with their check | ADR in MADR 4.0 form, including its **Confirmation** section | Every departure from existing patterns is an ADR that says how compliance will be verified | ADR template; reviewer refuses an ADR with an empty Confirmation |
| Make architecture testable | Fitness functions (Ford, Parsons, Kua); ArchUnit, dependency-cruiser, import-linter | Where the project already has such a tool, boundaries are checked by it. Where it has none, propose a rule to the user; never install one unasked | Developer runs existing checks; analyst reports which tool exists |
| Small changes | Google's small-change guidance; DORA | Tasks are sliced so each can be reviewed and verified alone | Plan task list; diff size reported to the reviewer |
| Tidy separately from behaviour | Kent Beck, *Tidy First?* | Refactoring needed to make reuse possible is its own task, never mixed into the feature change | Separate tasks in the plan; reviewer flags unrelated edits |
| Independent review | BMad's sub-agent guidance; current practice for AI review | A reviewer gets the source and a lens, never the author's reasoning | Context-free subagents; the design's rationale is withheld from the architecture reviewer |
| Verify findings, and let checks decide | Current AI-review practice (verification pass; deterministic gates) | Each finding is re-checked against the code; tests and scripts, not agent agreement, decide pass or fail | BMad triage plus our facts scripts (F5) |
| A test must be able to fail | Google's review guide | A test that cannot fail when the code is wrong is not a test | Test-quality check; mutation testing only where the project already has it |
| Validate at boundaries, least privilege | OWASP ASVS | New inputs, endpoints and permissions are checked for the change | Security lens on lane L (standards pack, Phase 4) |
| Keep context small | Anthropic's context-engineering guidance | Subagents do the wide reading and return short results; handoff files stay within budget | Token budget in `feature_context.py check` |

The duplication risk is real, not theoretical: GitClear's analyses report copy-pasted code overtaking moved (refactored) code since AI assistants spread. GitClear is a vendor and "moved lines" is a rough proxy, so treat the numbers as a direction. It is still the reason the duplicate check here is a script and not a request to "please reuse".

## 4. The reuse ladder (final wording)

Agents stop at the first rung that works. Each lower rung needs the justification shown.

| Rung | Action | Justification required |
|---|---|---|
| 1 | Use as-is | none |
| 2 | Compose or wrap without touching the original | what the wrapper adds |
| 3 | Extend through an existing extension point (subclass, interface, strategy, props or slots, config) | which seam, and that the base contract still holds |
| 4 | Additive change to shared code (optional parameter, overload, new method) | proof that every existing caller behaves the same |
| 5 | Modify shared behaviour | the three-step parallel change, every caller covered by tests, Architecture Reviewer's approval |
| 6 | Create new | why rungs 1 to 5 fail, the `similar` result, and where the new code goes |

Two rules keep the ladder honest:

- **"Does not fit" is a valid answer.** A candidate that would have to learn about an unrelated concept is rejected with that reason. Forcing reuse is as much a defect as duplicating.
- **New code joins the catalog.** Anything created at rung 6 that others could use is proposed for `reuse-catalog.md`, so the next feature finds it.

Single source: `corps-impact-analyst/references/reuse-ladder.md`. The analyst copies a legend of about 150 tokens into every `feature-context.md` (F11).

## 5. Handoff contracts

All files live in `{output_folder}/corps/features/<slug>/`.

### 5.1 `feature-context.md` (analyst writes; everyone reads; at most ~3k tokens)

Frontmatter: `title`, `feature`, `commit`, `graph` (`used` or `fallback`), `lane_signal` (`S`, `M` or `L`), `confidence` (`high`, `medium`, `low`).

1. **Touchpoints:** modules, files and symbols, each cited, each tagged with the requirement IDs it serves.
2. **Reuse candidates:** symbol, path, purpose, fan-in, proposed rung, and for a rejected candidate the reason. Includes UI components and test utilities.
3. **Blast radius:** for each shared symbol that may change: its callers, what each relies on, implementations and overrides, and whether it is a hotspot.
4. **Existing tests:** tests reaching the touchpoints, the command for each, and changed code no test reaches.
5. **Genuinely new:** what must be created, why, where it goes per `patterns.md`.
6. **Constraints:** house rules and pattern rules that apply to these files, cited, not restated.
7. **Tooling found:** architecture checks, duplicate detectors, linters and coverage tools the project already runs.
8. **Ladder legend.**
9. **Open:** low-confidence edges (dynamic dispatch, dependency injection, reflection), and questions.

Ready when `feature_context.py check` passes: every section present, every claim cited, every candidate has a rung or a rejection reason, every shared symbol to be changed has its callers listed, budget met.

### 5.2 `design.md` and ADRs (architect writes)

A `solution-design` (or `arch-epic` for lane L epics) with the corps additions from the extending template: **Reuse decisions** (rung per component, from the analyst's candidates), **Changes to shared code** (the parallel-change steps and the callers affected), **Quality scenarios**, **Conformance** (each rule from `patterns.md` the design touches, and the ADR for any departure). ADRs follow BMad's `decision-record` template and must fill in how the decision will be confirmed.

### 5.3 `arch-review.md` (architecture reviewer writes)

Verdict (`approved`, `changes`, `escalate`), round number, and findings in BMad's finding shape: `id`, `severity`, `title`, `location`, `evidence`, `recommendation`.

### 5.4 The build plan (BMad's `plan-<slug>.md`)

Unchanged in structure. Corps fills it differently: the **Code Map** comes from `feature-context.md`; **Design Notes** records the rung for each change; the plan's `context:` list names `feature-context.md`, `design.md` and the relevant house-rule sections so the context-free implementer receives them (F2); **Verification** carries the baseline command set.

### 5.5 `baseline.json`, `diff-facts.json`, `code-review.md`

- `baseline.json`: test results before any change, written by `baseline.py`.
- `diff-facts.json`: what the diff did, written by `diff_facts.py` (section 7.2).
- `code-review.md`: the reviewer agent's summary for the user: verdict, counts by route, open decisions, and a pointer to the plan's `## Code Review` section (F7).

## 6. Stage designs

### 6.0 Build route — `corps-build` (shipped in v0.4.0)

The first live run (SKTechV2: intake, PM package approved twice, Winston's `arch-spine` final, then story S1) stopped at the build: nothing in Agent Corps named a stage after architecture, the spec's stories S1–S3 existed only as rows of its slice map, so `bmad-build` found no ticket, and no development task ran in its own subagent. `corps-build` closes that gap with BMad's own skills, before the Senior Developer and Code Reviewer layers exist:

1. **Checks, in order:** package `approved` (`pm_gate.py status`, now a module script); an `arch-*` document under `<feature>/architecture/` with `status: final`; `overrides_status.py check` ready (else offer `corps-setup`); a git repository (else offer to initialise one, which is a commit and needs a yes).
2. **Tickets:** `bmad-agent-po` sets up the ticket store when there is none and adopts the slice map verbatim as one standalone epic, each story refined with acceptance criteria and `context:` naming the spec, architecture and house rules (F14). A bug becomes one bug ticket. `corps-build` sets the folder itself, `{output_folder}/epic-<slug>/` (a bug: `{output_folder}/backlog/`), and the PO creates it there without asking (F17). `build.md` records it as `tickets`, and every `tickets.py` call and builder gets that folder or the ticket file's path (F16).
3. **Per story, in `tickets.py next` order, one at a time:** a fresh builder subagent runs `bmad-build` (person present; checkpoints relayed when the subagent cannot reach the user) or `bmad-build-auto` (headless, only with the local-commit yes, F13); then a context-free reviewer subagent runs `bmad-code-review` `thorough`, `no-code`, non-interactive on the story's plan (F4); `patch` findings go back to a builder, at most `fix_rounds` (3) rounds; then the commit question (F15).
4. **No profile:** a project `corps-codebase-intel` never mapped has no `house-rules.md`. `build.md` records `house_rules: none` with the reason, house rules drop out of every brief and `context:` list, and `corps-codebase-intel` is offered once after the first story leaves code.
5. **Subagent policy:** every development task and the ticket slicing runs in its own fresh subagent, shown as its own chat where the host has linked sessions, and receives paths, never this conversation. A user's "stop the subagents" stops the ones running then; it is not a standing rule.

How the later stages layer on it: the Senior Developer (6.4) changes what the builder does through `bmad-build` overrides installed by `corps-setup`, and the Senior Code Reviewer (6.5) replaces the plain `bmad-code-review` subagent with `corps-agent-code-reviewer`. The route, the subagent policy and the commit question stay in `corps-build`; the orchestrator (`corps-feature`, Phase 7) later calls it as its Build stage.

### 6.1 Impact & Reuse Analyst — `corps-impact-analyst`

- **Reads:** the approved `spec.md` and `product-impact.md`, the profile, the graph.
- **Works by:** naming the entry points the spec implies, then letting `feature_context.py gather` run the graph queries for them (callers, implementations, affected tests, similar names, hotspots) and return one JSON. The analyst reads only the files that JSON points to.
- **Judges:** which candidates truly fit and at which rung; what callers rely on; what is new.
- **Lane signal:** touching a hotspot or a high fan-in symbol, a data model, or a public API sets `L`. Triage (orchestrator, later) decides; until then the signal is advice to the user.
- **Fallback:** without the graph it uses targeted search through subagents and sets `graph: fallback` and a lower confidence.
- **Headless:** asks nothing; questions go under **Open**.
- **Customize keys:** `features_folder`, `profile_folder`, `context_budget_tokens`, `fan_in_threshold`, plus the standard four.

### 6.2 Architect — overrides on `bmad-agent-architect`

Winston stays Winston. The override adds:

- `persistent_facts`: `file:` entries for `patterns.md`, `reuse-catalog.md`, `hotspots.md` and the house rules, and the instruction to start every design from the feature's `feature-context.md`.
- `principles` (appended): design from what exists; choose the highest rung that works; any departure from `patterns.md` is an ADR; shared behaviour changes by parallel change.
- No template setting is needed: Winston offers every template whose `agents:` names him, so the corps design template in `bmod-corps/doc-templates/` is found once it lists `bmad-agent-architect`. No shipped BMad template uses `extends:` yet, so M0 confirms it works before we rely on it.

Lane M uses a short design ("architect-lite"): reuse decisions, changes to shared code, and conformance only. Lane S has no design stage.

### 6.3 Architecture Reviewer — `corps-agent-arch-reviewer`

An independent second architect, run as a context-free subagent.

- **Given:** `spec.md`, `design.md`, ADRs, `feature-context.md`, the profile. **Not given:** the conversation in which the design was made, or the architect's notes on why (F9's rubric says the same: the document must stand alone).
- **Checks, in order:**
  1. BMad's `rubric-architecture.md` through `bmad-facilitate` validate.
  2. Ladder audit: for each component, would a higher rung have worked? It re-runs `similar` itself.
  3. Blast-radius audit: every shared symbol the design changes appears in the analyst's list with all callers addressed, and uses parallel change.
  4. Scenario walk-through: each quality scenario traced through the design; risks and trade-offs named.
  5. Conformance: every departure has an ADR with a filled-in confirmation.
  6. Requirement coverage: each requirement ID maps to a design element, and nothing is designed that no requirement asks for.
- **Loop:** at most two revision rounds, then `escalate` to the user with the open findings.

### 6.4 Senior Developer — overrides on `bmad-build` and `bmad-agent-dev`

No new skill. The overrides make the build behave as section 10.5 of the master plan describes:

- **Planning time (`persistent_facts`, activation steps):** fill the Code Map from `feature-context.md` and do not search afresh unless the file says confidence is low; record the rung per change in Design Notes; put tidying in its own task; add `feature-context.md`, `design.md` and house rules to the plan's `context:` list.
- **Before any change:** run `baseline.py record` on the affected tests (full suite when affordable) so pre-existing failures are known.
- **Characterisation first:** when the context lists changed code no test reaches, the first task writes tests that pin current behaviour.
- **Implementation handoff (`workflow.implementation_handoff`):** the implementer follows the rungs in the plan, never weakens or deletes an assertion to make a test pass, stops and reports when it needs something the plan does not allow, and follows whatever M0 decides about committing (F3).
- **After:** `baseline.py compare` and the project's own architecture or duplicate checks when present.
- **Scope change:** if the approved scope or design must change, it stops and returns to the PM or architect; it does not widen the work.
- `review = "quick"` for the build's own review (F8).

Test practice (test-first for everything, for logic only, or alongside) is read from the profile once it is recorded there. That is an open decision (section 10).

### 6.5 Senior Code Reviewer — `corps-agent-code-reviewer` plus lenses

- **The agent:** prepares the facts (`diff_facts.py`), invokes `bmad-code-review` at `thorough` with `fixes = "handoff"`, then writes `code-review.md`. It never edits code.
- **The lenses** (appended to `thorough_lenses`, each a context-free subagent given the diff, the facts file and the one profile file it needs):

| Lens id | Asks | Facts it starts from |
|---|---|---|
| `corps-reuse` | Did the diff create something the catalog or the code already offers? Is each recorded rung honest, including "does not fit" reasons? | new symbols with their `similar` matches |
| `corps-blast-radius` | Did a shared signature or behaviour change? Is every caller still correct and tested? Was it done as a parallel change? | changed shared symbols with callers and reaching tests |
| `corps-conformance` | Dependency direction, boundaries, `patterns.md`, the approved design and its ADRs. Unrelated edits and speculative generality | files changed outside the plan's Code Map; new dependencies |
| `corps-ui-conformance` | Library components, tokens, accessibility, all states. Runs only when the diff touches UI | changed UI files |
| `corps-test-quality` | Could each new test fail? Edge cases from the matrix, over-mocking, snapshot-only tests for logic | tests added, assertions removed |

- **Blockers decided by script, not lens (F5):** `diff_facts.py` marks hard facts: an assertion removed from an existing test, a changed shared signature with an uncovered caller, a new failure against the baseline. The reviewer agent reports these as blocking whatever triage says.
- **Loop:** at most three fix rounds back to the Senior Developer, then the user decides. Later rounds review only what changed since the last round.

### 6.6 Crew wiring — first slice of `corps-setup`

- Shows the user each override it proposes (architect, dev, build, code review) and why, then invokes `bmad-customize` to write and verify them. It never writes `_bmad/custom/` itself (F1).
- `overrides_status.py` (read-only, a module script) reports which corps overrides are present, missing or changed, so every stage can refuse to run half-wired and say what to do.
- **Shipped in v0.4.0:** the skill, the script and one override, `uncommitted` on `bmad-build`. Each override appends one entry opening `Agent Corps (<id>):`, so `changed` means an older Agent Corps entry with the same id. Later slices add their entries to the script's `OVERRIDES`; scalar overrides (none yet) will need a `conflict` state for a value the user set themselves.
- If the user already has their own review or build customisation, it asks which to keep, as section 8.3 of the master plan requires.

## 7. Scripts

All run through `uv run`, carry PEP 723 metadata, print JSON, exit non-zero on failure, and have tests under `tests/corps/<skill>/`.

### 7.1 `corps-impact-analyst/scripts/feature_context.py`

- `gather --symbol … --path …`: runs the graph queries and returns touchpoints, callers, implementations, affected tests, unreached code, similar names and hotspot flags in one object.
- `check FILE`: validates the contract in 5.1 and the token budget.

### 7.2 `corps-agent-code-reviewer/scripts/diff_facts.py`

From the diff against the plan's `baseline_revision`: new and changed symbols; `similar` matches for new ones; callers and reaching tests for changed shared ones; files outside the Code Map; new dependencies in manifests; tests added; assertions removed from existing tests; size. Declared a module script so the developer stage can run it too.

### 7.3 `baseline.py` (module script)

`record` runs the given test commands and stores results; `compare` reports new failures, fixed tests and pre-existing failures separately.

### 7.4 `corps-setup/scripts/overrides_status.py` (shipped)

`check --project-root DIR` reads each BMad skill's team and personal override files under `_bmad/custom/` and reports each expected entry as `present`, `changed` or `missing`, with `ready`; `show` gives each entry, its reason and the TOML block for `bmad-customize`. It reads the override files rather than `resolve_customization.py`, which needs the BMad skill's installed folder (it differs per host) and returns the merged value without saying which file holds the entry. The toolsmith pre-pass reports this as `custom-io`; the exception is deliberate, and the script only reads.

## 8. Build order

Each milestone ends with the repository's checks green: `pytest`, `ruff check`, `ruff format --check`, and the toolsmith pre-pass on every skill touched. Each release bumps `version` in `bmod-corps/bmod.toml`.

| # | Milestone | Deliverable | Done when |
|---|---|---|---|
| MB ✅ | Build route (v0.4.0) | `corps-build`, `corps-setup` with `overrides_status.py` and the `uncommitted` override, `pm_gate.py` as a module script | SKTechV2 resumes S1 on the route: tickets from the slice map, S1 built and reviewed in its own subagents, commit asked |
| M0 | Confirm the unknowns | A short findings note in this file's section 10; no code | F3 resolved; a corps template that `extends` `solution-design` is listed by BMad's template lister; a lens appended in `_bmad/custom` appears in a rendered `bmad-code-review`; the plan's `context:` list reaches the implementer; roster cross-module question answered |
| M1 | Prove the profile | `corps-codebase-intel` run on one real project of yours | You confirm `reuse-catalog.md` and `patterns.md` are right; gaps fed back into that skill |
| M2 | Sample project with planted problems | `tests/corps/fixtures/` (or `evals/`): a small app with a shared helper, a high fan-in function, a boundary rule, a UI token | The fixture builds, its graph is generated in a test, and the planted problems are documented as the expected catches |
| M3 | Analyst and ladder | `corps-impact-analyst`, `feature_context.py`, trigger evals | On the fixture, the context lists the planted helper as a candidate and every caller of the high fan-in function; `check` passes; within budget |
| M4 | Wiring and architect | architect override and corps design template, added to `corps-setup`'s overrides | After wiring, Winston's design for a fixture feature cites the context, records rungs, and writes an ADR for the planted departure |
| M5 | Architecture reviewer | `corps-agent-arch-reviewer`, `roster.toml` | Given a design that modifies the shared function in place and misses a caller, it returns `changes` naming both; a sound design is approved |
| M6 | Senior developer | build and dev overrides (added to `corps-setup`), `baseline.py`, used by `corps-build`'s builders | On the fixture the build reuses the helper, records rungs, adds characterisation tests first, and `compare` shows no new failures |
| M7 | Senior code reviewer | `corps-agent-code-reviewer`, five lenses, `diff_facts.py`; replaces `corps-build`'s plain review subagent | Catches the planted duplicate, breaking change, boundary violation, hard-coded token and weakened assertion; raises nothing on a clean diff |
| M8 | End to end | Behaviour evals through `bmad-eval` on more than one model; help files; README and master plan updated | One lane-M and one lane-L fixture feature run analyst to review and resume after a pause |

M2 comes before any skill on purpose: the planted problems define what "works" means, so every later milestone is checked against them and against a clean case that must produce no findings.

## 9. Evals

- **Trigger evals:** `evals/corps/<skill>/triggers.json`, 8 to 10 cases each way, for the three new skills.
- **Behaviour evals** on the fixture, each with a clean twin that must pass without findings (false-positive traps):
  - a second date-formatting helper where one exists (reuse);
  - a shared function changed in place with one uncovered caller (blast radius);
  - a domain module importing from infrastructure (conformance);
  - a hard-coded colour (UI conformance);
  - a test whose assertion was loosened to pass (test quality);
  - a helper that *looks* reusable but belongs to an unrelated concept (the reviewer must accept "does not fit").
- At least three runs per case; fewer is a quick look, as BMad's eval skill says.

## 10. Risks and decisions

**Risks**

1. **Catalog quality decides everything.** If `reuse-catalog.md` misses a helper, no agent will reuse it. Mitigation: M1, plus the reviewer's own `similar` run as a second net.
2. **Graph blind spots.** Dynamic dispatch, dependency injection and reflection hide callers. Mitigation: low-confidence marking, text search for the symbol name as a cross-check in `gather`, characterisation tests.
3. **Name similarity is not meaning.** `similar` matches names, so a duplicate with a different name slips through. Mitigation: the reuse lens reads the catalog by purpose. A later option is the project's own duplicate detector (PMD CPD, jscpd) when present; embedding-based detection is unproven and not planned.
4. **BMad drift.** Override keys, lens ids and plan sections can change. Mitigation: `overrides_status.py`, a pinned minimum version, evals re-run on each BMad release.
5. **Reviewer noise.** Five extra lenses can bury real findings. Mitigation: clean-twin evals, each lens told what not to flag, UI lens conditional.
6. **Cost.** Lane L runs many subagents. Mitigation: facts files keep each lens small; later rounds review only the change.

**Decisions needed from you**

1. **Commits (F3, F13): decided 2026-12-12.** Nothing is committed without asking the user. `bmad-build` gets the `uncommitted` override and `corps-build` asks after each reviewed story; `bmad-build-auto`, which must commit, runs only after the user's recorded yes to local commits on the feature's own branch; nothing is pushed unless asked.
2. **User approval gates** after architecture review: on by default, mandatory, or left to the orchestrator phase? After code review, `corps-build` already stops for the commit question on every story.
3. **Test practice:** should the profile record test-first, logic-only or alongside, and the developer follow it?
4. **Which real project for M1**, and which stack the fixture should use first.
5. **Where the corps design sections live:** an extending template (proposed) or instructions in the architect override only.

## 11. Sources

- Google Engineering Practices, "What to look for in a code review": https://google.github.io/eng-practices/review/reviewer/looking-for.html
- MADR 4.0.0 template (Decision Drivers, Considered Options, Consequences, Confirmation): https://github.com/adr/madr
- SEI, Architecture Tradeoff Analysis Method: https://www.sei.cmu.edu/library/the-architecture-tradeoff-analysis-method-2
- Fitness functions: https://www.infoq.com/articles/fitness-functions-architecture/ and https://www.thoughtworks.com/radar/tools/archunit
- GitClear duplication findings, as reported: https://www.devclass.com/ai-ml/2025/02/20/ai-is-eroding-code-quality-states-new-in-depth-report/1626250 and https://thenewstack.io/ai-coding-duplication-rose/
- Anthropic, "Effective context engineering for AI agents": https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Independent AI review and verification: https://www.sonarsource.com/resources/library/can-ai-review-its-own-code-reliably/
- Spec-driven development and its limits: https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
- Duplicate detectors: https://github.com/kucherenko/jscpd
- Cited from memory, not re-read for this plan: Fowler (*Refactoring*, parallel change), Metz ("The Wrong Abstraction"), Feathers (*Working Effectively with Legacy Code*), Ousterhout (*A Philosophy of Software Design*), Beck (*Tidy First?*), Hyrum's Law, ISO/IEC 25010, OWASP ASVS, Ford, Parsons and Kua (*Building Evolutionary Architectures*).
- BMad facts in section 2 were read from the `../BMAD-METHOD` checkout at v7.2.0.
