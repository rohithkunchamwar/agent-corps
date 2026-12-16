#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Which Agent Corps overrides of BMad skills a project has in `_bmad/custom/`.

Commands:
  check --project-root DIR   each expected override: `present` (in the team or personal file),
                             `changed` (an older Agent Corps entry with the same id) or `missing`;
                             `ready` is true when every one is present
  show                       each override with its reason and the TOML block that adds it, for the
                             `bmad-customize` skill to write

Every override appends one entry to an array of the BMad skill's `[workflow]`, and each entry starts
with `Agent Corps (<id>):` so a later release can recognise and replace it. Read-only: the
`bmad-customize` skill writes the override files. Prints JSON; exits 1 when the project has no
`_bmad/` or an override file is not valid TOML.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

OVERRIDES = (
    {
        "id": "uncommitted",
        "skill": "bmad-build",
        "key": "persistent_facts",
        "value": (
            "Agent Corps (uncommitted): leave every change uncommitted. Where a step says to create a "
            "local commit, skip it and name the changed files in the summary instead, because the user "
            "decides each commit."
        ),
        "why": (
            "bmad-build commits locally when it finishes; Agent Corps leaves every commit to the user, "
            "and asks once a story has passed review."
        ),
    },
)


def prefix(override: dict) -> str:
    return f"Agent Corps ({override['id']}):"


def toml_block(override: dict) -> str:
    # A JSON string is a valid TOML basic string.
    return f"[workflow]\n{override['key']} = [\n  {json.dumps(override['value'])},\n]\n"


def entries(path: Path, key: str) -> list:
    if not path.is_file():
        return []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"{path}: not valid TOML: {error}") from error
    value = data.get("workflow", {}).get(key, [])
    return value if isinstance(value, list) else []


def status_of(override: dict, custom: Path) -> dict:
    found = None
    for scope in ("team", "personal"):
        name = f"{override['skill']}.toml" if scope == "team" else f"{override['skill']}.user.toml"
        values = [v for v in entries(custom / name, override["key"]) if isinstance(v, str)]
        if override["value"] in values:
            return {"status": "present", "scope": scope, "file": str(custom / name)}
        if found is None and any(v.startswith(prefix(override)) for v in values):
            found = {"status": "changed", "scope": scope, "file": str(custom / name)}
    return found or {"status": "missing", "scope": None, "file": None}


def cmd_check(project_root: Path) -> dict:
    bmad = project_root / "_bmad"
    if not bmad.is_dir():
        raise ValueError(f"no _bmad/ in {project_root}: BMad is not set up there")
    rows = []
    for override in OVERRIDES:
        state = status_of(override, bmad / "custom")
        rows.append({"id": override["id"], "skill": override["skill"], "key": f"workflow.{override['key']}"} | state)
    return {"ready": all(row["status"] == "present" for row in rows), "overrides": rows}


def cmd_show() -> dict:
    return {
        "overrides": [
            {
                "id": o["id"],
                "skill": o["skill"],
                "key": f"workflow.{o['key']}",
                "value": o["value"],
                "why": o["why"],
                "file": f"_bmad/custom/{o['skill']}.toml",
                "toml": toml_block(o),
            }
            for o in OVERRIDES
        ]
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check").add_argument("--project-root", type=Path, required=True)
    sub.add_parser("show")
    args = parser.parse_args(argv)
    try:
        result = cmd_check(args.project_root.resolve()) if args.command == "check" else cmd_show()
    except ValueError as error:
        print(json.dumps({"error": str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
