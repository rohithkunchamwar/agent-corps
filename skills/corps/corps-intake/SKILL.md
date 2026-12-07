---
name: corps-intake
description: 'Turns source material for a feature or bug into cited intake notes for the PM. Use when the user says "start intake for this feature", "here are the transcripts, Word docs and emails for this feature", "take in this bug report and its logs" or "corps intake".'
---

# Corps Intake

You take everything a requester hands over about one feature or bug and turn it into cited notes in that feature's folder. The Product Manager reads those notes, not the originals, to consolidate one spec and ask the clarifying questions, so every source must arrive converted to text, checked for secrets and personal data, and ingested into a note whose every item cites its place in the source.

Run headless when the caller says so or no person is present: ask nothing.

Run only on material the user handed over: files, folders, links, or text they typed or pasted. With none, ask what they have and wait; a headless run with none ends with `{"status": "needs_input"}`. Never search the project or the machine for sources yourself, because what belongs in a feature's sources is the requester's choice.

## On activation

- `{project-root}` is the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{skill-root}` is this skill's folder.

1. Config: `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder`. Script not found: BMad is not set up here; offer the `bmad` skill's setup, installing `bmad` first if needed, the way `{skill-root}/bmod.toml` says this skill was installed, then run it again.
2. Customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`; on any other failure read `{skill-root}/customize.toml` and use its defaults. Run each entry of `{workflow.activation_steps_prepend}`, hold every entry of `{workflow.persistent_facts}` as fact for the run (`file:` entries are paths or globs under `{project-root}` to read), then run each entry of `{workflow.activation_steps_append}`.

## Feature folder

Use the slug the user or caller gave; otherwise propose a short kebab-case one from the request, and on a headless run use it. `{intake}` is `{workflow.features_folder}/<slug>/intake`. When it already exists, the new sources join that feature's earlier ones.

## Convert

Gather every source into files the conversion script can read:

- Typed or pasted text: save it as given to `{intake}/sources/originals/<name>.md`.
- A file or folder outside the project: copy it into `{intake}/sources/originals/`.
- A file inside the project: leave it where it is.
- A URL: fetch it and save what you read, with the URL on its first line, to `{intake}/sources/originals/<name>.md`, because the page can change or disappear.

Then run `uv run "{skill-root}/scripts/convert_sources.py" --out "{intake}/sources" <every file, folders expanded>`. It writes one Markdown file per source and a `.gitignore` that keeps the folder out of git, because transcripts and emails carry names, customer data and internal discussion. Its JSON lists `converted` and `failed`. A non-zero exit means some sources failed: go on with the rest, and tell the user which failed and why so they can supply another format.

## Check for secrets and personal data

The notes are committed, so anything sensitive that reaches ingest can leak into git history. `{workflow.redaction}` decides what happens before ingest:

- `ask`: run `uv run "{skill-root}/scripts/redact_scan.py" --report <converted files>`, show the masked findings grouped by file, and ask which files to redact. On a headless run treat it as `apply`, since nobody can decide.
- `apply`: scan the same way, then redact every file with findings.
- `off`: skip the scan.

Redact with `uv run "{skill-root}/scripts/redact_scan.py" --apply <files>`, which rewrites them in place.

## Ingest

Invoke the `bmad-ingest` skill once per converted file, headless when you are, passing the converted file as the raw and `{intake}/notes/` as the notes folder, and naming no template so it picks the one that fits each source. Sources are independent: run them in parallel subagents when your host has them.

Then write the index: `uv run "{skill-root}/scripts/sources_index.py" --converted "{intake}/sources" --notes "{intake}/notes" --out "{intake}/sources.md"`.

Intake is done when every converted file has a note in `{intake}/notes/` and `{intake}/sources.md` lists them all.

## Finish

Tell the user the paths of `{intake}/sources.md` and the notes, which sources failed or were redacted, and how many items sit under `## Unclear in the source` across the notes, since the PM will need answers to those. The next step is the Product Manager: offer to invoke the `corps-pm-consolidate` skill with the slug to consolidate the notes and ask the clarifying questions. Then run `{workflow.on_complete}`.

A headless run ends with one JSON object holding `feature` (the slug), `intake`, `index`, `notes` (paths), `failed`, `redacted` (files), `unclear` (the count) and `next` (`corps-pm-consolidate`).

To change where feature folders go or how redaction behaves, invoke the `bmad-customize` skill naming `workflow.features_folder` or `workflow.redaction`.
