# Building the house rules

Paths: `{skill-root}` is the `corps-codebase-intel` skill folder, `{project-root}` the project, `{profile}` the profile folder resolved on activation.

The user and their team already made decisions: in instruction files for their AI tools, in their own skills, and in tool configs that enforce rules. Every Agent Corps stage follows those decisions over its own defaults, and says so in its output when a house rule changed what it would otherwise have done. `house-rules.md` is where every stage finds them, so a rule missing from it is a rule some agent will break.

## Find the sources

Run `uv run "{skill-root}/scripts/house_rules_scan.py" --root "{project-root}" scan`. Each source in its JSON has a `tool`, a `kind`, a `scope` (where the rule applies: a nested file's folder, a Cursor `globs`, a Copilot `applyTo`, a Claude `paths`), and `personal` for files that belong to one person. A `frontmatter_error` means the tool may not be applying that file the way its author thinks: read the file, and record that under `## Open`.

## Write the rules

Read every source. Record each rule that changes what an agent would do, in your words, with its citation `path:line` and its scope when it has one. Group them under headings such as Architecture, Libraries (allowed and banned), Code style, Naming, Folder structure, UI, Testing, Security, Git and commits, Pull requests, Communication and Process, leaving out a heading with nothing under it. A rule about technology the project does not use yet (React rules in a project without React) still counts, since it decides what gets added later.

Tool configs count as rules: record what they enforce that an agent would otherwise get wrong (strict TypeScript, banned imports, the commit message format, the checks CI requires, the commands that run the tests), not their whole contents. A README or CONTRIBUTING file counts only for its sections on conventions.

List the sources judged to hold no rules under `## Sources without rules`, so a refresh does not re-read them for nothing.

Write project sources to `{profile}/house-rules.md` and personal sources to `{profile}/house-rules.personal.md`, each with frontmatter holding `title`, because personal global files are one person's and the committed profile is the team's. Create `{profile}/.gitignore` holding `house-rules.personal.md` so the personal file stays out of git. Move a personal rule into the shared file only when the user says to share it.

## Conflicts between sources

When two sources disagree (the Copilot instructions say Jest and `CLAUDE.md` says Vitest), ask the user once per decision they have to make, showing both citations, and record the answer and date under `## Decisions`. Headless, list the conflict under `## Open conflicts` with both citations and decide nothing, since choosing would overrule a decision a person made.

Never edit the user's instruction files; when they want a source fixed, they change it.

## The user's own skills and agents

A skill's instructions apply when that skill runs, so record its contents as house rules only where they state a convention for all work, such as a review checklist. For each skill, agent or command the scan lists, say which Agent Corps stage it overlaps, if any: intake, product management, architecture, UX, development, code review, testing or committing. For each overlap, ask whether Agent Corps should use theirs instead of its own, alongside it, or not at all, and record the answer under `## Your skills`. Headless, record it as undecided. Agent Corps installs nothing that competes with one of these for the same trigger without a yes.

## Stamp

Run `uv run "{skill-root}/scripts/house_rules_scan.py" --root "{project-root}" stamp "{profile}/house-rules.md" --set project`, and with `"{profile}/house-rules.personal.md" --set personal` when that file exists. The stamp records each source's hash, so a refresh rereads only what changed.

The house rules are done when every source the scan listed is either cited by a rule or judged to hold none, every conflict and skill overlap is decided or listed as open, and the stamp has run.
