# From a change to cards

## Analyze (before any card is filed)

Run every check; each takes minutes, a rework takes days.

1. **Coverage.** Every scenario under every requirement maps to exactly one `tasks.md` group. A
   scenario no group cites is either cut from the spec or given a group. (Cards are filed per wave,
   so coverage is checked on the groups, not on the cards filed so far.)
2. **Independence, not size.** A group is the largest piece that can merge on its own. Split only
   for another repo, for work that can run at the same time on other files, or for a real wait.
3. **No shared surface.** Two groups that touch the same file, function, table or migration are one
   group, unless a real wait separates them: then a `Needs:` line orders them.
4. **Live deferrals.** Any "later", "follow-up" or "out of scope" line in a card names the card or
   change that picks it up.
5. **Controls delivered.** Each control the design's security, tenancy and modularity answers name
   is delivered by some card.
6. **Order.** Use the tracker's blocked-by relation only for real work that must land first, never
   to queue cards. A phased epic is a parent plus blocked-by children, never one card that the first
   PR auto-closes and the tail is orphaned from. Any other wait is a `backlog-hold` marker (below),
   never prose.

7. **Supersedes.** Read the design's `§Supersedes` / `Existing cards` section and search the open
   cards for the paths and docs it lists as retired (`ops/design_supersede.py`). A card the
   design names is cancelled in the same step with its survivor named; a card found only by search is
   listed in one comment on the feature parent for the architect's yes. Filing the slices leaves no
   open card the design names as superseded.

8. **Design check.** Read each card against the design it cites, requirement by requirement. A card
   that narrows, drops or contradicts a requirement (tenancy, security, modularity, anything) needs a
   recorded ruling for it, or it is reworked before filing.

## Rolling waves

The spec is written in full and up front; the cards are not. Cards filed weeks ahead go stale as
earlier slices change the code, chains wait one link at a time, and the board hides what is ready.

* **The map.** `tasks.md` groups are the milestones. Under each group heading, a `Needs: 1, 3` line
  lists its real prerequisites (group numbers; `none` or no line means none) and a `Touches:` line
  its surfaces (files, functions, tables, migrations), which is what Analyze 3 compares. Every
  group has a `Touches:` line: a group without one is never held back for a shared surface.
* **spec-kit phases.** In a spec-kit `tasks.md` a phase is the group, as spec-kit wrote it: Analyze
  2 and 3 order phases and never merge or split one. Setup and Foundational go
  first, because they block every story; then the user-story phases in priority order (P1, P2,
  ...), and stories spec-kit marks `[P]` can share a wave; a closing phase (Polish) waits for every
  story. The parent lists every phase with its task ids, and a wave card names its own
  (`T012–T018`) and carries `Spec: specs/<NNN-feature>`.
* **The parent card** is the feature's map. Its description lists every group as one checklist
  line (`- [ ] 4. Group title`): a placeholder with no acceptance criteria yet. No child card is
  filed for a placeholder. The parent is ticked as groups merge. It also carries the `Project:`,
  `Factory:` and `Spec framework: <framework> (from <source>)` lines from the read-back. It
  also carries a `wave_size: N` line, the value it resolved, which the rolling-wave rail reads.
  A group the owner wants to wait carries `<!-- group-hold: <condition> (<who>, <date>) -->` on
  its checklist line (`holds-and-filing.md`); `waves.py plan --parent` skips it and says why.
  **Once the parent is filed it is also written as a programme record**: `programmes.programme.write`
  with `orchestrator_id`, `parent`, `spec`, `wave_size` and every group (`number`, `title`, `needs`,
  `hold` where a marker stands). Wave cards are filed with `programme` and `group`, so the platform
  marks the group filed and writes this checklist; the skill stops hand-ticking it. Next wave plans
  from the record (`waves.py plan --record`); a parent with no record files nothing.
* **The first wave.** File only groups whose prerequisites are all merged (or that have none), and
  never more than `wave_size` open children per feature (default 3; `all` files every ready group
  at once). It resolves like the spec framework: the Project's own value, then its factory's, then
  the workspace's. A group that shares a surface with an open child waits.
* **Detailed just in time.** A wave card is written against current `main` at the moment it is
  filed: re-read the files and functions it touches, then state the deliverable, the check and what
  is out of scope. Cards in the spec itself carry no detail beyond the group.
* **Next wave.** `next wave <feature parent>` reads the checklist and the merged children, files
  the next ready groups up to `wave_size` open children, detailed against current `main`, and
  ticks the parent.
* **Refresh.** A card filed before its wave (a Backlog placeholder from an earlier feature) is
  re-read by `refresh <card>` against current `main` before it moves to the ready state, and its
  description is rewritten where the code has moved. Spec revisions go in the description, never in
  a comment.
* **The helper.** `scripts/waves.py` does the arithmetic (`plan`, `checklist`, `stale`); a run
  without a shell does the same by reading.

## The card

Hold every card to the intake standard (`factory-intake`), plus:

* **Title: the outcome and the repo.** "Board page shows an Export action (web)", not "update board".
* **The `Spec:` line** on a line of its own, exactly as `SKILL.md` gives it.
* **A `Design check:` line** on a line of its own: `Design check: matches`, `Design check: differs: <what>, ruled by <the ruling>`,
  or `Design check: none cited`.
* **Detailed against current `main`**: the files and functions it touches, re-read when it is filed.
* **The requirement names it delivers** and their scenarios as its acceptance criteria, named, not
  rewritten.
* **Its own deliverable and check**: the command or test that proves this card's slice.
* **Explicit out of scope**, including the other cards' slices.
* **A pointer to prior work** when an earlier attempt or branch exists.
* **Labels and project**: one repo label, in the shape the team's live labels use, and the project.
  Routing labels (size, model) are the dispatcher's.
* **References to other cards** with a non-breaking hyphen (U+2011), so a merge does not auto-close
  them.

File cards in the backlog state when the change or design doc waits on sign-off; the ready state
only once the change is on the default branch.

## Holds

A card that must wait carries a `<!-- backlog-hold: <condition> (<who>, <date>) -->` line or a
`blockedBy` relation, **never a prose-only hold**. A line such as
"keep in Backlog until the first slice lands" or "Blocked by the first slice" is read by no rail:
the drip-feed promotes the card and a seat claims it anyway.

* **The marker** is a line of its own. Its condition names only card keys, dates (`YYYY-MM-DD`) and
  `owner/repo#N` pull requests joined by plain words (and, is, Done, merged, has passed), because
  the lift rail removes the line once every condition it can check is met. A wait that needs a
  judgement is a question for the owner or the architect, not a marker. File a held card in the
  backlog state: the lift rail reads only that state.
* **A `blockedBy` relation** is for real work that must land first (Analyze, item 6).

Before filing each card, run the factory's check on its draft description from a checkout of the
factory repo: `python3 ops/prose_hold.py check --description-file <draft>` (add
`--has-blocked-by` when the card will carry the relation). Exit 0 is clean; **exit 1 means a
prose hold**: its JSON names each line and, when the condition is checkable, the marker that
replaces it. Add the marker or the relation, or delete the line if it was not a hold, and run it
again. Exit 2 is a read or usage error, never a pass. With no shell, read the draft by the same
rule.

## Converge (after the last card merges)

1. Archive the change (`openspec-archive-change`), so `openspec/specs/` records the behaviour.
2. Regenerate the requirements as a checklist and tick each scenario against the **live** system,
   not CI: merged is not deployed.
3. File each unticked scenario as a gap card, verbatim.
