# Agent Corps — Implementation Plan

Status: draft v9 · Base: BMad Method v7.2.0 (installed as a dependency) · Repo: rohithkunchamwar/agent-corps · Date: 2026-12-06

## 1. Goal

A team of agents and sub-agents that any project can call on for each feature. For every feature, the team:

- takes **whatever the requester provides**: typed details, Teams/Zoom transcripts, Word documents, emails, presentations. It consolidates these into one clear, agreed specification after asking clarifying questions;
- moves the feature through **PM → Architect (+ Architecture Reviewer) → UX/UI (when needed) → Senior Developer → Senior Code Reviewer → Tester**, with a defined handoff at each step;
- understands the existing architecture, code, UI system, **existing tests**, and how features depend on each other, **without re-reading the codebase each time**;
- reuses what already exists (utilities, classes, interfaces, components, test helpers) before creating anything new, and extends code without breaking the places that already use it;
- follows widely accepted architecture and development principles, adapted to the project's own established conventions;
- works the same way for **existing projects** (brownfield) and **new projects** (greenfield).

## 2. Guiding decisions

| # | Decision | Why |
|---|---|---|
| D1 | **Understand once, slice per feature, update incrementally.** The codebase is mapped once per project into a Graphify knowledge graph plus a small "project profile". Each feature gets a small *feature context pack* from graph queries. After each merge, only the changed files are re-mapped. | Re-reading the codebase for every feature, multiplied by every agent, is what would make the cost unbounded. |
| D2 | **Size the team to the feature.** Triage picks the crew; small changes skip PM, UX and architecture. | Second-biggest cost lever after D1. |
| D3 | **Agent Corps is its own repository (`rohithkunchamwar/agent-corps`), a BMad community module in `skills/corps/` that depends on official BMad.** It changes BMad's agents only through `customize.toml` overrides and never copies or edits BMad files. | Users get BMad's updates straight from BMad; BMad's repo-wide validators (which assume official modules) don't constrain us; no merge conflicts. Decided after Phase 0 showed BMad's validators reject a third-party module inside its own repo. |
| D4 | **The user's decisions come first, then the project's habits, then our standards.** Order of precedence: (1) the user's and team's written rules (`CLAUDE.md`, `AGENTS.md`, Copilot, Cursor, Antigravity and other instruction files, plus their own skills; section 8.3); (2) patterns already established in the code; (3) the Agent Corps standards pack; (4) general market practice. A lower level never silently overrides a higher one; a recorded ADR or the user's explicit say-so can. | The user has already made these decisions. Re-arguing them, or mixing two styles in one codebase, is worse than either choice. |
| D5 | **Scripts do the mechanical work, prompts do the judgment.** File conversion, graph queries, fan-in counts, finding affected tests, coverage numbers. | This follows BMad's "determinism" rule, and scripts cost no tokens. |
| D6 | **Graphify is preferred but optional.** If it isn't available, fall back to targeted search done by sub-agents, and say so. | BMad runs across several AI tools; skills must not break when a tool is missing. |
| D7 | **Every handoff is a file with a contract.** Each stage writes a defined artifact and must pass a readiness checklist before the next stage starts. Stages pass files, not chat history. | Keeps each agent's context small and makes the pipeline resumable and auditable. |
| D8 | **Everything traces back to its source.** Each requirement carries an ID and a citation to the transcript, email or document line it came from. That ID follows it into architecture, code and tests. | Reviewers and testers can prove what was asked; nothing gets invented. |
| D9 | **Nothing goes to the architect without the user's explicit approval.** The PM's package is presented for approval; only a clear "approved" moves it on. Any later change to the approved scope goes back for re-approval. | Building the wrong thing is the most expensive mistake; one approval step stops it early. |
| D10 | **No commits, pushes or PRs by default.** Agents leave changes in the working tree. At the end they show what changed and ask whether to commit, and push or open a PR only if asked. | The user stays in control of their history and remote; this also matches most teams' rules. |

## 3. What BMad already gives us (reuse, don't rebuild)

| Need | Already in BMad | Gap we fill |
|---|---|---|
| Ingest transcripts, threads, documents | `bmad-ingest`: turns a raw input into a note where **every item cites its place in the raw**; independent reviewer pass; `## Unclear in the source` section; templates for meeting, thread, document, user interview, discovery workshop | no conversion of `.docx`/`.pptx`/`.msg`/`.eml`/`.vtt`; one note per source with no combined, cross-source picture; raw files stored inside the repo by default (privacy) |
| Requirements | `bmad-agent-pm` (John): PRD, `prd-epic`, Requirement IDs (`REQ`/`FR`), invariants, OKRs; `bmad-agent-po` (Sofia): slicing into stories | no structured clarification round across many sources; no conflict detection between sources |
| Pushing back on drafts | `bmad-advanced-elicitation`, `bmad-party-mode` | none |
| Architecture | `bmad-agent-architect` (Winston), `arch-epic` / `solution-design` / ADR / `security-review` templates, `rubric-architecture.md` | no independent second architect; no blast-radius analysis from a graph |
| UX/UI | `bmad-agent-ux-designer` (Sally): `DESIGN.md` tokens, `ux-epic`, UX audit | no inventory of the existing component library before designing |
| Build | `bmad-build`: plan → implement → review; plan **Code Map** records "what to reuse, what not to change"; I/O & edge-case matrix | Code Map filled by ad-hoc search for every feature; no reuse ladder; no caller analysis |
| Review | `bmad-code-review` + build review lenses (arrays in `customize.toml`, so we can add our own) | no senior-reviewer persona; no reuse, blast-radius, UI or architecture-conformance lenses |
| Tests | `bmad-qa-generate-e2e-tests`; build step 3 checks every matrix row has a passing test | no inventory of existing tests; no baseline run; no regression selection; no coverage check |
| Project rules | `bmad-project-context` (lean `AGENTS.md`, pitfalls) | none |
| Trackers | ticket tree; Jira/Linear/GitHub sync | none |

## 4. Target architecture

```mermaid
flowchart TB
  subgraph IN["Intake"]
    SRC[Typed details · transcripts · Word · email · slides] --> CONV[Convert to text] --> ING[bmad-ingest: cited note per source]
  end
  subgraph L1["Project Intelligence (once per project, refreshed per merge)"]
    G[Graphify graph] --> P[Project Profile<br/>reuse · UI system · patterns · tests · hotspots]
  end
  subgraph L2["Standards Pack"]
    S[Architecture · Code · Testing · Security · UI · per-stack]
  end
  subgraph FP["Per-feature pipeline"]
    PM[PM: consolidate + clarify] --> PI[Product impact & conflicts<br/>with other features + in-flight work]
    PI --> FM[Flows + mockups] --> AP{{User approval}}
    AP -.changes requested.-> PM
    AP --> T[Triage] --> IA[Impact & Reuse Analyst]
    IA --> A[Architect] --> AR[Architecture Reviewer]
    AR --> UX[UX/UI designer if needed] --> DEV[Senior Developer]
    DEV --> REV[Senior Code Reviewer] --> QA[Tester] --> CM{{Ask user: commit?}} --> DONE[Learn + update profile]
    REV -.fix loop.-> DEV
    QA -.defects.-> DEV
    UX -.needs API/data change.-> A
  end
  ING --> PM
  L1 --> PI & IA
  L2 --> A & AR & DEV & REV & QA
  HR[House rules: CLAUDE.md · AGENTS.md · Copilot · Cursor · Antigravity · user skills] --> PM & A & DEV & REV & QA & CM
  DONE -->|incremental re-map, catalog + test inventory update| L1
```

## 5. Stage 0 — Feature intake (new: `corps-intake`)

### 5.1 Accepting any input

- **Typed details:** saved as-is as a source.
- **Files:** a conversion script (PEP 723, `uv run`) turns each file into Markdown before ingest:
  - Word: `.docx` (text, headings, tables, comments, tracked changes noted)
  - PowerPoint: `.pptx` (slide text, speaker notes, slide numbers kept for citation)
  - Email: `.eml` / `.msg` (headers, thread order, attachments extracted and converted recursively)
  - Transcripts: `.vtt` / `.srt` / Teams and Zoom `.txt` / `.docx` exports (speaker and timestamp kept)
  - PDF, `.xlsx`/`.csv` (as tables), images and screenshots (described and linked)

  Candidate libraries are confirmed in Phase 1, e.g. Microsoft `markitdown` (MIT) with `python-docx` / `python-pptx` / `extract-msg` fallbacks.
- **Each source → `bmad-ingest`** with the matching template (meeting, thread, document, user interview, discovery workshop). This gives one cited note per source, reviewed by an independent reader.

### 5.2 Privacy

Transcripts and emails often contain names, customer data and internal discussion. Intake therefore:
- stores raw files in a **git-ignored** folder by default (`_bmad-output/corps/intake/raw/`), configurable;
- offers to redact detected secrets and personal data (emails, phone numbers, keys) before notes are written;
- never sends source content to external services beyond the model in use.

### 5.3 Output

`feature-<slug>/intake/` holds the cited notes plus `sources.md` (an index: what each source is, date, author, type).

## 6. Stage 1 — Product Manager: consolidate and clarify

Built as `corps-pm-consolidate`, a workflow skill with its own PM stance; teams that want John (`bmad-agent-pm`) to offer it can add a `[[agent.menu]]` item through `bmad-customize`. It writes the package to `<features_folder>/<slug>/pm/`:

| File | Written by |
|---|---|
| `product-impact.md` (frontmatter `touchpoints`, `features` for other features' scans), `flows.md` (`status`, `ui`), `mockups/*.html`, `decisions.md` (`## Q-n` sections with `- **Status:**`, `**Blocks:**` … lines), `one-pager.md` | the PM, from `assets/template-*.md` |
| `spec.md` | `bmad-facilitate` with BMad's `prd-epic` template (feature) or Agent Corps' `bug-report` template (bug, shipped in `bmod-corps/doc-templates/` so John can offer it too), mode `fast` |
| `approval-request.md`, `approval.md` | `pm_gate.py` |

Deterministic parts are scripts: `inflight_scan.py` (other features with overlapping `touchpoints`, unmerged branches with overlapping changed files, open PRs via `gh`) and `pm_gate.py` (`ready`: the Definition of Ready below; `request`: freeze the package under a SHA-256 hash; `record`: approved / changes / parked / rejected, `approved` only on an unchanged package; `status`: `stale` once anything changes after approval). Code questions go to `corps-codebase-intel`.

0. **Ask for the request first.** Before reading code, running a script or starting any other skill or agent, the PM asks whether it is a feature or a bug and for its details (a feature: what it should do, for whom and why; a bug: what happened, what was expected and how to make it happen), and whether the user has documents, transcripts, emails, slides, screenshots, logs, a folder or links. Intake runs only on material the user hands over in that conversation; it never runs automatically, on files the agent found, or to fill a gap. A description typed in chat is saved verbatim as `request.md` and used without intake. Headless with no request, the PM ends with `status: needs_input` and starts nothing. The orchestrator (Phase 7) keeps this rule: no stage or agent starts before the PM has the request.
1. **Consolidate** the request (intake notes or `request.md`) into one picture: problem, users, goals, scope, non-goals, requirements, constraints, acceptance signals. Every item keeps its source citation (D8).
2. **Detect conflicts and gaps across sources.** For example, the email says "admin only", the call says "all users"; or the slides mention an export that nobody specified. Each conflict lists both sources, their dates and the proposed resolution (the latest decision by the accountable person wins unless told otherwise).
3. **Check what already exists.** Before asking anything, the PM reads `feature-map.md` and queries the graph, so it doesn't ask what the code already answers ("does an export feature already exist?") and so it catches requests for something that already exists in another form.
4. **Analyse the impact on other features and the conflicts with them** (section 6.1). This happens **before** anything goes to the architect.
5. **Draw the flows and mockups** (section 6.2) so the requester can see and confirm what's being asked for before any design or code starts.
6. **Check non-functional requirements** so they get asked about up front: performance, security and permissions, privacy/PII, accessibility, audit and logging, i18n, data migration, backward compatibility, rollout and feature flags, analytics.
7. **Ask clarifying questions in one batch, not one at a time.** This includes every impact and conflict that needs a decision. Each question is numbered and states why it matters, the options, the PM's recommendation, whether it **blocks** progress, and **who should answer** (the requester, or the owner of an affected feature). Answers are recorded in `decisions.md` with who decided and when. A follow-up round happens only if answers open new gaps.
8. **Write the spec:** `prd-epic` (or a `bug-report` for bugs, section 6.3; a lighter spec for lane S arrives with triage in Phase 7) with requirement IDs, acceptance criteria (EARS, as BMad already uses), non-goals, the accepted impacts on other features, links to the approved flows and mockups, and open-but-non-blocking questions.
9. **Readiness gate (Definition of Ready):** no blocking questions open; every requirement cited and testable; NFRs addressed or explicitly out of scope; **every high-severity impact on another feature accepted by that feature's owner, or designed around**; flows (and mockups, for UI work) confirmed by the requester; for bugs, reproduced or explicitly marked not reproducible. Then the mandatory user approval (section 6.4).
10. **Stakeholder summary:** a one-page plain-language summary the requester can approve or share. It includes "what else this changes for users" and embeds the main flow and mockups.

### 6.1 Cross-feature impact and conflict analysis

This is a product-level question: *what else in the product changes, breaks or behaves differently because of this feature?* It's a separate question from the architect's code-level one about which classes change.

**How it's done (cheaply):**
- The PM runs the Impact Analyst in **product mode**: graph scripts map the request's touchpoints (screens, endpoints, entities, rules) to the features in `feature-map.md` that share them. The PM reasons over that short list, not over the code.
- Separately, it reads **work in progress**: other feature folders under `corps/features/` that aren't merged, open PRs and branches touching the same areas (`gh`), and tickets in BMad's ticket tree.

**What it checks:**

| Area | Questions raised |
|---|---|
| Overlap and duplication | Does an existing feature already do part of this? Should we extend it instead of building a second one? |
| Business rules | Does a new rule contradict an existing one (e.g. a discount rule versus a pricing rule, an approval limit versus an existing workflow)? Which one wins? |
| Shared data | Does it change the meaning, shape, lifecycle or ownership of an entity other features read or write (status values, required fields, deletion)? Who else reports on this data? |
| Shared screens and flows | Does it change a screen, navigation step or component other journeys pass through? Do other flows need the same change for consistency? |
| Roles and permissions | Does it change who can see or do what? Does it create a new role, or a gap or escalation path in existing permissions? |
| APIs and external consumers | Does it change an API that mobile apps, partners or integrations call? Do they need versioning or a deprecation period? |
| Side effects | Notifications, emails, webhooks, events, scheduled jobs, audit logs, search indexes and caches that other features rely on or that would now fire differently. |
| Reports, analytics and billing | Does it change numbers in dashboards, exports, invoices or usage metering? Will historical data still be comparable? |
| Existing users and data | What happens to records created before the change? Is a data migration or backfill needed? Will existing users notice changed behavior, and do they need to be told? |
| Configuration and feature flags | Does it interact with existing flags, tenant settings or environment config? |
| Localisation and content | New or changed text, translations, help content, legal or terms wording. |
| Compliance and privacy | New personal data collected, retention, consent, regulated flows (payments, health, finance). |
| Performance and capacity | Does it add load to shared services or slow down a busy flow other features depend on? |
| In-flight work | Is another feature changing the same screens, entities, rules or APIs right now? Which should land first? Do they need a shared decision? |
| Operations and support | Support scripts, runbooks, training material, monitoring and alerts that need to change. |
| Release and rollback | Can this ship independently, or must other features change at the same time? Can it be switched off without breaking them? |

**Output:** `product-impact.md`, an impact matrix with one row per affected feature or area:

| Affected feature/area | What changes | Type (conflict · dependency · side effect · overlap) | Severity (high · medium · low) | Evidence (source citation or graph path) | Owner to consult | Proposed resolution | Status |
|---|---|---|---|---|---|---|---|

- **High** items become blocking clarifying questions addressed to the affected feature's owner.
- **Medium** items become non-blocking questions or explicit notes for the architect.
- **Low** items are listed for the tester's regression scope.
- Every row carries evidence. The PM doesn't flag a conflict it can't point to; anything it suspects but can't confirm goes under "to verify".

The architect receives `product-impact.md` together with the spec, so design starts with the product-level risks already known and decided.

### 6.2 Flows and mockups

The PM produces these at **low fidelity**, to confirm *what* is being built. The UX designer later turns them into the real design (*how it looks and feels*). The PM reuses the renderers BMad's UX designer already has (`creative-tools.md`: self-contained HTML prototypes, Excalidraw wireframes, and Figma/Stitch/Penpot through MCP when configured) rather than new tooling.

| Artifact | When | Format | Content |
|---|---|---|---|
| **User flow** | every feature with user-visible behavior | Mermaid flowchart in `flows.md` (renders on GitHub and in docs) | actors and roles, entry points, numbered steps, decisions, error and edge branches, exit states; each step tagged with the requirement ID it covers |
| **Before / after flow** | changes to an existing feature | two Mermaid flows side by side | the current flow (taken from the feature map and code, not memory) and the new one, with the differences highlighted; makes "what changes for users" concrete |
| **System sequence** | flows that cross services, integrations, jobs or notifications | Mermaid sequence diagram | who calls whom, events emitted, other features touched (cross-checked against `product-impact.md`) |
| **State diagram** | entities with a lifecycle (order, request, approval) | Mermaid state diagram | allowed states and transitions; makes conflicts with existing status values visible |
| **Wireframe mockups** | features with UI | low-fidelity HTML or Excalidraw in `mockups/`, one per key screen | layout, content and actions, using the names of real components from `ui-system.md` so the mockup already reflects what exists; key states (empty, loading, error, no permission) |
| **Clickable prototype** | optional, when a flow is hard to agree on from static screens | single self-contained HTML file | the main path only, for the requester to click through |

Rules:
- Every screen and step traces to a requirement ID, and every requirement with user-visible behavior appears in a flow.
- Brownfield: mockups start from the **existing screen** (structure inferred from the code, or a screenshot the requester provides) and show only what changes, so nobody reviews a redesign that wasn't asked for.
- If the project has no UI or the change is backend-only, the PM writes the flow and sequence diagrams and skips the mockups.
- The requester confirms flows and mockups as part of the clarifying round. Feedback updates them, and `decisions.md` records the approved version.

### 6.3 Bugs

Bugs go through the PM too, in a lighter form. Its job is to make sure the bug is real, understood and correctly scoped before anyone fixes it.

1. **Intake:** the same sources as features, plus screenshots, screen recordings, logs, error messages, stack traces, monitoring links and support tickets.
2. **Bug report** (`bug-report.md`), with every item cited to its source:
   - summary; environment, version and build; affected users, roles, tenants and devices;
   - **steps to reproduce**, then **expected** versus **actual** behavior (expected behavior cited from the spec, docs or feature map where possible, so we know it's a bug and not a feature request);
   - frequency, first seen, and whether it's a regression (which release or change introduced it, from git history when it can be found);
   - severity (impact) and priority (urgency), kept separate;
   - workaround, if any.
3. **Is it really a bug?** If the "expected" behavior isn't backed by any spec or existing behavior, the PM raises it as a **change request** and sends it down the feature path instead.
4. **Reproduce:** a sub-agent tries to reproduce it, using an existing test, a new failing test, or the documented steps. The result is recorded: reproduced, not reproduced (with what was tried), or needs access to data or an environment the agent doesn't have.
5. **Flows:** the current (broken) flow next to the expected flow, marking the step where it goes wrong; a mockup only when the fix changes what users see.
6. **Impact:** a light version of section 6.1. Which other features share the broken code or data? Could they have the same bug? Has bad data already been written that needs repair? Do users need to be told?
7. **Root-cause hypothesis:** where the fault probably is, using the graph, marked as a hypothesis for the developer to confirm.
8. **Acceptance:** the reproduction becomes a failing test that must pass after the fix, plus regression tests for the features listed in step 6.

Triage then routes the bug: lane S if the fix is contained, lane M or L if the root cause sits in shared code, data or an API (the same rules as features).

### 6.4 User approval (mandatory gate before the architect)

Once the readiness gate passes, the PM presents the **approval package**:
- the stakeholder summary;
- the spec or bug report, with requirement IDs and acceptance criteria;
- `product-impact.md` (impacts on other features and how each was resolved);
- flows and mockups;
- decisions made, and the open questions that are still non-blocking;
- the proposed lane (S/M/L) and what happens next.

The user then chooses:
- **Approve:** the package is frozen. `approval.md` records who approved, when, and a content hash of the approved files. Only now does the feature go to triage and the architect.
- **Request changes:** the PM revises and presents again. Every round is recorded.
- **Reject or park:** the feature stops, and `approval.md` records why (`state.json` adds the stage in Phase 7).

Rules:
- Silence, "looks fine" in passing, or approval of a *different* version doesn't count. The approval must be explicit and must match the current hash.
- This gate **can't be switched off** by configuration. A team can add approvers (e.g. the owner of an affected feature) but can't remove the user's approval.
- **Change control:** if a later stage (architect, UX, developer, tester) finds that the approved scope must change, the feature goes back to the PM. The PM updates the package, highlights the difference, and asks for approval again. Agents never quietly widen or narrow the approved scope.
- For lane S bugs the package is short (bug report, flows, fix scope), but approval is still required. A user can approve several small items in one go.

## 7. Stage 2 — Triage

Runs after the spec. It uses the spec plus the Impact Analyst's fan-in and hotspot data:

| Lane | When | Team |
|---|---|---|
| **S — small** | contained bug fix or small change within existing patterns, no shared-code changes | PM-lite (bug report or spec-lite, flows) → Dev → Reviewer → Tester |
| **M — UI/feature** | new screens or flows, local backend changes | PM → Architect-lite → UX → Dev → Reviewer → Tester |
| **L — cross-cutting** | shared code, data model, APIs, hotspots, security-sensitive | PM → Architect → **Architecture Reviewer** → UX → Dev → Reviewer → Tester |

Touching a hotspot or a high fan-in symbol automatically moves the feature into lane L. A person can override the lane.

## 8. Layer 1 — Project Intelligence (shared by all stages)

### 8.1 Knowledge graph (Graphify)

- **Build:** `graph_build.py` runs `graphify update` (PyPI package `graphifyy`, pinned `>=0.9.127,<0.10` in the script's PEP 723 header, so `uv run` installs it). It parses code locally with tree-sitter, needs no API key, and reuses its cache for unchanged files: about 6 seconds for a 1,000-file repository, and near-instant when little changed. Every run updates it, so no git hook or CI step is needed.
- **Queries:** `graph_query.py <command>` reads `graphify-out/graph.json` directly (stdlib only, JSON out, under 0.1 seconds). Graphify's own query commands miss tests that reach code indirectly, so Agent Corps uses its own:
  - `callers NAME` — who uses this function, class, method or file, with fan-in; `--depth` for callers of callers.
  - `implementations NAME` — subclasses and implementors, with the methods each overrides.
  - `affected-tests PATH… / --symbol NAME` — tests that reach the changed code through any chain of calls, imports or inheritance, and the changed code no test reaches.
  - `similar NAME` — existing symbols with a similar name (synonyms folded: get/fetch/load, user/account…), to catch duplicates before creating.
  - `hotspots` — highest fan-in symbols and files, and file-level import cycles.
  - `stats`, `communities` — size, languages, and clusters of related code as a starting point for the feature map.
- `graph_build.py` and `graph_query.py` are declared as module scripts, so later stages call them from `_bmad/corps/scripts/`.
- Graph contract relied on (pinned by an end-to-end test against real Graphify): node `id`, `label`, `source_file`, `source_location` (`L<n>`; absent for external modules), `_callable_class`; edges in `links` with `source` → `target` and `relation` (`calls`, `imports_from`, `inherits`, `contains`, `method`, …).

### 8.2 Project Profile

Stored at `{output_folder}/corps/profile/`, stamped with the commit it was built from, each file roughly 1–2k tokens. These hold rules and pointers; the map itself is the graph.

| File | Contents |
|---|---|
| **`feature-map.md`** | The product view of the codebase, used mainly by the PM. One entry per existing feature or capability: what it does for which users and roles; its entry points (screens and routes, API endpoints, jobs, events, notifications, reports); the data entities it owns or reads; the business rules it enforces; its feature flags and config; external consumers (mobile apps, partner APIs, integrations); its owner or stakeholder; and its links to other features ("checkout reads Cart and Pricing, writes Order, emits OrderPlaced"). Built from the graph plus existing PRDs and docs, then confirmed by a person. |
| `reuse-catalog.md` | Shared utilities, base classes, interfaces, services, hooks, API clients, error and logging helpers: path, purpose, fan-in, **how each is meant to be extended**. |
| `ui-system.md` | Component library in use, where shared components live, design tokens and theming, styling approach, form, validation, state and data-fetching patterns, routing, i18n, accessibility conventions, one example file per pattern. |
| `patterns.md` | Architecture style, module boundaries, dependency direction, DI and config, error handling, API conventions, naming and folder rules. |
| **`test-inventory.md`** | Test frameworks and runners per layer (unit, integration, e2e); where tests live and naming; **shared fixtures, factories, mocks, test utilities and builders to reuse**; how to run each suite; coverage per module (from the project's coverage tool when present); modules with no tests; known flaky or skipped tests; CI test commands. |
| `hotspots.md` | High fan-in or fragile code needing architect sign-off; cycles. |

Freshness: `profile_status.py stamp` records the commit each profile file describes; `profile_status.py check` lists, per file, the cited paths changed (committed or not) or deleted since, so a refresh re-verifies only those claims.

### 8.3 House rules: the user's existing decisions

Before any agent works on a project, `corps-codebase-intel` finds every instruction file and existing skill the user or team has, so Agent Corps follows decisions already made instead of contradicting them.

**What it looks for** (confirmed in Phase 2; the full list lives in `house_rules_scan.py`, and teams add their own globs through `workflow.house_rules_extra`):

| Source | Typical locations |
|---|---|
| Claude Code | `CLAUDE.md` and `CLAUDE.local.md` at the root and in subfolders, `@` imports inside them, `~/.claude/CLAUDE.md`, `.claude/rules/`, `.claude/settings.json` (permissions and hooks) |
| Cross-tool | `AGENTS.md` (root and nested), `README` / `CONTRIBUTING.md` sections on conventions |
| GitHub Copilot | `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `.github/prompts/*.prompt.md` |
| Cursor | `.cursor/rules/*.mdc` (with their glob scopes), legacy `.cursorrules` |
| Google Antigravity / Gemini | `.agent/rules/`, `.agent/workflows/`, `GEMINI.md`, `~/.gemini/GEMINI.md` |
| Others | Windsurf (`.windsurf/rules/`, `.windsurfrules`), Cline (`.clinerules`), Junie (`.junie/guidelines.md`), Kiro (`.kiro/steering/`), Codex (`AGENTS.md`) |
| User's own skills and agents | `.claude/skills/`, `~/.claude/skills/`, `.claude/agents/`, `.claude/commands/`, `.agents/skills/`, `.github/skills/`, `.github/agents/`, `.cursor/skills/` |
| Rules enforced by tools | `.editorconfig`, linter and formatter configs (ESLint, Prettier, Ruff, Checkstyle…), `tsconfig` strictness, commitlint, pre-commit hooks, PR and issue templates, `CODEOWNERS`, CI workflows (required checks, test commands) |

**What it produces:** `house-rules.md` in the profile, a consolidated list where every rule cites the file and line it came from, grouped by topic: architecture, libraries allowed or banned, code style, naming, folder structure, testing, security, git and commits, PRs, process. Scoped rules (a Cursor rule for `src/api/**`, a nested `CLAUDE.md`) keep their scope.

**How it's used:**
- Every stage loads the sections of `house-rules.md` that apply to the files and topics it touches.
- When a house rule changes what an agent would otherwise do (for example "use Zustand, not Redux" or "no class components"), the agent follows the rule and says so in its output.
- Precedence follows D4: house rules beat Agent Corps standards. When a standard would contradict a house rule, the standard steps aside and the conflict is noted in the design or review, not acted on.
- **Conflicts between the user's own files** (e.g. the Copilot instructions say Jest, `CLAUDE.md` says Vitest) are put to the user once, as a question with both citations. The answer is recorded in `house-rules.md`. Agent Corps never edits the user's instruction files without asking.
- **The user's own skills and agents:** if the user already has, say, their own code-review or test-writing skill, setup lists it and asks whether Agent Corps should use it for that stage instead of, or alongside, its own. Agent Corps doesn't install a second skill that competes for the same trigger without asking.
- Git and commit rules from these files (Conventional Commits, ticket prefixes, sign-off, no `--no-verify`) feed the commit proposal in section 10.8.
- **Freshness:** `house_rules_scan.py stamp` stores a hash of every source file in `house-rules.md`; `house_rules_scan.py check` reports sources changed, added or removed since, so only those are re-read. It's re-checked before each feature, which costs nothing when nothing changed.
- Personal global files (`~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`) are read locally only. Their rules go in `house-rules.personal.md`, git-ignored, unless the user chooses to share them.

### 8.4 Greenfield variant

House-rules discovery runs the same way: a new repo may still have the user's global rules, a starter template's rules, or the user's own skills.

The Architect and UX designer write the same profile files as **intended standards**: chosen component library, base abstractions, folder layout, and test stack with conventions and coverage targets. The graph starts once code exists.

## 9. Layer 2 — Standards Pack

`skills/corps/corps-standards/references/`, versioned and loaded per section:

- **Architecture:** clean or hexagonal boundaries, DDD where warranted, dependency rule, API design and versioning, idempotency, 12-factor, ADRs, scaling to real load.
- **Code:** SOLID, DRY/KISS/YAGNI, composition over inheritance, open/closed, small cohesive units, explicit error handling, no hidden global state.
- **Testing:** test pyramid, TDD for logic, contract tests for shared interfaces, regression tests for every modified shared symbol, deterministic tests (no sleeps or real network), meaningful assertions.
- **Security:** OWASP Top 10 / ASVS checks for the change; secrets; validation at boundaries; least privilege.
- **UI:** tokens over hard-coded values, reuse before create, compound/atomic components, WCAG 2.2 AA, loading, empty and error states.
- **Operability:** structured logging, metrics and alerts for new flows, feature flags, safe DB migrations (expand → migrate → contract), rollback.
- **Per-stack packs** you choose (e.g. React/Next, Angular, Spring Boot, .NET, Node/Nest, Python/FastAPI).

When a standard conflicts with the project's `patterns.md`, the project wins unless an ADR says otherwise (D4).

## 10. The per-feature pipeline in detail

### 10.1 Impact & Reuse Analyst (new: `corps-impact-analyst`)

Runs after triage. Runs the graph scripts and writes **`feature-context.md`** (target under 3k tokens), shared by every later stage:

1. **Touchpoints:** modules, files and symbols involved.
2. **Reuse candidates:** functions, classes, interfaces, services, UI components **and test utilities**, each with its reuse-ladder rung.
3. **Blast radius:** callers and contracts of every shared symbol that may change.
4. **Existing tests:** which tests cover the touchpoints, current coverage there, gaps.
5. **Genuinely new:** what must be created, why, and where it goes.

### 10.2 The reuse ladder

Agents stop at the first rung that works; each lower rung needs the justification shown.

1. Use as-is.
2. Compose or wrap without touching the original.
3. Extend through an existing extension point (subclass, implement interface, inject strategy, props/slots, config).
4. Additive change to shared code (optional parameter or overload with a default that keeps old behavior, new method). Every existing caller must behave identically.
5. Modify shared behavior: only with every caller covered by tests and the Architecture Reviewer's approval. Prefer deprecating to breaking.
6. Create new: only when 1–5 don't fit and `graph_query.py similar` finds no near-duplicate. It goes where the profile says and gets added to `reuse-catalog.md`.

### 10.3 Architect → Architecture Reviewer

- **Architect** (`bmad-agent-architect`, override): writes `arch-epic` or `solution-design` from the spec, `feature-context.md`, profile and standards. Covers data model and migrations, API contracts, component boundaries, NFR handling, the reuse-ladder decisions, and ADRs for anything that departs from existing patterns.
- **Architecture Reviewer** (new: `corps-agent-arch-reviewer`): an independent second architect. It gets the spec, design, profile, standards and blast radius, **but not the first architect's reasoning** (BMad's own guidance: a reviewer handed an opinion tends to confirm it). Returns approve or findings by severity. At most 2 revision rounds, then a person decides.

### 10.4 UX/UI designer (when the lane needs it)

`bmad-agent-ux-designer` (override): must read `ui-system.md` and the PM's approved `flows.md` and `mockups/` first, and treat them as the agreed scope. Designs with existing components and tokens; lists any new component with its justification; covers loading, empty, error and accessibility states; outputs `ux-epic` screens and flows. If the design needs data or APIs the architecture doesn't provide, it sends the feature back to the Architect.

### 10.5 Senior Developer

`bmad-build` / `bmad-agent-dev` (override) with a "Senior Developer" persona:

- The plan's Code Map is filled from `feature-context.md` instead of fresh searching.
- **Baseline test run first:** runs the affected tests (and the full suite when affordable) *before* changing anything, and records pre-existing failures in the plan so they aren't blamed on, or hidden by, the feature.
- Follows the reuse ladder and records the rung for each change in Design Notes.
- Writes unit tests with the code (TDD for logic), using the shared fixtures, factories and mocks from `test-inventory.md` rather than new ones; updates affected tests only when behavior was intended to change. **Never weakens or deletes an assertion just to make a test pass.**
- **Doesn't commit, push, or open PRs** (D10). Changes stay in the working tree for review.
- Follows the user's house rules (section 8.3) for code style, libraries, structure and testing, and says so when a rule changes what it would otherwise do.

### 10.6 Senior Code Reviewer (new persona: `corps-agent-code-reviewer`)

A second senior developer who reviews everything the first one wrote. It runs `bmad-code-review` (thorough) with BMad's existing lenses plus four new ones:

- **Reuse & duplication:** did the diff create something the catalog or `graph_query.py similar` already offers?
- **Blast radius:** did any shared signature or behavior change? Are all callers still correct and tested?
- **Architecture conformance:** dependency rule, boundaries, `patterns.md`, the approved design.
- **UI conformance:** library components, tokens, accessibility, all states.

Plus a **test-quality** check: meaningful assertions, edge cases from the matrix, no over-mocking, no snapshot-only tests for logic.

Findings are triaged (BMad already does this) and go back to the Senior Developer. At most 3 fix rounds, then a person decides.

### 10.7 Tester (new persona: `corps-agent-tester`, built on `bmad-qa-generate-e2e-tests`)

1. **Traceability check:** every requirement ID in the spec has at least one test; every acceptance criterion maps to a test.
2. **Regression run:** `graph_query.py affected-tests` output, plus tests for every feature listed in `product-impact.md` (all severities), plus the full suite when the lane is L or the change touches a hotspot.
3. **Compare to baseline:** no new failures; pre-existing failures listed separately.
4. **Coverage delta:** changed lines meet the project's coverage target (or a default such as 80%); coverage of touched modules must not drop.
5. **Integration and e2e tests** for user-facing flows; accessibility checks for UI (e.g. axe) when the project supports them.
6. **Defect reports** go back to the Senior Developer with reproduction steps and the failing requirement ID.
7. **Test report** in `feature-<slug>/qa-report.md`.

### 10.8 Done and learn

1. **Ask before committing (D10).** The orchestrator shows a summary of every changed file, the QA result, and the proposed commit message(s) written to the user's conventions (Conventional Commits, ticket prefixes, sign-off, as the house rules say). It then asks: **commit, don't commit, or let me review first**. If the answer is commit, it asks separately about pushing and opening a PR. It never uses `--no-verify` or skips hooks. The default when nobody answers is to leave everything uncommitted.
2. A PR description generated from the spec, design, decisions and QA report, with requirement IDs, ready to use if the user opens a PR.
3. Docs updated as needed: API docs, changelog, ADRs, user-facing docs.
4. Incremental Graphify update; the new or changed feature recorded in `feature-map.md` with its links to other features; new reusable code added to `reuse-catalog.md`; new test helpers added to `test-inventory.md`.
5. Agent mistakes become `AGENTS.md` pitfalls through `bmad-project-context`, and only with the user's approval, because that file belongs to them.

## 11. Handoff contracts (D7)

Every feature gets a folder `{output_folder}/corps/features/<slug>/` holding the whole trail:

| Stage | Writes | Ready when |
|---|---|---|
| Intake | `intake/*.md`, `sources.md` | every source converted, ingested and reviewed |
| PM | `spec.md` (a `prd-epic` or `bug-report`), `product-impact.md`, `flows.md`, `mockups/`, `decisions.md`, `one-pager.md` | no blocking questions; every requirement cited and testable; high-severity impacts accepted by their owners or designed around; flows and mockups confirmed; bugs reproduced or marked not reproducible |
| Triage + Impact | `triage.md`, `feature-context.md` | lane chosen; blast radius and tests listed |
| Architect + Reviewer | `design.md`, ADRs, `arch-review.md` | reviewer approved |
| UX | `ux.md` (+ mockups) | every screen uses library components or justifies new ones |
| Approval | `approval.md` (approver, time, content hash) | explicit approval matching the current package |
| Dev | plan (`bmad-build`), uncommitted code and tests | verification commands pass; baseline compared; house rules followed |
| Code Review | `code-review.md` | no open high-severity findings |
| QA | `qa-report.md` | traceability complete; no new failures; coverage met |

A small `state.json` records the current stage, so a feature can **pause and resume across sessions**, run in its own git worktree in parallel with other features, and show progress.

**Human checkpoints:** the **spec approval before the architect is mandatory** (section 6.4); the commit decision is always the user's (D10). After architecture review and before code review are configurable checkpoints, on by default for lane L.

## 12. Making it best in its class

Beyond the pipeline above:

1. **End-to-end traceability report:** source quote → requirement → design decision → code → test, generated per feature. Very few tools offer this, and it builds trust in agent output.
2. **Metrics per feature:** tokens and cost per stage, review findings per round, defects found by QA, defects escaped after merge. These guide where to tighten prompts or change model tiers.
3. **Evals for every corps skill:** trigger tests plus behavior evals on sample projects with planted problems (a duplicate utility, a breaking signature change, a hard-coded color, a missing test), run on more than one model. This follows the repo's existing `bmad-eval` policy.
4. **Security built in:** a security lens on every lane-L feature; secret and dependency scanning, and license checks on new dependencies when the project has the tools.
5. **Safe delivery:** a feature-flag and rollout plan for user-facing changes; backward-compatible API and DB migrations with rollback steps.
6. **Tracker integration:** use BMad's existing Jira/Linear/GitHub ticket sync, so features can start from a ticket and write status back.
7. **Model tiering by stage**, configured, not hard-coded: smaller models for conversion, ingest review, test generation and lint-style lenses; the strongest model for PM consolidation, architecture and senior review.
8. **Graceful fallback everywhere:** no sub-agents → run roles one at a time; no Graphify → targeted search; no coverage tool → say so in the QA report.
9. **Portability:** works in Claude Code, Codex, Cursor and others, as BMad does.
10. **Fits into the user's existing setup:** reads every AI tool's rule files and the user's own skills, follows them, and asks rather than overriding (section 8.3). The user approves scope before design (6.4) and decides every commit (D10).

## 13. Token budget controls

| Cost source | Control |
|---|---|
| Large source files | Converted by scripts; each source ingested once into a cited note; the PM reads notes, not raw files |
| Understanding the codebase | Graph built once; local parsing; incremental after merge |
| Per-feature discovery | Graph scripts plus a ~3k-token `feature-context.md` shared by all stages |
| Standing context | Profile files ~1–2k tokens each, loaded only when relevant; standards loaded per section |
| Team size | Triage lanes S/M/L |
| Agent context bloat | Every stage starts without the conversation history and reads only the handoff files |
| Loops | Limits on review and fix rounds, then escalate to a person |
| Model cost | Tiering per stage; stable standards and profile placed first for prompt caching |

## 14. Repository changes

```
skills/corps/
  bmod-corps/                   module record, roster.toml ("feature-crew" group), help/
  corps-intake/                 file conversion scripts, privacy/redaction, sources index
  corps-pm-consolidate/         cross-source consolidation, source conflicts, product impact analysis, flows and mockups, bug reports, clarifying questions, spec
  corps-codebase-intel/         Graphify setup, query scripts, profile builder (feature map, reuse, UI, patterns, tests)
  corps-standards/              standards pack
  corps-impact-analyst/         feature-context.md, reuse ladder
  corps-agent-arch-reviewer/    independent architecture reviewer
  corps-agent-code-reviewer/    senior code reviewer + 4 lenses + test-quality check
  corps-agent-tester/           traceability, regression, baseline, coverage, QA report
  corps-build/                  build route: story tickets, one subagent per story, independent review, commit question
  corps-feature/                orchestrator: triage, stages, state.json, checkpoints
  corps-setup/                  one-time project onboarding: house rules, profile, graph, _bmad/custom overrides, git-ignore, refresh hook; remove
evals/corps/…                   trigger + behavior evals per skill
tests/corps/…                   pytest for every script
docs/corps/…                    user docs
```

BMad's skills are never copied here; they're dependencies (D3). A BMad checkout at `../BMAD-METHOD` (the `rohithkunchamwar/BMAD-METHOD` fork) is used only as a reference and for its toolsmith pre-pass.

## 15. Phases

| Phase | Deliverable | Done when |
|---|---|---|
| 0. Repository setup ✅ | Own repo `rohithkunchamwar/agent-corps` (public); README, MIT LICENSE + NOTICE crediting BMad, `AGENTS.md`, `pyproject.toml`, module record `bmod-corps` v0.1.0 | tests, ruff and toolsmith pre-pass pass |
| 1. Intake ✅ (built, not yet run with a live AI tool) | `corps-intake`: conversion of docx/pptx/eml/msg/vtt/pdf, privacy defaults, `bmad-ingest` wiring | A real transcript, Word doc, email and deck become cited notes |
| 2. Codebase intelligence + house rules ✅ (built; profile not yet checked on a real project) | Graphify setup, query scripts with tests, profile incl. `feature-map.md`, `test-inventory.md` and `house-rules.md` | Profile generated for one real project and checked by you; a project with planted Cursor, Copilot and `CLAUDE.md` rules (one conflicting) yields a correct `house-rules.md` with the conflict raised |
| 3. PM consolidation + product impact ✅ (built; not yet run with a live requester) | `corps-pm-consolidate`, product-mode impact analysis, in-flight work scan, flows and mockups, bug path, John override | Sample sources plus a planted conflict with an existing feature and an in-flight branch produce one spec, a `product-impact.md` that flags both, flows and wireframes, and one batch of questions; a sample bug is reproduced as a failing test |
| 4. Standards pack | Core sections + 1–2 stack packs | Architect cites sections; leanness check passes |
| 5. Impact, architecture, UX | Impact analyst, Architecture Reviewer, Winston and Sally overrides | Lane-L sample produces design + approved review |
| 6. Dev, review, test (build route ✅ in v0.4.0) | `corps-build` route and `corps-setup`'s first override (see `reuse-design-build-review-plan.md` 6.0); Senior Developer override, Code Reviewer + lenses, Tester | Catches planted duplicate, breaking change, UI-token violation and missing test |
| 7. Orchestrator | `corps-feature`: triage, handoff contracts, approval gate with hash, change control, commit ask, `state.json`, checkpoints, resume | One feature per lane runs end to end and resumes after a pause |
| 8. Learning loop + metrics | Post-merge updates, pitfalls, per-feature metrics | Catalog and test inventory grow after a merge; cost report produced |
| 9. Greenfield path | Profile-as-intended-standards | New project bootstraps and runs the same pipeline |
| 10. Evals + docs | `evals/corps/*`, `docs/corps/*`, help files | `bmad-eval` trigger and behavior evals pass on more than one model |
| 11. Distribution | `bmod-corps` record with `update_source`, `required_skills`, README install guide, tagged `v0.1.0`; `corps-setup remove`; plugin marketplace repo | Fresh project: option A install → `/bmad setup` → `/corps-setup` → `/corps-feature` works in Claude Code and one other tool; update from `v0.1.0` to `v0.1.1` is offered by `bmad setup` |

## 16. Installation and distribution

Agent Corps ships as a **BMad community module**, the distribution route BMad already supports (`docs/toolsmith/distribute-your-module.md`). Users install official BMad from its own repository and Agent Corps from ours, so they get BMad's updates directly, and our repository ships only `skills/corps/`.

### 16.1 Prerequisites

- An AI coding tool that supports skills (Claude Code, Codex, Cursor, Copilot CLI, Antigravity…)
- `uv`, Node.js 22+, npm and Git (the same as BMad)
- Graphify needs no manual install: `graph_build.py` declares it inline and `uv run` fetches it on first use. Where that fails (offline, an unsupported language), Agent Corps falls back to targeted search (D6).
- Conversion libraries (Word, PowerPoint, email) need no manual install: scripts declare them inline (PEP 723) and `uv run` fetches them on first use.

### 16.2 Install (option A: Skills CLI, works in every supported tool)

From the project folder:

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'
npx skills add rohithkunchamwar/agent-corps/skills/corps --skill '*'
```

The first two lines are official BMad. Our module's `bmod.toml` also lists them under `required_skills` with their official source, so `bmad setup` offers to install anything missing. Add `-g` to install for the user instead of per project.

Then, inside the AI tool:

```text
/bmad setup            # BMad runtime, plus the corps module's setup questions
/corps-setup           # house rules scan, project profile, Graphify graph, BMad overrides
```

`corps-setup` is the one-time project onboarding:
1. Scans house rules (section 8.3) and asks about any conflicts.
2. Builds the Graphify graph and the project profile (feature map, reuse catalog, UI system, patterns, test inventory, hotspots), then asks the user to confirm the feature map and owners.
3. Writes `_bmad/custom/*.toml` overrides so BMad's PM, Architect, UX and Builder follow Agent Corps' rules, without touching BMad's installed files.
4. Adds the git-ignore entries for raw intake files and personal rules.
5. Needs no post-merge hook: every run updates the graph incrementally and rechecks the profile's freshness.
6. Lists the user's own skills that overlap with Agent Corps stages and asks which to use.

Then start work:

```text
/corps-feature  "<describe the feature or bug, attach transcripts, docs, emails, slides>"
```

### 16.3 Install (option B: plugin marketplaces, no Node.js)

Phase 11 adds a marketplace repo, `rohithkunchamwar/agent-corps-plugins`, mirroring how `bmad-code-org/bmad-plugins` works:

```text
/plugin marketplace add rohithkunchamwar/agent-corps-plugins     # Claude Code
/plugin install agent-corps@agent-corps
```

The same repo carries manifests for Codex, Copilot CLI, Cursor and Antigravity. The plugin depends on BMad's `bmad-core-tools` and `bmad-method` plugins.

### 16.4 Option C (later, optional): one-command installer

An `npx agent-corps` npm package that runs option A plus setup in one step. This is only worth building once there are real users; it needs an npm package name of our own (not containing "bmad", per BMad's trademark rules).

### 16.5 Teams

- Commit `_bmad/` config, `_bmad/custom/` overrides and the shared profile files so the whole team uses the same setup; per-person and raw files stay git-ignored.
- Private fork or company use: `npx skills add` works with any Git URL the user can access, including private GitHub and GitLab repositories.

### 16.6 Updates and versions

- `bmad setup` checks our module's `update_source` (`github:rohithkunchamwar/agent-corps/skills/corps`) and offers updates when the `version` in `bmod-corps/bmod.toml` is higher.
- Releases are git tags (`v0.1.0`, …). Users can pin one: `npx skills add rohithkunchamwar/agent-corps/skills/corps#v0.1.0 --skill '*'`.
- Renamed or removed skills are tracked in `retired.toml`; changes to user files ship as `migration-<n>.toml`, both standard BMad mechanisms.
- `bmad status` shows installed versions of BMad and Agent Corps.

### 16.7 Uninstall

Remove the skills with the Skills CLI (or the plugin manager), then delete `_bmad/custom/` overrides written by `corps-setup` and `{output_folder}/corps/`. `corps-setup` records every file it wrote, so a `/corps-setup remove` command can undo it cleanly.

## 17. Risks and open questions

1. **Feature map accuracy:** feature boundaries aren't always visible in code. The generated `feature-map.md` must be confirmed by a person once, then kept current after each merge.
2. **Graph accuracy:** dynamic dispatch, DI and reflection are hard to parse. The analyst marks low-confidence edges; D6 fallback.
3. **Conversion fidelity:** complex slides, scanned PDFs and embedded images may lose meaning. Mitigation: keep the raw linked, describe images, list low-confidence parts under `Unclear in the source`.
4. **BMad drift:** BMad moves fast and its override keys or skill names can change. Mitigation: D3, pin a minimum BMad version in `required_skills`, and re-run the corps evals on each BMad release.
5. **Decisions needed from you:**
   - Which tech stacks to cover first?
   - Default coverage target, and whether a coverage drop blocks a feature or only warns.
   - Which human checkpoints are on by default.
   - Where raw intake files live (git-ignored folder by default) and whether redaction is on by default.
   - Who owns each feature in `feature-map.md` (needed so impact questions reach the right person).
   - Whether `house-rules.md` lives in the repo (shared with the team) or stays local; it can include rules from the user's personal global files.
