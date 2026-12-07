---
title: ""
template: bug-report
label: "Bug report"
version: 1.0.0
description: "One defect made real, understood and scoped before anyone fixes it: reproduction, expected versus actual, impact, root-cause hypothesis and the test that proves the fix."
not_for: "A change in intended behavior with no spec or existing behavior behind the expectation, which is a feature (`prd-epic`); an incident review after the fact (`postmortem`)."
agents: [bmad-agent-pm]
order: fixed
facilitation_order: [summary, expected-versus-actual, steps-to-reproduce, environment-and-reach, history, severity-and-priority, classification, reproduction, impact, root-cause-hypothesis, acceptance, open-questions]
status: draft
created: ""
updated: ""
---

<!-- purpose: Make a reported defect real, understood and correctly scoped, so a developer can fix it once and a test proves it stays fixed. -->

<!-- stance: Evidence over memory. Every item cites its source (the ticket, log line, screenshot, transcript time, `path:line`). Expected behavior is cited from a spec, the docs, the feature map or the code's existing behavior; an expectation nothing backs is a change request, not a bug. -->

<!-- opening: Read every source first, then play back the defect in two lines and ask only what the sources leave open: usually the exact steps, the environment, and how often it happens. -->

<!-- inputs: The intake notes, logs, stack traces, screenshots, recordings, monitoring links and support tickets; the feature map and test inventory; git history for when it started. Only the requester knows how much it hurts and how urgent it is. -->

<!-- writing: Steps are numbered and each one is something a person or a test can do. Severity (impact) and priority (urgency) are separate. The root cause stays a hypothesis until the developer confirms it. -->

<!-- done when: The steps reproduce it or the record says why they could not; expected behavior is cited; the classification is settled; every feature sharing the broken code or data is listed; and the acceptance names the failing test that must pass. -->

# {title}

## Table of Contents

## Summary
<!-- One or two sentences: what breaks, for whom, and since when. -->

## Expected versus actual
<!-- Two short lists, expected and actual, each item cited. Expected behavior cites the spec, docs, feature map or existing code behavior. -->

## Steps to reproduce
<!-- Numbered steps from a known starting state, with the data used. -->

## Environment and reach
<!-- Environment, version or build, browser or device; affected users, roles and tenants; how many, if known. -->

## History
<!-- Frequency, first seen, and whether it is a regression: the release or commit that introduced it, from git history when it can be found. -->

## Severity and priority
<!-- Severity (impact: critical, major, minor, trivial) and priority (urgency), each with its reason. Workaround, if any. -->

## Classification
<!-- Bug, or change request: a bug only when the expected behavior is backed by a spec, docs or existing behavior. A change request goes down the feature path instead; say so and stop here. -->

## Reproduction
<!-- `- **Status:** reproduced | not reproduced | needs access`, then how: the failing test's path and its failure output, or what was tried, or the data or environment needed. A new failing test is written where the test inventory says tests of that kind live, and left uncommitted. -->

## Impact
<!-- Other features sharing the broken code or data that may have the same bug; bad data already written that needs repair; users who need telling. Link the feature's product-impact.md for detail. -->

## Root-cause hypothesis
<!-- Where the fault probably is, with the `path:line` and the graph path that led there, marked as a hypothesis for the developer to confirm. -->

## Acceptance
<!-- The failing test that must pass after the fix, and the regression tests for each feature listed under Impact. -->

## Open questions
<!-- Each with who should answer and whether it blocks the fix. -->
