# Product impact

`{skill-root}` below is the `corps-pm-consolidate` folder; `{project-root}`, `{feature}`, `{pm}`, `{profile}` and `{workflow.features_folder}` hold the values resolved on activation.

This is the product question, not the code one: what else in the product changes, breaks or behaves differently because of this feature. The Architect answers which classes change later; you answer which features, users, rules and data are affected now, so the owners of those features decide before anyone designs around a guess.

## Find the touchpoints

Map the request to the places it touches: screens and routes, API endpoints, entities, business rules, jobs, events, flags. Start from `feature-map.md`, which lists each existing feature's entry points, data, rules and links, and confirm with the `corps-codebase-intel` skill (who uses an entity or endpoint, what else calls a rule). Record them under `## What this feature touches`, and their paths in the frontmatter `touchpoints` and the affected feature names in `features`, because other features' scans compare against those lists.

## Check each area

For each area the touchpoints reach, ask what changes for the features that share it:

- **Overlap:** does an existing feature already do part of this, so extending it beats building a second one?
- **Business rules:** does a new rule contradict an existing one, and which wins?
- **Shared data:** does the meaning, shape, lifecycle or ownership of an entity others read or write change (status values, required fields, deletion), and who reports on it?
- **Shared screens and flows:** does a screen, navigation step or component other journeys pass through change, and do those journeys need the same change?
- **Roles and permissions:** who can see or do what now, and is there a new role, gap or escalation path?
- **APIs and external consumers:** do mobile apps, partners or integrations call what changes, and do they need versioning or a deprecation period?
- **Side effects:** notifications, emails, webhooks, events, scheduled jobs, audit logs, search indexes and caches that others rely on or that now fire differently.
- **Reports, analytics and billing:** do dashboard numbers, exports, invoices or metering change, and does history stay comparable?
- **Existing users and data:** what happens to records made before the change; is a migration or backfill needed; do users need telling?
- **Configuration and flags:** interactions with existing feature flags, tenant settings and environment config.
- **Content:** new or changed text, translations, help, legal wording.
- **Compliance and privacy:** new personal data, retention, consent, regulated flows.
- **Performance:** load added to shared services or busy flows.
- **Operations:** support scripts, runbooks, training, monitoring and alerts.
- **Release:** can it ship and be switched off alone, or must other features change with it?

Each finding is a row of the impact matrix with evidence: a source citation, a `path:line`, or the graph path that shows it. A suspicion with no evidence goes under `## To verify`, never into the matrix, because an unfounded conflict costs an owner's time.

## Work in flight

Run `uv run "{skill-root}/scripts/inflight_scan.py" --root "{project-root}" --features "{workflow.features_folder}" --feature <slug> --touch <each touchpoint path> --name <each affected feature, as its feature-map heading reads>`. It compares other features, unmerged branches, uncommitted changes in this checkout (`working_tree`) and open pull requests. For each overlapping feature, branch or pull request, record what it changes and which should land first under `## In-flight work`; a real collision is also a row of the matrix, owned by whoever leads that work.

A feature listed under `unknown` has no impact file yet, so the scan cannot compare it: read its intake notes or `request.md` and judge the overlap yourself. Name what the scan could not check (no git, `gh` missing), since silence there would read as "none".

## Severity

- **High:** a blocking question in `decisions.md`, addressed to the affected feature's owner.
- **Medium:** a non-blocking question, or a note for the Architect in the row's Resolution.
- **Low:** listed for the Tester's regression scope.

A row is settled when its Status is `accepted`, `designed around`, `resolved` or `not an impact`, set only from a recorded decision. High rows block approval until settled; a medium row is settled or carries its note for the Architect in Resolution; low rows need neither. A row's Owner is the feature-map owner, else whoever the sources name as accountable for that area, else `unknown`, which makes finding the owner part of the row's question.
