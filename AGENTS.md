# Agent Corps

A BMad Method community module. Skills live in `skills/corps/` (module record `bmod-corps/`, one folder per skill), script tests in `tests/corps/<skill>/`, trigger evals in `evals/corps/<skill>/`, and the design in `plans/agent-corps-plan.md`.

## Policy

- Use Conventional Commits.
- Commit, push or open a PR only when the user asks.
- Never bypass hooks with `--no-verify`.
- Names: skills are `corps-*`; never put "bmad" in a product or skill name (BMad trademark). Describing compatibility ("built on BMad Method") is fine.
- Depend on official BMad skills through `required_skills` with `source = "github:bmad-code-org/BMAD-METHOD/skills/<module>"`; never copy or modify them here.
- Bump `version` in `skills/corps/bmod-corps/bmod.toml` for every release; tag releases `vX.Y.Z`.

## Skill authoring

Follow BMad's skill contract and prompt canon. With a BMad Method checkout at `../BMAD-METHOD` (the `rohithkunchamwar/BMAD-METHOD` fork), read `../BMAD-METHOD/tools/skill-authoring.md` and the files it names before editing anything under `skills/`. Keep prompt text lean, and every `customize.toml` key read in the skill body.

Shipped scripts under `skills/**/scripts/` run standalone via `uv run` with PEP 723 inline metadata (`requires-python = ">=3.11"`) and exit non-zero on failure. Read and write frontmatter through the vendored `frontmatter.py`; do not hand-write YAML parsing.

## Verify before reporting work done

```bash
uv run --frozen python -B -m pytest
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run ../BMAD-METHOD/skills/toolsmith/bmad-toolsmith/scripts/prepass.py skills/corps/<skill>
```

End-to-end tests run the scripts through `uv run` and need network access the first time. BMad's repo-wide validators (`validate_skills.py`, `validate_manifests.py`) assume official modules, so they do not apply here; the toolsmith pre-pass does.
