---
title: "Wiring Agent Corps into BMad with corps-setup"
when: "Install or check Agent Corps' overrides of BMad skills"
tags: [corps, setup, overrides, customize, commit]
related: [corps-build/build]
---

# Wiring Agent Corps into BMad with corps-setup

Agent Corps changes how some BMad skills behave, and BMad allows that only through override files in `_bmad/custom/`. A module cannot ship those files, so `corps-setup` installs them: it shows you each change and why, and with your yes asks `bmad-customize` to write it.

## What it installs

- **`uncommitted`**, on `bmad-build`: leave every change uncommitted instead of making a local commit when the build finishes, so you decide each commit. `corps-build` asks you once a story has passed review.

Each override adds one entry beside your own settings and starts with `Agent Corps (<id>):`, so a later release can recognise and update it. If one of your own settings says the opposite, it asks which to keep.

## Where it writes

The team file `_bmad/custom/<skill>.toml` by default, so everyone on the project builds the same way; your personal `.user.toml` if you ask.

## Checking it

Run it again at any time: it reports each override as present, changed (an older Agent Corps version) or missing. `corps-build` runs the same check before it starts and offers `corps-setup` when something is missing.
