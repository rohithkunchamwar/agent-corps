---
title: "Building an approved feature with corps-build"
when: "Approved package and final architecture to tickets, code and review"
tags: [corps, build, tickets, stories, subagents, review, commit]
related: [corps-pm-consolidate/pm-consolidate, corps-setup/setup]
---

# Building an approved feature with corps-build

`corps-build` takes a feature whose product package you approved and whose architecture is final, and builds it story by story. It writes no code itself: it hands each story to a fresh builder, has a separate reviewer check the change, and asks you before anything is committed.

## Before it starts

It checks, in order: the package is approved and unchanged since (`corps-pm-consolidate`); the architecture document in the feature's `architecture/` folder is final (`bmad-agent-architect`); the Agent Corps overrides are installed (`corps-setup`); and the project is under version control, offering to set up git if not, since each story is reviewed as a diff from where it started.

A project with no profile yet (a new one that `corps-codebase-intel` has never mapped) still builds: `build.md` says there are no house rules, the stages follow your `AGENTS.md` or `CLAUDE.md` alone, and once the first story has left code to map, it offers `corps-codebase-intel` before the next one.

## Stories become tickets

BMad's Product Owner (`bmad-agent-po`) sets up the ticket store if the project has none, then turns the spec's story slice map (S1, S2, S3…) into one epic with a story ticket per row, each with acceptance criteria and links to the spec, the architecture and your house rules. A bug becomes a single bug ticket. You see the tickets in build order first. The epic's folder is recorded in `build.md` and passed to every ticket lookup, so the build works whether or not BMad has an active initiative set.

The tickets live under the project's output folder: a feature's in `epic-<slug>/`, a bug's in `backlog/`. To move them, change `core.output_folder` through `bmad-customize`, not `corps-build`.

## Each story in its own subagent

Every build, fix round and review runs in its own fresh subagent, never in the main chat, so it works from the approved documents rather than from a summary of the conversation. Where your tool shows subagents as their own chats, each appears as one you can open and steer. If you ask to stop the subagents, the ones running then stop; the next story still gets its own unless you say to build in the main chat from now on.

For each story, in order:

1. **Build.** `bmad-build` plans, implements and checks the story, stopping for you at its checkpoints. Without a person present it uses `bmad-build-auto`, which commits locally, so it runs only after you allow local commits on the feature's own branch.
2. **Review.** `bmad-code-review` runs a thorough review in a subagent that sees the plan, ticket, spec and architecture but not the builder's reasoning, and changes no code.
3. **Fix.** Findings go back to a builder, then the change is reviewed again, up to three rounds before you decide.
4. **Commit?** You see what changed, the review result and a proposed commit message, and choose: commit, leave it uncommitted, or look first. It asks before the next story so one story's changes don't ride along in the next one's review. Pushing and pull requests are separate questions.

## What it records

`<features_folder>/<slug>/build.md`: the ticket folder, the architecture it built from, the house rules (or that there were none), whether local commits are allowed, and per story the builder, plan, review result and your commit decision. The tickets and plans themselves live in BMad's ticket tree.

## Settings

Change these through `bmad-customize`:

- `workflow.features_folder`: must match `corps-pm-consolidate`'s.
- `workflow.profile_folder`: must match `corps-codebase-intel`'s.
- `workflow.fix_rounds`: review-and-fix rounds per story before you decide (default 3).
