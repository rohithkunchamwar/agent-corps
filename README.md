# Agent Corps

Agent Corps is a feature crew of AI agents that any project can call on. For each feature or bug it takes whatever the requester provides (typed notes, meeting transcripts, Word documents, emails, slides), turns it into one agreed specification, and moves it through product management, architecture, UX, development, code review and testing. Each step has a defined handoff, and nothing goes to the architect until you approve the specification.

It maps the codebase once instead of re-reading it for every feature, reuses what already exists, and follows your project's own rules (`CLAUDE.md`, `AGENTS.md`, Copilot, Cursor and other AI tools' instructions) before any outside standard. It never commits, pushes or opens a pull request without asking.

Agent Corps is a community module built on [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD). It is not an official BMad product. BMad and BMad Method are trademarks of BMad Code, LLC.

> **Status: early development (v0.1.0).** The first stage, **feature intake** (`corps-intake`), is available now. The rest of the crew is being built in phases; see [Roadmap](#roadmap). The full design is in [plans/agent-corps-plan.md](plans/agent-corps-plan.md).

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

  subgraph INTEL["2 · Project intelligence (planned): built once, updated after each merge"]
    G["Code knowledge graph<br/>(Graphify)"]
    P["Project profile<br/>feature map · reuse catalog · UI system<br/>patterns · test inventory · hotspots"]
    HR["House rules<br/>CLAUDE.md · AGENTS.md · Copilot · Cursor<br/>Antigravity · your own skills"]
    G --> P
  end

  subgraph PIPE["3 · Feature pipeline (planned)"]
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
  class G,P,HR,PM,AP,T,A,AR,UX,DEV,REV,QA,CM planned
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
| `corps-intake` | Turns everything you have about a feature or bug into cited notes for the Product Manager. Converts Word (`.docx`, comments and tracked changes included), PowerPoint (`.pptx`, speaker notes included), PDF, Excel/CSV, HTML, email (`.eml` and Outlook `.msg`, attachments included), Teams/Zoom transcripts (`.vtt`, `.srt`), images, plain text and links. Scans for secrets and personal data first. |

After intake, the next step is BMad's Product Manager (`bmad-agent-pm`). Agent Corps' own PM stage replaces it in Phase 3.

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

> The repository is currently private. Until it's public, this step works only for accounts that have access to it, with Git signed in to GitHub. To pin a release, add a tag, e.g. `rohithkunchamwar/agent-corps/skills/corps#v0.1.0`.

**3. Set up your project.** Open your AI tool in the project folder and run:

```text
/bmad setup
```

This creates BMad's runtime folder `_bmad/` (configuration and helper scripts) and registers both BMad and Agent Corps. Accept the proposed defaults or change them. In Claude Code, if you installed BMad as a plugin, the command is `/bmad-core-tools:bmad setup`.

**4. Check it worked:**

```text
/bmad status
```

You should see `core-tools`, `method` and `corps` (0.1.0) listed. Restart your AI tool if the new skills don't appear.

## Use it: feature intake

Start intake by naming the skill and giving it the material: file paths, folders, pasted text or links.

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

## What gets created in your project

```text
your-project/
├── _bmad/                              # BMad runtime (created by /bmad setup)
│   └── custom/                         # your overrides, e.g. corps-intake.toml
└── _bmad-output/                       # BMad's output folder (configurable)
    └── corps/
        └── features/
            └── saved-carts/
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
| `_bmad/custom/corps-intake.toml` | Team: commit it so everyone shares it |
| `_bmad/custom/corps-intake.user.toml` | Personal: keep it out of git |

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
- **Runs locally.** File conversion and scanning run as local scripts. Content only goes to the AI model your tool already uses.
- **No commits without asking.** Agent Corps never commits, pushes or opens pull requests on its own.
- **Security scanners may flag the skills.** The Skills CLI shows risk ratings during install. Like BMad, Agent Corps runs Python scripts with `uv` and reads text written by others (transcripts, emails), which scanners flag on purpose. Skills run with your AI tool's permissions; review them if in doubt.

## Using it with a team

- Install the same skills for everyone, ideally pinned to the same tag.
- Commit `_bmad/` configuration and `_bmad/custom/*.toml` (team overrides) so teammates inherit them on `git pull`. Keep `*.user.toml` files personal.
- Commit the `notes/` and `sources.md` of each feature; never commit `intake/sources/`.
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
| `corps-intake` doesn't appear in my AI tool | Restart the tool. Check `/bmad status`. Make sure Agent Corps was installed into the same tool and scope (project or `-g`) as BMad. |
| "BMad is not set up here" | Run `/bmad setup` in the project folder. |
| `uv: command not found` | Install uv: <https://docs.astral.sh/uv/getting-started/installation/> |
| A source is listed as failed | The type isn't supported (e.g. `.zip`, `.doc`, `.ppt`). Save it as `.docx`, `.pptx`, `.pdf` or text and run intake again with the same slug. |
| Conversion is slow the first time | `uv` is downloading the converter libraries once. Later runs reuse them. |
| A scanned PDF converts to little or no text | Text extraction doesn't do OCR. Provide a text version or paste the content. |
| Install fails with "repository not found" | The repo is private: ask for access and make sure Git is signed in to GitHub. |

## Roadmap

| Phase | What | Status |
|---|---|---|
| 0 | Repository and module setup | ✅ Done |
| 1 | Feature intake (`corps-intake`) | ✅ Built; live testing in progress |
| 2 | Project intelligence: code graph, project profile (feature map, reuse catalog, UI system, patterns, test inventory), house rules from all your AI tools | Planned |
| 3 | Product Manager: consolidate sources, impact on other features, flows and mockups, bug path, clarifying questions, approval gate | Planned |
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
