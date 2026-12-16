---
title: "{feature title}: build"
feature: "{slug}"
tickets: "" # {output_folder}/epic-<slug> ({output_folder}/backlog for a bug), relative to the project root; passed to every tickets.py call
architecture: "" # the final architecture document the stories are built from
house_rules: "" # the profile's house-rules.md, or "none: <why>" when the project has no profile
local_commits: "no" # "yes" only once the user allows bmad-build-auto's local commits on `branch`
local_commits_by: "" # who said yes, and when
branch: "" # the feature's own branch, when local commits are allowed
---

## Stories

| Story | Ticket | Builder | Plan | Review | Commit |
|---|---|---|---|---|---|

## Notes

Decisions the user made during the build (fix rounds ended early, a story skipped, a subagent stopped), each with who and when.
