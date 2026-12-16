# The bar for an OpenSpec change

`openspec-propose` writes each artifact from the CLI's template (`openspec instructions <artifact>
--change <id>` prints it, with the schema's own guidance). This file is what the factory adds on top,
plus the shapes an agent with no shell drafts by hand. The worked example is
`assets/example/openspec/changes/add-board-export/`; it passes `openspec validate --strict`.

## Layout (spec-driven schema)

```
openspec/changes/<id>/
  .openspec.yaml              written by `openspec new change <id>`
  proposal.md                 why, what changes, capabilities, out of scope, impact
  specs/<capability>/spec.md  the requirements, each with scenarios (a delta, not the main spec)
  design.md                   only when a decision needs explaining
  tasks.md                    one numbered group per card
```

`<id>` is short kebab-case naming the outcome (`add-board-export`, not `feature-1`).
`<capability>` is a cohesive behaviour that can own related requirements over time
(`board-export`), never a task or a ticket name. Keep an existing capability's path exactly.

## proposal.md

```markdown
# Proposal

## Why
The problem as observed, before any solution: who hits it, what happens, how often, what it costs.

## What Changes
- One bullet per behaviour that is different afterwards.

## Capabilities

### New Capabilities
- `<capability>`: what it covers.

### Modified Capabilities
- `<existing-capability>`: which requirement changes. (Or "None.")

## Out of scope
- What this change deliberately does not do. Absence of a mention is not exclusion.

## Impact
The repos and areas touched, and anything that changes for an existing user or process.
```

## specs/<capability>/spec.md

```markdown
# Spec Delta

## Purpose

New capabilities only: one or two sentences (at least 50 characters) on what it is for.

## ADDED Requirements

### Requirement: <name, a short capability statement>
The system SHALL <one testable behaviour>.

#### Scenario: <what is being shown>
- **GIVEN** <the starting state>
- **WHEN** <the action or event>
- **THEN** <the observable result, checkable by a test or a command>
- **AND** <a further result, if needed>
```

`## MODIFIED Requirements` repeats the **whole** existing requirement (heading to last scenario)
with its new wording; a partial copy loses detail at archive. `## REMOVED Requirements` names the
requirement with a `**Reason**:` and a `**Migration**:` line. A change with no behaviour change at
all (a refactor, tooling) sets `skip_specs: true` in `.openspec.yaml` instead of inventing a
requirement.

What a reviewer holds the requirements to:

* Every requirement has at least one scenario, and every THEN is observable. "Works correctly" is
  not a THEN.
* One behaviour per requirement (MUST/SHALL/SHOULD/MAY used deliberately). Two SHALLs joined by
  "and" are two requirements.
* Ask each one the edge cases: zero or empty; the permission boundary (wrong workspace, signed
  out); partial failure mid-flow; a retry or duplicate; a viewer with stale data.
* Scenarios are the acceptance criteria. A card names them; it never restates them differently.
* No stack choices; nothing names a model, a seat or a person.

## design.md (only when needed)

```markdown
# Design

## Context
The current state and the constraints that shape the approach.

## Goals / Non-Goals
**Goals:** ...
**Non-Goals:** ...

## Decisions
- **<what was chosen>.** Why, and the alternatives considered with why not.

## Risks / Trade-offs
- <risk>: what limits it.
```

Name here, when they apply: paths that need a stricter review or the owner's merge, schema
migrations and the step that applies them (merged is not applied), deploy legs, and the existing
documents and processes the change must not contradict. Every design also answers security,
tenancy and modularity for its own surface (`references/design-doc.md` gives the three questions).

## tasks.md

```markdown
# Tasks

## 1. <card title: the outcome>

`Spec: openspec/changes/<id> — <Requirement name>; <Requirement name>`

- [ ] 1.1 <step> and verify <the test, command or observable result that proves it>
- [ ] 1.2 ...

## Workflow follow-up

- Archive the change when the last card merges.
```

One numbered group is one card is one PR. Each group lands its own tests and docs; do not collect
testing into a last group. Mark steps that are a person's, not a builder's, so they are not filed
as cards. Follow the store's `openspec/config.yaml` `rules:` too.

## Validate

```sh
openspec validate <id> --strict        # one change
openspec validate --all --strict       # everything in the store
```

Strict mode fails on a requirement without a scenario, a missing `SHALL`/`MUST`, a too-short
`Purpose`, and a change with no deltas that does not declare `skip_specs`. Fix the change; never
loosen the check.
