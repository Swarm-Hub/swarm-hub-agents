# Holds, the overlap check and filing (shared by factory-intake and factory-spec)

This file is byte-identical in both skills' `references/` folders, and a test fails when the two
differ. Intake and spec read the same rules here, so neither can handle a hold, an overlap or a
filing differently. Change it in both.

## Three ways to make work wait

| Wait | Use | Who reads it |
| --- | --- | --- |
| A **card** that waits for a condition | `<!-- backlog-hold: <condition> (<who>, <date>) -->` on a line of its own, card filed in the backlog state | the lift rail, the claim gate |
| A card that waits for **real work** that must land first | a `blockedBy` relation | the claim gate |
| A **group** of a feature that is not filed yet | `<!-- group-hold: <condition> (<who>, <date>) -->` on the group's checklist line in the parent card | `scripts/waves.py plan` and the rolling-wave rail |

Never a prose-only hold: no rail reads "keep in Backlog until X" or "Blocked by X".

* The condition of either marker names only card keys, dates (`YYYY-MM-DD`) and `owner/repo#N` pull
  requests joined by plain words (and, is, Done, merged, has passed). A wait that needs a judgement
  is a question for the owner, not a marker.
* A `backlog-hold` card is filed in the backlog state: the lift rail reads only that state.
* A `group-hold` stays on the checklist line until the condition is met; no card is filed for a
  held group, and the group's own `Needs:` line is untouched.
* Before filing each card, run `python3 ops/prose_hold.py check --description-file <draft>` (add
  `--has-blocked-by` when the card carries the relation). Exit 0 is clean; exit 1 means a prose
  hold, so add the marker or relation and run it again; exit 2 is a read or usage error, never a
  pass. With no shell, read the draft by the same rule.

## The overlap check

Run it before the request is read back and again immediately before filing. Three sources, all
live, each read through the platform MCP:

1. **The register** (`register_overlaps`), asked with the request's text, the repo and any paths.
   Record the answer's `mode` (`embedding+keyword`, or keyword-only with its reason); keyword-only
   is a valid answer. A refusal is "not read", never a retry with another Project. An agent on its
   own token records "not read (not offered to an agent)" and relies on the filing action's list.
   Keep the answer's `read_id`: it goes on every card filed from this check as `overlap_read`
   (see Filing). No `read_id` in the answer (not read, refused): send no `overlap_read`.
2. **The tracker** (`list` kind `work` with `orchestratorId`), in the Project's team, across every open state plus cards
   closed or cancelled in the last 30 days (`created_after`), by the request's key nouns.
3. **Open pull requests** (`list` kind `prs` with `orchestratorId`, open, per repo of the Project), by key nouns and, when
   the request names paths, by each open PR's diff. A PR with no card still counts.

Grade each hit **same**, **partly** or **related**. A same hit means extend that card or change
instead of filing a parallel one: point the requester at it and stop. Put the result in the card's
`## Overlap` section with a `Dedup key:` line. If a new hit appears at the second check, show it and
ask again; never file on the old result.

## Filing

* One `action_run` with `work_item.item.file` per card: `team` from `list` kind `options`, the
  description, `state`, `labels`, `repo` and `project` by name (a Linear team takes them; the
  `Labels:` line is only for a team whose tracker takes none), `blocked_by` for a blocking card, and a `request_key` so a retry files nothing. Send the
  register read's `read_id` as `overlap_read` (the read from the re-check immediately before filing),
  so the filing shows in `ops_read.register_overlap_reads`; it records the read only and changes no filing.
  Intake's `request_key` is the Dedup key; a feature's is the change id plus the group number.
* A person sees a preview and says yes before it runs. An agent's call its grants do not cover
  becomes an approval request, reported as waiting, never as filed.
* **Read each card back** (`get` kind `work` on the returned key) before the next one, and report it
  filed only when the read carries a tracker link and a state. Otherwise say the card is in the
  platform's store only, give its key and id, and stop filing.
* After filing, the earliest card with the same Dedup key survives; a later duplicate is closed,
  pointing at it.
