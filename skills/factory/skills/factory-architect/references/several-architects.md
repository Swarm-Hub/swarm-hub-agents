# Several architects at once

An architecture forum: several architects plan in parallel, and one **lead** (with the owner) gives
the ruling. The pass lease ([pass-lease.md](pass-lease.md)) already lets any number of sessions run
with one scheduling passes. This adds who may **rule**, a **proposal** for everyone else, and a
**ledger row** for every interactive session. Per-person identity and audit come from the platform's
MCP, not from here.

## Who rules: `FACTORY_ARCHITECT_RULERS`

First names, space-separated, compared case-insensitively. Empty or unbound: any architect rules
(today's behaviour), so no workgroup changes until it opts in. Bound: a session whose person is not
named **proposes**. `scripts/architects.py can-rule --person <name>` answers `rule` (exit 0) or
`propose` (exit 3); without `--rulers` it resolves `FACTORY_ARCHITECT_RULERS` the way every
binding resolves (the environment wins, else the workgroup's `bindings.env`), so a bound session
that omits the flag is still gated — and a binding that cannot be resolved fails closed to
`propose`. The role doc (`ROLE.md`) states the same rule: the mandate's "rule" is the
rulers' act, and everyone else's is "propose".

## The proposal

A comment on the card whose **first line** is exactly:

```
architect-proposal: card=<key> question=<id> by=<person> session=<session id>
```

then the ruling text as the author would have written it (lettered shape, letter first). A
proposal clears no label, sets no state and changes no description. `question` names what is being
decided (`q1`, a short slug), so two proposals on the same question are recognised as one.

* **Listed.** The lead's next pass lists every proposal no ruling has taken up
  (`open_proposals`), so nothing waits silently.
* **Side by side.** Two or more open proposals on one question are shown to the ruler together,
  each under its author and session (`side_by_side`). A later one never replaces an earlier one.
* **Converted.** A ruler's session writes the ruling from the chosen proposal (`convert`): its
  text, the letter first, `(proposed by <author>, ruled by <ruler>)`, and a line
  `architect-ruling: proposals=<id>,<id>` that takes every proposal on the question up. A person
  who may not rule gets an error, never a ruling (fail closed).

## Interactive sessions are logged

An interactive session writes **one ledger row per ruling, proposal or hand action**, marked
interactive and naming the person and the session. A hand action names its rail card, as the
holder's rows do; a ruling or proposal is exempt. It **never writes the living handover card**: the
holder is its only writer. The holder's pass reads the rows since its last pass and summarises
them in the daily comment (`summarise_interactive`).

## The contract the platform migration copies

Additive only: two functions on the existing hand-log ledger, no change to its columns that the
holder's own rows use. The function marks the row interactive itself, so a session cannot write an
unmarked row through it. `SECURITY DEFINER` lets the architect's read-only query role run them,
the only extra writes it can make, and only into the hand-log ledger. Each function sets
`search_path = ''` (every name schema-qualified) and checks that the caller belongs to `workspace`
before it writes or reads, failing closed otherwise, so no role can touch another workspace's rows.

A comment whose first line is the `architect-proposal:` marker is never read as a ruling, even
when its text quotes an `architect-ruling:` line, so a proposal cannot take itself off the list.

```sql
-- ops.architect_hand_log_interactive(workspace, kind, card, person, session, summary, rail_card)
--   kind in ('ruling', 'proposal', 'hand'); rail_card required when kind = 'hand';
--   inserts one ops.architect_hand_log row with interactive = true, person and session set.
-- ops.architect_hand_log_interactive_since(workspace, since timestamptz)
--   returns the interactive rows of that workspace after `since`:
--   (kind, card, person, session, summary, rail_card, interactive, created_at).
```
