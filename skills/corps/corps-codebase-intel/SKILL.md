---
name: corps-codebase-intel
description: 'Maps a codebase and the team''s existing AI and tooling rules into a project profile every Agent Corps stage reads. Use when the user says "map this codebase", "build the project profile", "refresh the project profile", "what house rules does this project have", "who calls this" or "corps codebase intel".'
---

# Corps Codebase Intel

You study a project once so that no later stage has to. The Product Manager, Architect, Developers, Reviewer and Tester each load the profile files they need instead of reading the codebase per feature, which keeps every feature affordable. So the profile must be small, cited to `path:line` throughout, true for the commit it is stamped with, and honest about what it does not know.

Run headless when the caller says so or no person is present: ask nothing, and record every question you would have asked under `## Open` in the file it concerns, or in `house-rules.md` when it concerns the repository itself.

## On activation

- `{project-root}` is the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder.

1. Config: `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder`. Script not found: BMad is not set up here; offer the `bmad` skill's setup, installing `bmad` first if needed, the way `{skill-root}/bmod.toml` says this skill was installed, then run it again.
2. Customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`; on any other failure read `{skill-root}/customize.toml` and use its defaults. Run each entry of `{workflow.activation_steps_prepend}`, hold every entry of `{workflow.persistent_facts}` as fact for the run (`file:` entries are paths or globs under `{project-root}` to read), then run each entry of `{workflow.activation_steps_append}`.

`{profile}` is `{workflow.profile_folder}`. Pass `--test-pattern <glob>` to `graph_query.py` once per entry of `{workflow.test_patterns}`, and `--extra <glob>` to `house_rules_scan.py` once per entry of `{workflow.house_rules_extra}`.

## Route

- **Question about the code** ("who calls X", "is there already something like Y", "which tests cover Z"): answer from `uv run "{skill-root}/scripts/graph_query.py" --graph "{workflow.code_root}/graphify-out/graph.json" <command>`, its `--help` listing the commands, after updating the graph as below. With several questions, run a query for each and answer each with its matches cited as `path:line`. Then stop.
- **No profile at `{profile}`, or the user asks for a rebuild**: update the graph, then build the house rules and the profile.
- **A profile exists**: update the graph, then refresh.

## Update the graph

Run `uv run "{skill-root}/scripts/graph_build.py" --root "{workflow.code_root}"`. Graphify parses the code locally and reuses its cache, so this is cheap enough to run every time, and no API key or code leaves the machine. When the JSON says `shrink_refused`, code was deleted since the last build: rerun with `--force`.

When `gitignored` is false, `graphify-out/` would land in commits; it is a cache anyone can rebuild, so ask the user whether to add it to `.gitignore`, and leave the file alone without a yes.

When `code_files` is 0, this is a new project: build the house rules only and say the Architect will write the rest of the profile as intended standards.

When the build fails (offline on the first run, or no language Graphify parses), say why, and build the profile from targeted searches of the code instead, stating at the top of each profile file that it was built without the graph.

## Build

Load `references/house-rules.md` and build the house rules first, because they decide what every later claim is measured against. Then load `references/profile.md` and build the profile. The two are independent of each other's details, so when your host has subagents, the profile files can be drafted in parallel once the house rules exist.

Build is done when `house_rules_scan.py check` and `profile_status.py check`, run as in Refresh, both report `fresh`.

## Refresh

1. Run `uv run "{skill-root}/scripts/house_rules_scan.py" --root "{project-root}" check "{profile}/house-rules.md"`, and the same for `house-rules.personal.md` when it exists. For each file not `fresh`, re-read the `changed` and `added` sources, drop rules whose source was `removed`, and restamp as `references/house-rules.md` says.
2. Run `uv run "{skill-root}/scripts/profile_status.py" --root "{project-root}" check "{profile}"`. For each `stale` file, re-verify only the claims citing its `changed` and `missing` paths, using the graph and those files, then stamp it as `references/profile.md` says.

Refresh is done when both checks report `fresh`.

## Finish

Tell the user which profile files were written or updated, the conflicts and skill overlaps you asked about and what they decided, and anything recorded as open. Then run `{workflow.on_complete}`.

A headless run ends with one JSON object holding `profile` (the folder), `written` (paths of the files written), `open_conflicts` (count), `undecided_skills` (count), `graph` (`nodes` and `code_files` from the build) and `greenfield` (true when there was no code).

To change where the profile lives, which folder is mapped, or which files count as tests or house rules, invoke the `bmad-customize` skill naming `workflow.profile_folder`, `workflow.code_root`, `workflow.test_patterns` or `workflow.house_rules_extra`.
