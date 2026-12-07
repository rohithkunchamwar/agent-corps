# Agent Corps

Agent Corps is a feature crew of AI agents that any project can call on. For each feature or bug it takes whatever the requester provides (typed notes, meeting transcripts, Word documents, emails, slides), turns it into one agreed specification, and moves it through product management, architecture, UX, development, code review and testing. Each step has a defined handoff, and nothing goes to the architect until you approve the specification.

It maps the codebase once instead of re-reading it for every feature, reuses what already exists, and follows your project's own rules (`CLAUDE.md`, `AGENTS.md`, Copilot, Cursor and other AI tools' instructions) before any outside standard. It never commits, pushes or opens a pull request without asking.

Agent Corps is a community module built on [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD). It is not an official BMad product. BMad and BMad Method are trademarks of BMad Code, LLC.

> **Status: early development (v0.3.0).** **Project intelligence** (`corps-codebase-intel`), **feature intake** (`corps-intake`) and the **Product Manager** stage (`corps-pm-consolidate`) are available now. The rest of the crew is being built in phases; see [Roadmap](#roadmap). The full design is in [plans/agent-corps-plan.md](plans/agent-corps-plan.md).

## Contents

- [How it works](#how-it-works)
- [What's available today](#whats-available-today)
- [Requirements](#requirements)
- [Install](#install)
- [Use it: feature intake](#use-it-feature-intake)
- [What gets created in your project](#what-gets-created-in-your-project)
- [Configuration](#configuration)
- [Privacy and safety](#privacy-and-safety)
- [Using it with a team](#using-it-with-a-team)
- [Update and uninstall](#update-and-uninstall)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Develop Agent Corps](#develop-agent-corps)
- [License](#license)

## How it works

### Architecture

Three layers work together:
- **Intake** turns raw material into cited notes.
- **Project intelligence** is built once per project and kept current.
- **The feature pipeline** runs once per feature, with each stage handing a file to the next.

Solid boxes are available now. Dashed boxes are planned.

```mermaid
flowchart TB
  subgraph IN["1 · Intake (available)"]
    SRC["Typed notes · transcripts · Word · email · slides · PDF · spreadsheets"]
    CONV["Convert to text<br/>keeps slide numbers, timestamps, email headers"]
    SCAN["Secret and personal-data scan<br/>asks before redacting"]
    ING["bmad-ingest<br/>one cited note per source"]
    SRC --> CONV --> SCAN --> ING
  end

  subgraph INTEL["2 · Project intelligence (available): built once, updated incrementally"]
    G["Code knowledge graph<br/>(Graphify, parsed locally)"]
    Q["Graph queries<br/>callers · implementations · affected tests<br/>similar names · hotspots"]
    P["Project profile<br/>feature map · reuse catalog · UI system<br/>patterns · test inventory · hotspots"]
    HR["House rules<br/>CLAUDE.md · AGENTS.md · Copilot · Cursor<br/>Antigravity · your own skills · linters and CI"]
    G --> Q --> P
  end

  subgraph PIPE["3 · Feature pipeline (PM and approval available; the rest planned)"]
    PM["Product Manager<br/>consolidate · conflicts with other features<br/>flows + mockups · clarifying questions"]
    AP{"Your approval"}
    T["Triage<br/>small · UI · cross-cutting"]
    A["Architect"]
    AR["Architecture reviewer"]
    UX["UX/UI designer<br/>when needed"]
    DEV["Senior developer"]
    REV["Senior code reviewer"]
    QA["Tester"]
    CM{"Commit?<br/>you decide"}
    PM --> AP --> T --> A --> AR --> UX --> DEV --> REV --> QA --> CM
    AP -. changes requested .-> PM
    REV -. fixes .-> DEV
    QA -. defects .-> DEV
  end

  ING --> PM
  P --> PM
  P --> A
  P --> DEV
  HR --> PM
  HR --> DEV
  HR --> REV
  CM -. after merge .-> G

  classDef planned stroke-dasharray: 5 5
  class T,A,AR,UX,DEV,REV,QA,CM planned
```

### Design principles

- **Understand once, slice per feature.** The codebase is mapped once into a graph and a short project profile. Each feature gets a small context pack instead of a fresh read of the repository, which keeps token cost under control.
- **Size the crew to the work.** A small bug fix doesn't get a product manager and two architects.
- **Your decisions come first.** Your written rules win over the project's existing patterns, which win over Agent Corps' standards, which win over general practice.
- **Everything is cited.** Each requirement traces back to the transcript line, slide or email it came from.
- **You stay in control.** You must approve before any design starts. Nothing is committed without asking.
- **Built on BMad, not a copy of it.** Agent Corps installs BMad Method as a dependency and changes BMad's agents only through BMad's own customization files, so you keep getting BMad's updates.

## What's available today

| Skill | What it does |
|---|---|
| `corps-codebase-intel` | Studies your project once so later stages don't re-read it. Builds a code graph locally with [Graphify](https://github.com/safishamsi/graphify) (no API key, code never leaves your machine), then writes a short project profile cited to file and line: existing features and how they connect, reusable code and how to extend it, UI system, patterns, test inventory and risky hotspots. Gathers the rules you already wrote for any AI tool (`CLAUDE.md`, `AGENTS.md`, Copilot, Cursor, Antigravity/Gemini, Windsurf, Cline, Junie, Kiro), your own skills and agents, and what your linters, commit rules and CI enforce, and asks you when two of them disagree. Answers "who calls this?", "is there already something like this?" and "which tests cover this?" from the graph. |
| `corps-pm-consolidate` | The Product Manager. Reads the intake notes and the project profile, raises conflicts between sources, checks what else in the product the feature affects (business rules, shared data, screens, permissions, APIs, notifications, reports, existing data, other unfinished features, branches and pull requests on the same code), draws flows and low-fidelity mockups, asks all its questions in one batch, writes the spec with BMad's epic template (or a bug report for bugs, with a reproduction), and stops for your approval. |
| `corps-intake` | Turns everything you have about a feature or bug into cited notes for the Product Manager. Converts Word (`.docx`, comments and tracked changes included), PowerPoint (`.pptx`, speaker notes included), PDF, Excel/CSV, HTML, email (`.eml` and Outlook `.msg`, attachments included), Teams/Zoom transcripts (`.vtt`, `.srt`), images, plain text and links. Scans for secrets and personal data first. |

Run `corps-codebase-intel` once per project before the first feature, then again whenever you like: it only redoes what changed. Each feature then starts with `corps-pm-consolidate`, which asks for the details first and runs `corps-intake` only on material you hand over. After your approval, the next step is BMad's Architect (`bmad-agent-architect`) until Agent Corps' own architecture stage arrives in Phase 5.

### How intake works

```mermaid
flowchart LR
  U["You: request + files"] --> F["Feature folder<br/>features/SLUG/intake"]
  F --> C["convert_sources.py<br/>one Markdown file per source"]
  C --> R{"redact_scan.py<br/>findings?"}
  R -- "ask (default)" --> Q["You choose which<br/>files to redact"]
  R -- none --> I
  Q --> I["bmad-ingest<br/>cited note per source"]
  I --> X["sources_index.py<br/>sources.md"]
  X --> PM["Hand off to the<br/>Product Manager"]
```

## Requirements

| Requirement | Why |
|---|---|
| An AI coding tool that supports skills: Claude Code, OpenAI Codex, Cursor, GitHub Copilot CLI, Google Antigravity, and others | Runs the agents |
| [uv](https://docs.astral.sh/uv/) | Runs the bundled Python scripts. Each script declares its own libraries, and `uv` fetches them automatically the first time (internet needed once). |
| Node.js 22+ and npm | Runs the Skills CLI (`npx skills`) that installs skills |
| Git | Used by the installer and by BMad |
| Python 3.11+ | `uv` can install it for you if missing |

Check them with:

```bash
uv --version && node --version && git --version
```

## Install

Agent Corps installs on top of BMad Method. Run these from your **project folder**. Add `-g` to any `npx skills add` command to install for your user account instead of a single project; keep the same choice for all three.

**1. Install BMad Method (core tools and the Method module):**

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
```

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*'
```

If you already use BMad v7, skip this step.

**2. Install Agent Corps:**

```bash
npx skills add rohithkunchamwar/agent-corps/skills/corps --skill '*'
```

The Skills CLI asks which AI tool(s) to install into. Pick the one(s) you use.

> To pin a release, add a tag, e.g. `rohithkunchamwar/agent-corps/skills/corps#v0.3.0`.

**3. Set up your project.** Open your AI tool in the project folder and run:

```text
/bmad setup
```

This creates BMad's runtime folder `_bmad/` (configuration and helper scripts) and registers both BMad and Agent Corps. Accept the proposed defaults or change them. In Claude Code, if you installed BMad as a plugin, the command is `/bmad-core-tools:bmad setup`.

**4. Check it worked:**

```text
/bmad status
```

You should see `core-tools`, `method` and `corps` (0.3.0) listed. Restart your AI tool if the new skills don't appear.

## Use it: map your project

Run this once in each project, before the first feature:

```text
/corps-codebase-intel
```

Or ask in plain words, e.g. *"map this codebase"* or *"what house rules does this project have?"*

What happens:
1. It builds the code graph with Graphify into `graphify-out/` (a few seconds for about a thousand files) and asks whether to add that folder to `.gitignore`.
2. It finds every rule file and skill you already have and writes `house-rules.md`, each rule cited to its source. When two of your files disagree (say, Jest in one and Vitest in another), it asks which wins. When one of your own skills overlaps an Agent Corps stage, it asks whether to use yours, Agent Corps', or both. It never edits your files.
3. It writes the project profile from the graph and a few representative files, and asks you to confirm the feature map.

Run it again later and it refreshes only what changed: profile claims whose cited files changed since the profile's commit, and rule files that changed since the house rules were written.

You can also ask it about the code at any time:

```text
/corps-codebase-intel who calls formatPrice?
/corps-codebase-intel is there already a helper for parsing dates?
/corps-codebase-intel which tests cover src/cart/ ?
```

```mermaid
flowchart LR
  C["Your code"] --> B["graph_build.py<br/>Graphify, incremental"]
  B --> Q["graph_query.py<br/>stats · communities · hotspots"]
  R["Your rule files<br/>and skills"] --> H["house_rules_scan.py"]
  H --> HR["house-rules.md<br/>+ conflicts asked"]
  Q --> PR["Profile files"]
  HR --> PR
  PR --> S["profile_status.py<br/>stamped with the commit"]
```

## Use it: feature intake

Usually the Product Manager stage starts intake for you once you hand it material. You can also start intake yourself by naming the skill and giving it the material: file paths, folders, pasted text or links. It works only on what you give it; with nothing given, it asks.

```text
/corps-intake saved-carts: here are the kickoff transcript, the requirements doc and the client email
  ./inputs/kickoff.vtt ./inputs/requirements.docx ./inputs/client-request.eml
```

You can also just ask in plain words, e.g. *"start intake for this feature"* or *"take in this bug report and its logs"*.

What happens:
1. It proposes a short name (slug) for the feature, such as `saved-carts`, unless you give one.
2. It converts every source to Markdown. Anything it can't read is listed with the reason, so you can supply another format.
3. It shows any secrets or personal data it found, with values masked, and asks which files to redact.
4. It creates one cited note per source using BMad's `bmad-ingest`.
5. It writes an index of all sources, tells you how many points were unclear in the sources (the PM will ask about those), and offers to hand over to the Product Manager.

Run it again with the same slug to add more sources to the same feature later.

## Use it: the Product Manager

Run:

```text
/corps-pm-consolidate saved-carts
```

Before it reads any code or starts anything, it asks whether this is a feature or a bug and for its details (for a feature: what it should do, for whom and why; for a bug: what happened, what you expected and how to make it happen), and whether you have documents, transcripts, emails, slides, screenshots, logs, a folder or links about it. If you hand some over, it runs intake on exactly those; if you only describe it in chat, it saves your words as `request.md` and works from them. Intake never runs by itself.

Or ask: *"write the spec for this feature"*, *"what does this feature affect?"*, *"triage this bug report"*.

What happens:
1. It reads every intake note and lists where the sources disagree (say, the email says VIP customers only and the call says everyone), with both citations.
2. It checks the feature map and the code graph: does something already do part of this? Which features share the rules, data, screens or APIs it touches? Is someone else's branch or pull request changing the same code right now? Each finding goes into `product-impact.md` with its evidence, severity and owner.
3. It draws the flows (Mermaid) and, for screen changes, low-fidelity HTML wireframes named after your real components.
4. It asks all its questions at once, each with why it matters, the options, its recommendation, whether it blocks, and who should answer (you, or the owner of an affected feature).
5. It writes the spec with BMad's epic template, and a one-page summary.
6. When nothing blocks, it freezes the package under a fingerprint and asks you to approve, request changes, park or reject it. Only an explicit approval of that exact version counts; if the package changes afterwards, it needs approving again.

For a bug it writes a bug report instead: steps, expected versus actual (the expectation cited), whether it's a regression, other features that may share it, a likely cause, and a reproduction, usually a new failing test the fix must make pass. A "bug" whose expected behavior nothing backs is treated as a feature request.

```mermaid
flowchart LR
  N["Intake notes"] --> C["Consolidate<br/>source conflicts"]
  PR["Project profile<br/>+ code graph"] --> I
  C --> I["product-impact.md<br/>+ inflight_scan.py"]
  I --> F["flows.md<br/>mockups/"]
  F --> Q["decisions.md<br/>one batch of questions"]
  Q --> S["spec.md<br/>bmad-facilitate"]
  S --> G{"pm_gate.py ready"}
  G -- blockers --> Q
  G -- ready --> A{"Your approval<br/>hash-checked"}
  A -- changes --> Q
  A -- approved --> AR["Architect"]
```

## What gets created in your project

```text
your-project/
├── _bmad/                              # BMad runtime (created by /bmad setup)
│   └── custom/                         # your overrides, e.g. corps-intake.toml
├── graphify-out/                       # code graph (rebuildable cache; usually git-ignored)
└── _bmad-output/                       # BMad's output folder (configurable)
    └── corps/
        ├── profile/                    # project profile, safe to commit
        │   ├── house-rules.md          # your rules, each cited to its source
        │   ├── house-rules.personal.md # from your personal global files: NOT committed
        │   ├── feature-map.md
        │   ├── reuse-catalog.md
        │   ├── ui-system.md            # only when the project has a UI
        │   ├── patterns.md
        │   ├── test-inventory.md
        │   └── hotspots.md
        └── features/
            └── saved-carts/
                ├── pm/                 # the product package, safe to commit
                │   ├── product-impact.md
                │   ├── flows.md
                │   ├── mockups/        # HTML wireframes, for UI work
                │   ├── decisions.md
                │   ├── spec.md
                │   ├── one-pager.md
                │   ├── approval-request.md
                │   └── approval.md
                └── intake/
                    ├── sources/        # NOT committed (has its own .gitignore)
                    │   ├── originals/  # copies of files from outside the project, pasted text
                    │   ├── kickoff.md  # one converted file per source
                    │   └── client-request.attachments/
                    ├── notes/          # cited notes, safe to commit
                    │   └── kickoff.md
                    └── sources.md      # index of all sources and notes
```

Files already inside your project are converted where they are; only outside files are copied into `originals/`.

## Configuration

Change settings by asking the `bmad-customize` skill (e.g. *"customize corps-intake: set redaction to apply"*), or by editing an override file yourself:

| File | Scope |
|---|---|
| `_bmad/custom/<skill>.toml` | Team: commit it so everyone shares it |
| `_bmad/custom/<skill>.user.toml` | Personal: keep it out of git |

**`corps-codebase-intel`**

| Setting | Default | Options |
|---|---|---|
| `workflow.profile_folder` | `{output_folder}/corps/profile` | any folder path |
| `workflow.code_root` | `{project-root}` | the folder to map, e.g. one app in a monorepo |
| `workflow.test_patterns` | `[]` | extra globs marking test files, e.g. `"qa/**"` |
| `workflow.house_rules_extra` | `[]` | extra files holding team rules, e.g. `"docs/adr/*.md"` |

**`corps-pm-consolidate`**

| Setting | Default | Options |
|---|---|---|
| `workflow.features_folder` | `{output_folder}/corps/features` | must match `corps-intake`'s |
| `workflow.profile_folder` | `{output_folder}/corps/profile` | must match `corps-codebase-intel`'s |

To let BMad's PM (John) offer this stage from his menu, ask `bmad-customize` to add a menu item to `bmad-agent-pm` that runs the `corps-pm-consolidate` skill.

**`corps-intake`**

| Setting | Default | Options |
|---|---|---|
| `workflow.features_folder` | `{output_folder}/corps/features` | any folder path |
| `workflow.redaction` | `ask` | `ask`: show findings and let you choose<br>`apply`: redact everything found<br>`off`: no scan |
| `workflow.persistent_facts` | `[]` | facts or `file:` paths the skill should always know |
| `workflow.activation_steps_prepend` / `_append` | `[]` | extra steps to run before or after setup |
| `workflow.on_complete` | `""` | an instruction to run when intake finishes |

Example `_bmad/custom/corps-intake.toml`:

```toml
[workflow]
redaction = "apply"
features_folder = "{output_folder}/features"
```

Never edit the `customize.toml` inside the installed skill; updates overwrite it.

## Privacy and safety

- **Raw sources stay out of git.** Converted sources and copied originals go into `intake/sources/`, which has its own `.gitignore` (`*`). Only the cited notes and the index are meant to be committed.
- **Secret and personal-data scan.** Before any note is written, Agent Corps scans for email addresses, phone numbers, credit card numbers (Luhn-checked), AWS keys, API tokens, JWTs and private keys. Findings are shown masked (e.g. `AK***`); full values are never printed. With the default `ask`, you choose which files to redact. When nobody is there to answer (headless runs), it redacts.
- **Runs locally.** File conversion, scanning, the code graph and the rule scan run as local scripts; Graphify parses code with tree-sitter and needs no API key. Content only goes to the AI model your tool already uses.
- **Your personal rules stay personal.** Rules from your global files (such as `~/.claude/CLAUDE.md`) go into `house-rules.personal.md`, which is git-ignored, unless you choose to share them.
- **Nothing is designed without your approval.** The approval step can't be switched off, and approval is tied to the exact version you saw.
- **No commits without asking.** Agent Corps never commits, pushes or opens pull requests on its own.
- **Security scanners may flag the skills.** The Skills CLI shows risk ratings during install. Like BMad, Agent Corps runs Python scripts with `uv` and reads text written by others (transcripts, emails), which scanners flag on purpose. Skills run with your AI tool's permissions; review them if in doubt.

## Using it with a team

- Install the same skills for everyone, ideally pinned to the same tag.
- Commit `_bmad/` configuration and `_bmad/custom/*.toml` (team overrides) so teammates inherit them on `git pull`. Keep `*.user.toml` files personal.
- Commit the `notes/` and `sources.md` of each feature; never commit `intake/sources/`.
- Commit the shared profile (`_bmad-output/corps/profile/`) so everyone works from the same map; `house-rules.personal.md` is ignored automatically.
- Private repositories work: `npx skills add` accepts any Git URL your Git credentials can reach.

## Update and uninstall

**Update.** Run `/bmad setup` again. It checks installed versions against their sources and offers updates for BMad and Agent Corps. Or update from the terminal:

```bash
npx skills update
```

Then run `/bmad setup` again so `_bmad/` stays in sync. Pinned installs stay on their tag.

**Uninstall.** Ask the BMad agent: *"Remove the corps module"*. It previews what it will delete and waits for your confirmation. Your files in `_bmad/custom/` and your feature folders are kept; delete `_bmad-output/corps/` yourself if you no longer need them.

## Troubleshooting

| Problem | Fix |
|---|---|
| The code graph fails to build | The first run downloads Graphify through `uv`; check your network. Languages Graphify can't parse are skipped, and the profile says what was built without the graph. |
| `corps-intake` doesn't appear in my AI tool | Restart the tool. Check `/bmad status`. Make sure Agent Corps was installed into the same tool and scope (project or `-g`) as BMad. |
| "BMad is not set up here" | Run `/bmad setup` in the project folder. |
| `uv: command not found` | Install uv: <https://docs.astral.sh/uv/getting-started/installation/> |
| A source is listed as failed | The type isn't supported (e.g. `.zip`, `.doc`, `.ppt`). Save it as `.docx`, `.pptx`, `.pdf` or text and run intake again with the same slug. |
| Conversion is slow the first time | `uv` is downloading the converter libraries once. Later runs reuse them. |
| A scanned PDF converts to little or no text | Text extraction doesn't do OCR. Provide a text version or paste the content. |
| Install fails with "repository not found" | Check the path is exactly `rohithkunchamwar/agent-corps/skills/corps`, and that you can reach github.com from your network. |

## Roadmap

| Phase | What | Status |
|---|---|---|
| 0 | Repository and module setup | ✅ Done |
| 1 | Feature intake (`corps-intake`) | ✅ Built; live testing in progress |
| 2 | Project intelligence (`corps-codebase-intel`): code graph, project profile (feature map, reuse catalog, UI system, patterns, test inventory, hotspots), house rules from all your AI tools | ✅ Built; live testing in progress |
| 3 | Product Manager (`corps-pm-consolidate`): consolidate sources, impact on other features, in-flight work, flows and mockups, bug path, clarifying questions, approval gate | ✅ Built; live testing in progress |
| 4 | Standards pack: architecture, code, testing, security, UI, per-stack | Planned |
| 5 | Impact and reuse analysis, architect + independent architecture reviewer, UX | Planned |
| 6 | Senior developer, senior code reviewer, tester (baseline, regression, coverage) | Planned |
| 7 | Orchestrator: one command per feature, triage, resumable state, commit question | Planned |
| 8–11 | Learning loop and metrics, new-project path, evals and docs, plugin marketplaces | Planned |

Details for every phase are in [plans/agent-corps-plan.md](plans/agent-corps-plan.md).

## Develop Agent Corps

```bash
git clone https://github.com/rohithkunchamwar/agent-corps.git
cd agent-corps
uv sync
uv run --frozen python -B -m pytest
```

Repository rules, layout and the full set of checks are in [AGENTS.md](AGENTS.md). To try your local copy in a test project:

```bash
npx skills add /path/to/agent-corps/skills/corps --skill '*'
```

## License

[MIT](LICENSE). Includes material from BMad Method, used under the MIT License; see [NOTICE](NOTICE).
