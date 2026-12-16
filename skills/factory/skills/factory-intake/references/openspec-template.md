# Spec template (openspec shape)

Use this when a request is a real feature, not a one-card change. Keep it short: a page, not a
design document. The spec is written and agreed **before** any build card exists, then each build
card cites it with a `Spec:` line. Where a repo already has an `openspec/` directory, the spec
goes in `openspec/changes/<id>/`; otherwise it is the description of one planning card.

`<id>` is a short kebab-case name for the change (`seat-quota-card`, not `feature-1`).

## Layout

```
openspec/changes/<id>/
  proposal.md          why, what changes, what is out of scope
  design.md            only when a decision needs explaining (optional for a small change)
  specs/<area>/spec.md the requirements, each with scenarios
```

## proposal.md

```markdown
# <Change title: the outcome, in a phrase>

## Why
The problem as observed, before any solution: who hits it, what happens, how often, what it costs.

## What changes
- One bullet per behaviour that will be different afterwards.

## Out of scope
- What this change deliberately does not do, so a builder does not drift into it.

## Impact
Repos and areas touched (`repo:` labels), and anything that changes for an existing user or rail.
```

## specs/<area>/spec.md

```markdown
## ADDED Requirements

### Requirement: <name, a short capability statement>
The system SHALL <one testable behaviour>.

#### Scenario: <what is being shown>
- **GIVEN** <the starting state>
- **WHEN** <the action or event>
- **THEN** <the observable result, checkable by a test or a command>
- **AND** <a further result, if needed>
```

Use `## MODIFIED Requirements` for behaviour that already exists and changes (repeat the whole
requirement with its new wording) and `## REMOVED Requirements` for behaviour that goes away.

Rules a reviewer holds you to:

- Every requirement has at least one scenario, and every scenario ends in something observable.
  "Works correctly" is not a THEN.
- One behaviour per requirement. If it needs two SHALLs joined by "and", it is two requirements.
- Scenarios are the acceptance criteria. A build card quotes or names them; it does not restate
  them differently.
- Nothing names a model, a seat or a person. Those are routing, not requirements.

## design.md (only when needed)

```markdown
# Design: <Change title>

## Decision
What was chosen, in two or three sentences.

## Alternatives considered
- <option>: why not.

## Risks
- <risk>: what limits it.
```

## From spec to cards

1. Agree the spec text with the requester (see the Q and A script in `SKILL.md`).
2. File one build card per slice that one builder can land in a single PR. Each carries
   `Spec: openspec/changes/<id> — <Requirement name>; <Requirement name>` naming the
   requirements it delivers, and its own deliverable with a verifiable check.
3. Size each card by its own expected diff (see `labels.md`); a spec is usually several cards.
4. If an architect agent is configured, stop after step 1 and hand the agreed spec to it instead
   of filing cards yourself (the one-line switch in `SKILL.md`).
