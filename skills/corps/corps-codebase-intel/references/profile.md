# Building the project profile

`{skill-root}` below is the `corps-codebase-intel` folder; `{project-root}`, `{profile}` and `{workflow.code_root}` hold the values resolved on activation.

The profile is the map every Agent Corps stage reads instead of the code: the Product Manager checks a feature against `feature-map.md`, the Architect and Developers reuse what `reuse-catalog.md`, `ui-system.md` and `patterns.md` describe, the Reviewer checks against them, and the Tester starts from `test-inventory.md`. A claim they cannot trust sends them back to the code, which is the cost the profile exists to save, so every claim cites a project file as `path:12` or `path:12-20`, and anything unknown is said to be unknown under `## Open`. Cite the code, never `graphify-out/`: it is rebuilt every run, so a claim citing it would always look stale.

## Gather

Start from the graph rather than reading files. `uv run "{skill-root}/scripts/graph_query.py" --graph "{workflow.code_root}/graphify-out/graph.json" <command>` answers `stats` for languages and folders, `communities` for clusters of related code, `hotspots` for the most used code and import cycles, `implementations` for base classes and interfaces, and `callers` or `similar` to check a claim. Then read only what the graph cannot say: package manifests, one representative file per pattern, test and coverage configs, routes, and existing product docs. Read coverage reports already on disk; running the test suite takes time and may touch services, so ask before doing it.

Each file is about 1–2k tokens: it holds rules and pointers, while the graph holds the map.

## The files

Write each to `{profile}/<name>`, with frontmatter holding `title`:

- `feature-map.md`: the product's existing features, for the PM. For each feature:
  - what it does, for which users and roles;
  - its entry points: screens and routes, API endpoints, jobs, events, notifications, reports;
  - the data it owns or reads, and the business rules it enforces;
  - its feature flags and config, and external consumers such as mobile apps, partner APIs and integrations;
  - its owner when known;
  - its links to other features ("checkout reads Cart and Pricing, writes Order, emits OrderPlaced").

  Communities are a starting point, not features: confirm each with routes, docs and the user. Set `status: draft` until the user confirms the map, and keep it draft on a headless run.
- `reuse-catalog.md`: shared utilities, base classes, interfaces, services, hooks, API clients, and error and logging helpers, each with its path, purpose, fan-in, and how it is meant to be extended rather than copied.
- `ui-system.md`, only when the project has screens, pages or components a user sees, whatever the framework: the component library and where shared components live, design tokens and theming, the styling approach, form, validation, state and data-fetching patterns, routing, i18n and accessibility conventions, with one example file per pattern.
- `patterns.md`: architecture style, module boundaries and the direction dependencies may point, dependency injection and config, error handling, API conventions, and naming and folder rules.
- `test-inventory.md`: test frameworks and runners per layer (unit, integration, end-to-end), where tests live and how they are named, the shared fixtures, factories, mocks and builders to reuse, the command for each suite, coverage per module where a report exists, modules with no tests, known flaky or skipped tests, and the commands CI runs.
- `hotspots.md`: high fan-in or fragile code where a change needs the Architect's sign-off, and import cycles, from `hotspots`.

Where the house rules settle something (a banned library, a folder rule), cite the rule instead of restating it, so the two files cannot disagree.

## Stamp

Run `uv run "{skill-root}/scripts/profile_status.py" --root "{project-root}" stamp <each file written>`, which records the commit the file describes; a refresh later rechecks only claims whose cited files changed since.

The profile is done when every file above that applies exists and is stamped, every claim in it cites a path, and `feature-map.md` is confirmed by the user or marked draft.
