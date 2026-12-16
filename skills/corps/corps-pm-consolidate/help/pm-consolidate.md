---
title: "Product package and approval with corps-pm-consolidate"
when: "Spec, product impact, flows, mockups, questions, approval"
tags: [corps, pm, spec, impact, flows, mockups, bug, approval]
related: [corps-intake/intake, corps-codebase-intel/codebase-intel, corps-build/build]
---

# Product package and approval with corps-pm-consolidate

`corps-pm-consolidate` is the Product Manager stage of Agent Corps. It reads a feature's request and the project profile, and produces a package you approve before any design starts.

## It asks first

Before it reads any code or starts anything else, it asks whether this is a feature or a bug, and for its details:

- for a feature: the behavior you want, who it serves, and the reason;
- for a bug: what went wrong, the result you expected, and the steps that trigger it;
- for both: any documents, transcripts, emails, slides, screenshots, logs, a folder or links about it.

Intake (`corps-intake`) runs only on material you hand over; it never runs by itself or goes looking for files. If you just describe it in chat, your words are saved as `request.md` and used as they are.

## What it produces

Everything lands in `<features_folder>/<slug>/pm/`:

- `product-impact.md`: what else in the product this changes (business rules, shared data, screens, permissions, APIs, notifications, reports, existing users' data, flags, compliance, operations, release), each finding with its evidence and severity, plus other features, branches and pull requests working on the same code.
- `flows.md`: Mermaid user flows, before-and-after flows for changes to existing features, sequence and state diagrams where they help.
- `mockups/`: low-fidelity HTML wireframes of the key screens, using your component library's names, for UI work.
- `decisions.md`: every question, asked in one batch, with why it matters, the options, a recommendation, whether it blocks, who should answer, and the answer once given.
- `spec.md`: the spec, written with BMad's `prd-epic` template for a feature or the `bug-report` template for a bug, with requirement IDs and acceptance criteria.
- `one-pager.md`: a one-page plain-language summary to approve or forward.
- `approval-request.md` and `approval.md`: the frozen package's fingerprint and your answer to each round.

## How approval works

When nothing blocks (no open blocking question, every high-severity impact decided, flows confirmed, mockups present for UI work, a bug's reproduction recorded), the package is frozen under a hash and shown to you. You approve, ask for changes, park or reject it. Only an explicit approval of that exact package counts, and the gate cannot be switched off. If the package changes after approval, it needs approving again.

## Bugs

A bug gets a bug report instead of a spec: steps to reproduce, expected versus actual behavior with the expectation cited, whether it is a regression, severity and priority, other features that may share it, a root-cause hypothesis, and a reproduction, usually a new failing test that the fix must make pass. A "bug" whose expected behavior nothing backs is treated as a feature request.

## Settings

Change these through `bmad-customize`:

- `workflow.features_folder`: must match `corps-intake`'s.
- `workflow.profile_folder`: must match `corps-codebase-intel`'s.

## What comes next

Once you approve, the Architect (`bmad-agent-architect`) designs from the package and writes to the feature's `architecture/` folder. When that design is final, `corps-build` turns the spec's stories into tickets and builds and reviews each one in its own subagent, asking you before anything is committed.
