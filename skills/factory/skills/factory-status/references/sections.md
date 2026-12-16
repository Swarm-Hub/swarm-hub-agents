# The status report: the section spec

`scripts/status.py render` (and `flow`, the flow answer below) implements this file, and an agent without code execution writes the
same report from it by hand. When the two disagree, the script and its tests are right and this
file is the bug.

## Inputs

A snapshot read **now**, with its optional `settings` (the keys of `DEFAULTS` in `scripts/status.py`):

| Source | Required | What to read |
| --- | --- | --- |
| `cards` | yes | the Project's (or workspace's) cards in every open state, plus cards closed inside `merge_window_hours`: `id`, `title`, `state`, `state_type` (Linear's `backlog`/`unstarted`/`started`/`completed`/`canceled`) when you have it, `delegate` (or assignee), `labels`, `updated_at` |
| `prs` | yes | each of the Project's repos' open PRs, plus PRs merged inside `merge_window_hours`: `repo`, `number`, `title`, `state` (`open`/`merged`), `draft`, `card` (the card key it names), `labels`, `review_requests` (logins), `updated_at`, `merged_at` |
| `incidents` | yes with `factory`; else when the settings name `incidents` | the open ones: a flow incident's `id`, `signal`, `opened_at`, `acknowledged_at`; another tracker's `id`, `title`, `opened_at` |
| `factory` | yes, for a factory skill's answer | the settled factory: `name`, `workspace`, `source` (`request`, `choice`, `repository` or `only`), and `first: true` on the session's first answer |
| `flow_health` | yes with `factory` | the factory's row of the health read, as the read gives it: `evaluated_at`, `age_minutes`, `current`, `silence_limit_minutes`, `verdict` (`state`, `signals`, `not_applicable`; `null` when the row has none), `areas` (each area's verdict), `signals` (the reading document: each signal's name mapped to its entry with `title`, `unit`, `area`, `state`, `value`, `threshold`, `refs`, `unknown_sources`, `reason`), and `incidents` (the factory's open incidents the row carries) |
| `cost` | yes with `factory` | one period's `total_usd`, `metered_usd`, `subscription_usd`, `list_price_usd`, `subscription_other_currencies`, and `period`: `7d` for a factory's report, `today` when omitted |
| `questions` | yes with `factory` | `open` (the count of every open question of the factory) and `may_answer` (those the caller may answer: `label`, `card` `key`, `question`, `answer_role`, `opened_at`, `due_at`) |
| `gate_mode` | when the gate mode was read | one line, the Project's gate mode in the settings' own words |
| `overlaps` | when the register was read | pairs of cards, PRs or planned areas on the same ground: `a`, `b`, `note` |
| `fleet` | when the settings name `fleet` | `seats` (`name`, `status`: available/capped/disabled, `quota_5h`, `quota_week` as %), `rail_errors` (`at`, `rail`, `message`) |
| `rule_speed` | when the settings name `rules` | `rules` (`rule`, `mode`: pass/shadow/events, `actions`, `median_s`, `p95_s` over 7 days, `target_s`; times null when the rule did not act), `background_share_pct` (the share of actions found only by the background check; those actions are left out of the times) |
| `parked` | when the settings name `rules` | items the runner parked after five failures: `item`, `rule`, `reason`, `parked_at` |

A source you could not read is **left out and named**, with the reason, under *Not read*. Never
fill it from memory or an earlier answer. A snapshot with `factory` that lacks `flow_health`,
`incidents`, `cost` or `questions` names each under *Not read* (`<source>: not in the snapshot; not read`).

## Definitions

* **Open card:** its `state_type` is not `completed`/`canceled`; without a type, its state is not
  in `closed_states`.
* **Active card:** `state_type` `unstarted` or `started`; without a type, its state is in
  `active_states`. Backlog is open but not active.
* **Stuck:** an active card whose `updated_at` is older than `stuck_hours`.
* **At the owner's gate:** an open, non-draft PR that requests the `owner`'s review, or that
  carries (or whose card carries) one of `owner_gate_labels`.
* **Window:** `merge_window_hours` back from now; it bounds merges, closed-card counts and rail errors.

## The report, in this order

First line (never trimmed), when the snapshot carries `factory`:
`Factory: <name> (workspace <workspace>; from <your request|your choice|this repository|your only factory>)`,
the source words for `request`, `choice`, `repository` and `only`. With `first: true`, the next line is
`To change it, say "use factory <name>"; that holds for this session only.`

Header: `Factory status — <name> — as of <Day D Mon YYYY HH:MM TZ>`, in the settings' `timezone` (default UTC).
Times below are `HH:MM` when today (local), `Day D Mon HH:MM` otherwise.

1. **Board** (never trimmed):
   when the snapshot carries `flow_health` and it is not under *Not read*, first the flow answer's first
   line (below, "The flow answer"): the read's verdict and the reading's age, the same words. A flow
   health under *Not read* gets no line, so it is never reported as healthy; then
   `cards: <state> <n> · …` open cards per state in `state_order` (others after, alphabetically),
   then closed ones as `Done <n> in <window> h`; and
   `PRs: <n> open (<d> draft) · <g> at the owner's gate · <m> merged in <window> h`; and, when
   the snapshot carries a `gate_mode`, `gate: <gate_mode>`; and, when the snapshot carries
   `cost`, `cost <today|7 d>: $<total_usd> (API $<metered_usd>, subscriptions $<subscription_usd>) ·
   basis: money spent, API cost plus subscription share, USD · list price $<list_price_usd>`, two
   decimals; the period is the cost's `period` (`7d` reads `7 d`); `total_usd` is the money spent, first,
   and the basis says so on the line; with `subscription_other_currencies`, the basis adds
   ` (<currencies> subscriptions left out, not converted)`; `list_price_usd` is LiteLLM's
   price for the same tokens, so it is always written "list price", never as spend; a figure the read
   did not give is left out; and, when the snapshot carries
   `read_via`, one `read via: <source> ← <read> · …` line naming the read behind each source that
   was read (sources in name order; a source under *Not read* is left out of it).
2. **Not read (answer is partial)** (never trimmed; only when a source is missing).
3. **Incidents open** (when `incidents` was read): a flow incident as
   `<signal> — open since <time>, acknowledged <time>|not acknowledged`, another tracker's as
   `<id> <title> — open since <time>`, oldest first. Incidents under *Not read* get no section, never `none`.
3a. **Open questions you may answer** (when `questions` was read): `<card> <label>: <question> —
   <answer_role> level, open <age>, due <time>`, oldest first, then the last line, never trimmed,
   `open questions: <open> in all, <n> you may answer`. With none to answer, `Open questions you may
   answer: none` and the same count line. Questions under *Not read* get no section and no count.
4. **Waiting on the owner (`owner_label`)**: open cards with the label,
   `<id> <title> (<state>, <delegate or "no delegate">) — last update <time>`, oldest first.
5. **Waiting on the architect (`architect_label`)**: the same shape.
6. **Stuck (no update for `stuck_hours` h)**: `<id> <title> — <state> <age>, held by <delegate or "nobody">`, oldest first.
7. **PRs at the owner's gate**: `<repo>#<n> <title> (<card>) — waiting <age since updated_at>`.
8. **Overlapping work** (when `register` is set): `<a> and <b> — <note>`, as the register lists them.
   Placed before Fleet; trimmed with the lower sections.
8a. **Rule speed (7 d)** (when `rules` is set): one line per rule in `shadow` or `events` mode,
   `<rule> events — median <m> s, 95th <p> s, target <t> s — inside|over` (inside when the 95th is
   at or under the target); a rule with no action shows `no actions in 7 d` and no figure, never
   `0 s`; a `shadow` rule shows `decides and records, does not act; no times`. When any rule is in
   `events`, a last line `found only by the background check: <n>%`, with
   `(events are being missed)` above 2%. With no rule in `shadow` or `events`, the one line
   `every rule runs in the serial pass; no times`. Shown only when `rule_speed` was read: an unread
   `rule_speed` is named under *Not read* and the section is left out, never filled in.
8a'. **Parked by the rules runner** (when `rules` is set): `<item> — <rule> failed: <reason>, parked <time>`,
   oldest first. This is also the answer to "what's stuck" for event-run rules. Shown only when
   `parked` was read; an unread `parked` is named under *Not read*, never printed as `none`.
8b. **Fleet** (when `fleet` is set): `seats: <status> <n> · …`, then one line per seat that is not
   available or is at 90% or more of either window, `<name> <status> (5h <x>%, week <y>%)`, then
   rail errors inside the window, newest first, `<time> rail <rail>: <message>`.
9. **Other open PRs**: `<repo>#<n> <title> (<card>) — draft|ready, updated <time>`.
10. **Merged in the last `<window>` h**: `<repo>#<n> <title> (<card>) — <time>`, newest first.

An empty section prints `<title>: none` so the reader knows it was checked. Ages read `45 min`,
`4 h`, or `3 d` from 48 h on.

## All factories

A snapshot with `factories` (one snapshot per factory, nothing else but `generated_at`,
`workspace`, `settings` and `first`) gives one report:
`Factory: all yours, <n> (workspace <workspace>; from your request)`, then, with `first: true`, the
line on how to change it, then for each factory in the order given a section headed
`== <name> ==` holding that factory's own report from its header down (its own board, cost and
lists, its own cap). No line adds, averages or compares figures across factories. A snapshot that
carries `factories` beside top-level sources (`cards`, `prs`, `cost`, …) is refused: two factories'
rows are never merged.

## The flow answer

`scripts/status.py flow` answers "how is this factory's flow" from the same snapshot's `factory`,
`flow_health` (the health read's row) and `unread` only; it reads no other source, and it works out no
verdict and no staleness of its own: `verdict`, `areas` and `current` are the read's. A signal's entry
carries its `title`, `unit`, `state`, `value`, `threshold`, `refs` (the items it names: `repo` and `pr`,
or a card `key`, with `age_min`; a per-stage signal adds `stage` and its own `state`) and, when unknown,
`unknown_sources`. A title or unit the entry does not carry is left out (the signal's name stands for a
missing title).

* The factory line, as in the report (no line on how to change it).
* The first line, by what the row says:
  * `current` true with a verdict: `flow health: <state> (<title>, …) · reading <time>, <age> old`, the
    titles of the signals the verdict names, then ` · <n> not applicable` when it lists any.
  * `current` not true: `flow health: not current, the reading is <age> old (<time>), past the
    <silence_limit_minutes>-minute silence limit; not reported healthy`, whatever verdict it carries; with
    no reading at all, `flow health: not current, the factory has no reading yet; not reported healthy`.
  * current with no verdict: `flow health: the read gives no verdict · reading <time>, <age> old; not
    reported healthy`.
* For a current reading with a verdict, each area whose verdict is not `ok`, worst first (`attention`,
  `unknown`, `paused`, then any other), as `- <area>: <state>`, and under it one line per signal its verdict
  names, `  - <title> <state>: <value> <unit> (threshold <threshold> <unit>) · <item> · <item> · <item> ·
  +<n> more`: at most three items, `<repo>#<pr> <age>` or `<key> (<stage>) <age>`, a per-stage signal
  naming only the stages not `ok`, an age in minutes under two hours; an unknown signal is `<title>
  unknown: no value, sources not fresh: <source>, …`. A row with no `areas` lists the verdict's signals
  the same way, under no area. Then `- not applicable: <title> (<reason>) · …` when the verdict lists any.
* When `flow_health` is under *Not read* or absent, instead:
  `flow health could not be read (<reason>); the factory is not reported healthy.` Never a verdict.
* `incidents open:` and one line per open incident the row carries, in the report's shape with the
  signal's title, oldest first, or `incidents open: none`; a row that carries no incidents gives
  `incidents open: not in the health read`, never `none`.
* Last, the reads and the time: `(list kind orchestrator_repo_factory, list kind flow_health, <time>)`,
  the first only when the repository settled the factory, leaving out a read that failed.

## The cap

At most `token_cap` tokens, estimated as characters ÷ 4. When over, drop items from the bottom of
the lowest-priority section first (10, then 9, … up to 3), and end a cut list with
`+N more (ask for the full list)`. The header, board and *Not read* lines, and the open questions'
count line, are never cut.

## After the report

The report is the answer to "what's happening". Follow it with one or two sentences naming what
needs the asker (their decisions, PRs at their gate), if anything. Anything more specific (one
card, one PR, why one thing is stuck) is a follow-up read, answered as `SKILL.md` describes.
