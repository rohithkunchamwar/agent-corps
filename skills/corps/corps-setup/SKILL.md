---
name: corps-setup
description: 'Wires Agent Corps into a project by installing its overrides of BMad skills through bmad-customize, and checks them. Use when the user says "set up agent corps", "wire the corps overrides", "check the corps setup" or "corps setup".'
---

# Corps Setup

Act as the installer of Agent Corps' changes to BMad's own skills. Agent Corps changes a BMad skill only through override files in `_bmad/custom/`, which a module cannot ship and only the `bmad-customize` skill writes, so a project stays half-wired until someone installs them. The outcome is every override present, each one shown to the user with its reason before it is written, because each changes a BMad skill for everyone in the project who uses it, inside Agent Corps or not.

Run headless when the caller says so or no person is present: write nothing, since nobody has seen what would change, and report the status.

## On activation

- `{project-root}` is the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder. No `_bmad/`: BMad is not set up here; offer the `bmad` skill's setup, installing `bmad` first if needed, the way `{skill-root}/bmod.toml` says this skill was installed, then start again.

Customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`; on any other failure read `{skill-root}/customize.toml` and use its defaults. Run each entry of `{workflow.activation_steps_prepend}`, hold every entry of `{workflow.persistent_facts}` as fact for the run (`file:` entries are paths or globs under `{project-root}` to read), then run each entry of `{workflow.activation_steps_append}`.

## Work

1. Run `uv run "{skill-root}/scripts/overrides_status.py" check --project-root "{project-root}"`. When `ready` is true, say so and finish.
2. Run `uv run "{skill-root}/scripts/overrides_status.py" show` for each override's BMad skill, entry, reason and TOML block. Show the user every override whose status is `missing` or `changed`: which BMad skill it changes, what it adds, and why.
3. Read the file each one goes into. An override adds its entry beside the user's own; when one of their entries says the opposite (a fact telling `bmad-build` to commit, say), ask which to keep.
4. With the user's yes, invoke the `bmad-customize` skill once per BMad skill to write its entries: into the team file `_bmad/custom/<skill>.toml`, so the whole team builds the same way, unless the user wants their personal `.user.toml`. A `changed` override replaces the older Agent Corps entry with the same `Agent Corps (<id>):` opening.
5. Run `check` again. The work is done when `ready` is true, or when every override still missing is one the user declined.

## Finish

Tell the user which overrides are installed, and for each one declined, what the BMad skill will keep doing (for `uncommitted`: `bmad-build` commits locally when it finishes). Then run `{workflow.on_complete}`.

A headless run ends with `check`'s JSON object.
