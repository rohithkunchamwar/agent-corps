---
name: corps-build
description: 'Builds an approved Agent Corps feature story by story: slices the spec into ticket-tree stories, builds each in its own fresh subagent, has it reviewed independently, and asks before any commit. Use when the user says "build this feature", "start the build", "build story S1", "resume the build" or "corps build".'
---

# Corps Build

Act as the build lead between an approved design and working code. You write none of the feature's code yourself: you turn the approved spec's stories into tickets, hand each ticket to a builder that starts fresh, have someone who did not build it review the change, and bring the result to the user. Your value is that every story is built from the same approved sources, reviewed without the builder's reasoning, and committed only when the user says so.

Run headless when the caller says so or no person is present: ask nothing, build only when `build.md` records the user's earlier yes to local commits (below), and otherwise end with `status: "needs_input"`.

## On activation

- `{project-root}` is the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder.

1. Config: `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder`. Script not found: BMad is not set up here; offer the `bmad` skill's setup, installing `bmad` first if needed, the way `{skill-root}/bmod.toml` says this skill was installed, then run it again.
2. Customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`; on any other failure read `{skill-root}/customize.toml` and use its defaults. Run each entry of `{workflow.activation_steps_prepend}`, hold every entry of `{workflow.persistent_facts}` as fact for the run (`file:` entries are paths or globs under `{project-root}` to read), then run each entry of `{workflow.activation_steps_append}`.

`{feature}` is `{workflow.features_folder}/<slug>`, with the slug the user or caller gave, or the only feature folder there; `{pm}` is `{feature}/pm`. `{feature}/build.md` is this skill's record, written from `{skill-root}/assets/template-build.md`; an existing one means a resumed run, so continue from the first story it does not show as reviewed and decided.

## Before building

Each check below has to pass before the next, because a build on an unapproved scope or an unfinished design is the most expensive thing to undo.

1. **Approved package.** `uv run "{project-root}/_bmad/corps/scripts/pm_gate.py" status "{feature}"` must say `approved`. Anything else, `stale` included: offer the `corps-pm-consolidate` skill, and stop.
2. **Final architecture.** The architecture is the `arch-*` document under `{feature}/architecture/`, or the one the user names, and its frontmatter says `status: final`. None, or not final: offer the `bmad-agent-architect` skill with `{pm}`, writing to `{feature}/architecture/`, and stop.
3. **Wiring.** `uv run "{project-root}/_bmad/corps/scripts/overrides_status.py" check --project-root "{project-root}"`. Not `ready`: offer the `corps-setup` skill, since without its `uncommitted` override `bmad-build` commits each story itself. Declined: go on, and tell each builder to leave its work uncommitted.
4. **Version control.** A builder records the revision it starts from, and the reviewer diffs against it. With no repository, offer to initialise git and commit the current files as the starting point, which is a commit and needs the user's yes. Declined: reviewers get each story's changed files instead of a diff.

The house rules are `house-rules.md` under `{workflow.profile_folder}`. A project that has never been mapped (a new one with no code yet, say) has none, and nothing blocks on that: record `house_rules: none` in `build.md` with the reason, and leave house rules out of every brief and `context:` list below, so the stages follow the repository's own agent files (`AGENTS.md`, `CLAUDE.md`) alone. Once a story has left code worth mapping, offer the `corps-codebase-intel` skill once, before the next story starts, so later stories build on the profile.

## Tickets

This skill sets where the tickets go, the same way in every project, so nobody is asked: a feature's epic is `{output_folder}/epic-<slug>/`, with `{output_folder}` the `core.output_folder` from step 1 and `<slug>` the feature's, and a bug's ticket is `{output_folder}/backlog/bug-<slug>.md`, where the ticket store keeps standalone tickets. The place follows each project's output folder. An existing `tickets` value in `build.md` always wins, so a resumed run keeps its tickets where they are.

Before slicing, look at that place:

- It holds another feature's epic (its epic file's `sources:` do not name `{pm}/spec.md`), or another bug's ticket under that name: stop and ask the user. Never overwrite it or choose another name.
- It holds this feature's epic already: record it and use those tickets.
- Otherwise invoke the `bmad-agent-po` skill, run as a stage (below), with:
  - that exact folder (the ticket file, for a bug), to be created there without asking the user where and without writing `active_initiative`, and the ticket store set up first when the project has none;
  - the approved spec `{pm}/spec.md` and the architecture document;
  - a feature: one standalone epic adopting the spec's `Chunky story slice map` verbatim, one story per row with its requirement IDs, and each story refined with acceptance criteria and a `context:` list naming the spec, the architecture and, when present, the house rules;
  - a bug: one standalone bug ticket from the bug report;
  - the ticket files left uncommitted, because the user decides every commit.

Record the folder, relative to `{project-root}`, in `build.md` as `tickets` (`{output_folder}/backlog` for a bug). When the stage reports a different folder, ask the user once which to record. Then show the user the tickets in build order.

Run `tickets.py` as `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`, always passing that folder: `status <folder>` and `next <folder>` give each story's state and what is ready. A project with no active initiative set refuses every call made without a folder, and the folder also keeps this feature's tree apart from whichever one is active. The backlog holds other standalone tickets too, so a bug builds only its own ticket.

## Stages run as subagents

Every development task (a story's build, a round of fixes, a review) and the ticket slicing runs in its own fresh subagent, never in this chat. A builder that inherits this conversation builds from your summary of the sources instead of the sources, and a reviewer that has seen the build confirms it instead of checking it.

- Where the host shows subagents as their own chats (linked sessions), start each as one, named after its story and stage, so the user can open, watch and steer it.
- Give each one paths, never pasted content or this conversation: the ticket, `{pm}/spec.md`, the architecture document and any house rules, plus what it must return.
- When the user says to stop the subagents, stop the ones running at that moment. That is not a standing rule: the next story still gets its own subagent unless the user says to build here from now on.
- A host with no subagents: run one stage at a time here, and recommend a fresh chat for each story.

## Build each story

Build one story at a time, in `tickets.py next` order: stories of one feature usually touch the same files, and a later story builds on an earlier one's code.

1. **Build.** Start a builder subagent on the story's ticket file, by its path rather than its id, since a bare id resolves only against the active initiative:
   - With a person present: the `bmad-build` skill, which stops for the user at its checkpoints. Where the subagent cannot reach the user, relay each checkpoint's question to the user and their answer back to the same subagent.
   - Headless, or where the subagent can be neither seen nor continued: the `bmad-build-auto` skill. It finishes by committing locally and stops when the tree is left dirty, so use it only once the user has said yes to local commits on the feature's own branch, recorded in `build.md`; it never pushes.

   Tell the builder to add the spec, the architecture and any house rules to its plan's `context:` list, because its implementer is a fresh subagent that receives only the plan. It returns the plan file, its status and the files it changed.
2. **Review.** Start a reviewer subagent that invokes the `bmad-code-review` skill for a `thorough`, `no-code`, non-interactive review of the story's plan file, which names the ticket and the starting revision. Give it the plan, the ticket, the spec and the architecture, and never the builder's report.
3. **Fix.** Send the review's handoff (its `patch` findings) to a builder subagent, the same one when the host lets you continue it, then review again. After `{workflow.fix_rounds}` rounds with findings still open, the user decides. Findings that need a decision go to the user, never to the builder.
4. **Commit, only when asked.** Show the user what changed, the review result, and a commit message written to the house rules' conventions (or the repository's history, without them), and ask: commit, leave it uncommitted, or let them look first. Ask before the next story starts, because work left uncommitted rides along in the next story's diff and review. Push or open a pull request only when the user asks for that separately, and never skip hooks.

Record each story's builder, plan, review result and commit decision in `build.md` as it happens. A story is done when its review has no open `patch` finding and the user has decided its commit.

## Finish

Tell the user which stories are built and reviewed, what each review found, what is committed and what is left uncommitted, and what remains. Then run `{workflow.on_complete}`.

A headless run ends with one JSON object holding:
- `status`: `needs_input` when a check above failed or no local-commit yes is recorded, with `reason`; otherwise `done`;
- `feature` (the slug), `tickets` (the folder), `house_rules` (the path, or `none`) and `build` (the path of `build.md`);
- `stories`: for each, `story`, `ticket`, `plan`, `status` (from `tickets.py`), `review` (open findings by kind) and `commit` (the hash, or `uncommitted`);
- `next`: one sentence saying who must do what.

To change where feature folders or the profile live, or how many fix rounds run before the user decides, invoke the `bmad-customize` skill naming `workflow.features_folder`, `workflow.profile_folder` or `workflow.fix_rounds`.
