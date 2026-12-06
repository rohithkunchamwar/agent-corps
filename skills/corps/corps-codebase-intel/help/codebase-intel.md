---
title: "Project profile and house rules with corps-codebase-intel"
when: "Project profile, code graph, house rules, reuse"
tags: [corps, profile, graph, graphify, house-rules, reuse, tests]
related: [corps-intake/intake]
---

# Project profile and house rules with corps-codebase-intel

`corps-codebase-intel` studies a project once so that later stages don't have to. The Product Manager, Architect, Developers, Reviewer and Tester read a small profile, cited to file and line, instead of re-reading the code for every feature.

## What it produces

Everything lands in the profile folder (default `{output_folder}/corps/profile/`):

- `house-rules.md`: the decisions the team already made, gathered from `CLAUDE.md`, `AGENTS.md`, Copilot instructions, Cursor rules, Antigravity and Gemini rules, Windsurf, Cline, Junie and Kiro rules, their own skills and agents, and the configs that enforce rules (linters, formatters, commit rules, CI, CODEOWNERS). Each rule cites its source. These rules beat Agent Corps' own defaults.
- `house-rules.personal.md`: rules from your personal global files such as `~/.claude/CLAUDE.md`. It is git-ignored and stays on your machine.
- `feature-map.md`: the existing features, their entry points, data and links to each other, used by the PM to spot conflicts. It stays a draft until you confirm it.
- `reuse-catalog.md`, `ui-system.md` (when there is a UI), `patterns.md`, `test-inventory.md` and `hotspots.md`: what to reuse and extend, how the UI and code are built, what tests exist, and where changes are risky.

The code graph itself is built by Graphify into `graphify-out/` at the project root. It is parsed locally: no API key is needed and no code leaves your machine.

## What it asks you

- When two of your own rule files disagree (for example Jest in one, Vitest in another), which one wins. Your answer is recorded; your files are never edited.
- When one of your own skills overlaps an Agent Corps stage (say, your own code-review skill), whether to use yours, Agent Corps', or both.
- Whether to add `graphify-out/` to `.gitignore`, and whether to run the test suite for coverage.

## Keeping it current

Run it again any time: it rebuilds the graph incrementally, checks which profile claims cite files that changed since the profile's commit, and which rule files changed since the house rules were written, and updates only those.

## Asking about the code

Ask "who calls `formatPrice`", "is there already a date helper", or "which tests cover `src/cart/`" and it answers from the graph, including tests that reach the code indirectly and code no test reaches.

## Settings

Change these through `bmad-customize`:

- `workflow.profile_folder`: where the profile lives.
- `workflow.code_root`: the folder Graphify maps, such as one app in a monorepo.
- `workflow.test_patterns`: extra globs marking test files.
- `workflow.house_rules_extra`: extra files holding team rules, such as `docs/adr/*.md`.
