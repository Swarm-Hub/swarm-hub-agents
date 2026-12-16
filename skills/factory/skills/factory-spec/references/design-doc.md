# The design doc (design-doc path only)

Write one only when the work spans repos or features and needs the owner's sign-off: the doc's
merge is what fires the sign-off rail where the factory runs one. Everything
testable lives in the OpenSpec change; the doc links to it and carries what the owner decides.

One file, in the design folder (`docs/design/` unless the repo's instructions name another), named `<YYYY-MM-DD>-<feature>.md`, in the repo that owns the
surface. Keep it short: the change holds the detail.

```markdown
# <Feature: the outcome>

Status: <draft | clarify answered <date> | signed off <date>>. Owner: <who signs off>.
Repos touched: ... Change: openspec/changes/<id>

## §Spec
**User stories** (P1 = the demoable core, P2 = expected, P3 = nice to have):
- [P1] As a <user>, I can <capability>, so that <outcome>.
**Functional requirements** (numbered, each independently testable; the change's requirements
carry the scenarios):
- FR-1: The system MUST <observable behaviour>.
**Edge cases**: zero or empty, the permission boundary, partial failure, retry, stale data.
**Success criteria**: measurable statements about the live system, never "works correctly".
**Out of scope**: explicit bullets.

## §Open questions
- Qn — <question>? A) <option — consequence> B) <option — consequence> Default: <letter> — <why safe>
(Answers fold back into §Spec marked `revised <date> — authoritative`.)

## §Plan
The how: architecture and touched surfaces. Name the paths that need a stricter review or the
owner's merge, migrations and their apply step, deploy legs, and what must not be contradicted.

## §Security, multi-tenancy and modularity
**Security**: where secrets live (references only, never values in rows, cards, logs or pages); who
can change what and where that is enforced; transport; what is recorded.
**Multi-tenancy**: which workspace owns every new row, key, route and secret; where isolation is
enforced (in the data layer, never the page alone); how resolution can never return another
tenant's data.
**Modularity**: which domains this touches; the interface verbs; the first provider; how a second
provider plugs in (a new adapter, not edits to callers).

## §Supersedes
- <card key> — replaced by <survivor card or slice>. Retired: `<path or doc>`.
(The slicing step cancels the named cards and proposes the ones that only cite a retired path.)

## §Slices (filed only after sign-off)
1. <repo>: <slice outcome>. (FR-ids)
```

The three security questions are not optional, even when only the first provider is built. An
internal-only design answers them for its own surface (its credentials, the workspaces it serves,
the seam that lets one runtime or tool be swapped).
