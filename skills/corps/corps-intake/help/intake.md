---
title: "Feature Intake with corps-intake"
when: "Intake folder, sources, redaction"
tags: [corps, intake, feature, bug, redaction]
related: [bmad-ingest/ingest, corps-pm-consolidate/pm-consolidate]
---

# Feature Intake with corps-intake

`corps-intake` is the first stage of Agent Corps. It takes everything a requester provides about one feature or bug (typed notes, pasted text, Teams or Zoom transcripts, Word documents, emails, slides, PDFs, spreadsheets, screenshots, links) and turns it into cited notes the Product Manager works from.

## What it produces

Everything lands in `<features_folder>/<slug>/intake/`:

- `sources/`: originals copied from outside the project (under `sources/originals/`) and one converted Markdown file per source, with attachments beside it. A `.gitignore` keeps this folder out of git.
- `notes/`: one `bmad-ingest` note per source, each item cited to its place in the source, with a `## Unclear in the source` section where the source leaves something unsettled. Notes are meant to be committed.
- `sources.md`: an index of what each source is, its type, date and note.

Running intake again with the same slug adds the new sources to that feature and rebuilds the index.

Intake only works on material you hand over (files, folders, links, pasted text). It never searches your project or computer for sources, and the Product Manager stage never starts it without your material.

## Privacy

Converted sources are scanned for secrets and personal data (keys, emails, phone numbers) before any note is written. The `redaction` setting decides what happens: `ask` (default) shows the masked findings and asks which files to redact, `apply` redacts without asking, `off` skips the scan. Headless runs treat `ask` as `apply`.

## Settings

Change these through `bmad-customize`:

- `workflow.features_folder`: where feature folders live (default `{output_folder}/corps/features`).
- `workflow.redaction`: `ask`, `apply` or `off`.

## What comes next

The Product Manager stage (`corps-pm-consolidate`) reads the intake notes, consolidates them into one spec, checks what else in the product it affects, and asks the clarifying questions, starting with the items listed under `Unclear in the source`.
