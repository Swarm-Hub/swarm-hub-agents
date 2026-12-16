# Label vocabulary for new factory cards

The names the factory's rails read. The tracker's own label list is the truth: before using a
label, check it exists in the Project's team. If one here is missing or renamed, use the live name and
say so in the card. Never create a label.

## Set on every card

| Label | Values | Meaning |
| --- | --- | --- |
| the repo label (the shape the team's labels use, for example `repo:web`) | one per repo the Project builds | Which repository the work lands in. **Exactly one.** It picks the clone the builder works in. A card that spans two repos is two cards. |
| `class:<name>` | `class:light`, `class:standard`, `class:heavy` | How capable a model the work needs: not size, not urgency. See below. Set by the orchestrator, not by intake. |

Also set the tracker **Project** to the one the repo belongs to (the Project you settled), in
the same create call. If no Project matches the repo, file without one and say so on the card;
never create a Project.

### Choosing the class

The block below is a copy of the factory's one card-class definition, `docs/ops/card-class-criteria.md`
(Version: 1) in the factory repo. Do not edit it here: change it there, raise its version and copy the
block back; `python3 ops/card_class_criteria.py check` fails when the two differ. Intake never sets
`class:frontier`.

<!-- card-class-criteria:begin -->
| Class | Work that |
|---|---|
| **Light** | Is mechanical. No judgement is needed: docs, config, a rename, a one-file change that follows the card line by line |
| **Standard** | Is well specified and bounded. The card names what changes and how to check it. No design choice is left to the builder |
| **Heavy** | Needs engineering judgement during the build: several parts change together, the card leaves choices open, the logic is hard, or the work touches risky ground |
| **Frontier** | Needs architecture-grade judgement, or follows a heavy attempt that failed. Set only by a person or by escalation (C3) |

**When unsure, choose the larger.** A class that is too low wastes a whole build and a review. A class that is
too high wastes some tokens.
<!-- card-class-criteria:end -->

When you state an estimate in the description, name the class you would pick and why; the
orchestrator sets the label.

## Set when it fits

| Label | Meaning |
| --- | --- |
| `type:bug` | A defect: it did work, or should have, and does not. |
| `type:infra` | Infrastructure, deployment, environment or tooling work. |
| `type:chore` | Housekeeping with no behaviour change. |
| `type:docs` | Documentation only. |
| `type:follow-up` | Non-blocking residue split off an earlier card. Defaults to Backlog. |

A feature has no type label of its own today; leave `type:` off rather than invent one. Never set
`type:review`: that marks a farmed PR-review tracking card the rails file themselves.

## Never set from intake

| Label | Why not |
| --- | --- |
| `model:*` | A pin to one exact model. Only a human pins, and a pin beats the class. If the requester asks for a model, relay the request in the card text and let the architect decide. |
| `component:*` | The rails derive the lane. |
| `tier:3`, `cost:*` | Evidence the rails and the architect read to route a card to the owner. State the fact in the card (it touches CI; it needs a paid plan) instead. |
| `needs:architect`, `needs:owner`, `gate:owner-merge` | The escalation ladder. A question label stops builders claiming the card. Only a rail or the orchestrator sets them. |
| `ops:hands` | "A human is doing this by hand; loops must not claim." Only the person doing it sets it. |

## Pinning to a seat or team

There is no `seat:` or `team:` label. A pin is the card's **delegate**. Delegate only when the
requester **named** the seat or team, and in the same update set the state to `Todo`: delegating
alone makes the tracker flip the card to In Progress with nothing building. A pinned card always
wins over automatic routing, so do not pin on a hunch. With no named seat, leave the delegate empty
and the router chooses.

## State when filing

| State | When |
| --- | --- |
| `Todo` | The card meets the standard and the requester wants it built now. |
| `Backlog` | A plan item, a later slice of a spec, or anything not ready to build. |

## Markers the rails and builders read in the description

Put each on its own line, spelled exactly:

* `Scope: <the files or paths the work touches>`: the declared scope decides the component lane and
  the overlap guard. Name the paths and, where known, the functions.
* `Deliverable: <what exists afterwards>`: also read as a declaration.
* `Spec: openspec/changes/<id> — <Requirement name>; <Requirement name>`: a card filed from an
  agreed spec. The builder reads the change and grades each scenario.
* `Standards: <the standards the Project names for this work>`: only when the Project policy gave
  some.
* `## Rulings`: a heading for answers the owner or architect has already given; builders treat
  it as authoritative.
* `## Overlap`: what the overlap check found (register, tracker, open PRs), the advice, and the
  `Dedup key:` line the tie-break reads.
* `Dupe check: <result>`: one line recording the duplicate search you ran (query and outcome).
* `<!-- backlog-hold: <condition> (<who>, <date>) -->`: a hold the rails obey (below).

## Holding a card

A card that must wait carries a `<!-- backlog-hold: <condition> (<who>, <date>) -->` line or a
`blockedBy` relation, **never a prose-only hold**. Nothing reads prose: a line such as "keep in
Backlog until X", "Blocked by X" or a `## Rulings` line that says "hold" stops no rail, so the
drip-feed promotes the card and a seat claims it whatever the line says.

* **The marker** is a line of its own (not inside a code fence or mid-sentence), for example
  `<!-- backlog-hold: WEB-12 is Done and 2026-12-01 has passed (requester, 2026-11-25) -->`. Write its condition only from card keys, dates (`YYYY-MM-DD`) and `owner/repo#N` pull
  requests joined by plain words (and, is, Done, merged, has passed): the lift rail removes the
  line once every condition it can check is met, so any other word ("and the owner says go", "or")
  is a hold it would silently drop. A hold that needs a judgement is a question for the owner or
  the architect, not a marker. The rails never promote or route a card carrying it. File the card
  in `Backlog`: the lift rail reads Backlog only, so a marker on a card filed in `Todo` never lifts.
* **A `blockedBy` relation** is for real active work that must land first, never to queue cards in
  order. The claim gate holds the card until the blocker is done.

Before filing, run the factory's check on the draft from a checkout of the factory repo:
`python3 ops/prose_hold.py check --description-file <draft>` (add `--has-blocked-by` when the card
will carry the relation). Exit 0 is clean; **exit 1 means a prose hold**: its JSON names each line
and, when the condition is checkable, the marker that replaces it. Add that marker or the relation,
or delete the line if it was not a hold, and run it again. Exit 2 is a read or usage error, never a
pass. With no shell, read the draft by the same rule before filing.

## Writing the card text (identifiers)

The tracker links every plain card key in a card or PR and closes it on merge. A card or PR carries
exactly one ASCII id, the card it completes. Write any other card id with U+2011 (a non-breaking
hyphen), and never write "fixes <id>".
