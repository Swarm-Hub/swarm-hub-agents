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
| `waiting` | yes with `factory` | the factory's open items and the level each waits on, as `list` kind `factory_waiting` with `orchestratorId` gives them: `kind`, `id`, `title`, `card` `key`, `pr` (`repo`, `number`), `waits_on`, `opened_at`, `due_at`, `overdue` |
| `programmes` | yes with `factory` | the factory's programmes in the factory's order: `parent` (`key`, `title`), `approved`, and `groups` (`number`, `title`, `state`, `hold`, `card`) |
| `rulings` | yes with `factory` | the first page of the factory's rulings, newest first: a standing ruling's `kind` `ruling`, `text`, `reason`, `by`, `at`, `status` (`current` or `replaced`); an answered decision's `kind` `decision`, `card` `key`, `label`, `question`, `answer`, `answer_text`, `reason`, `by`, `by_default`, `at` |
| `advisor` | yes with `factory` | `proposals`: the rows of `list` kind `advisor_proposals` with `orchestratorId` as they come, open ones first then past ones, each with `state` and `age_seconds`; `state`: `list` kind `advisor_state` with `orchestratorId`: `enabled`, and `last_run` (the run's row: `ended_at`, `outcome`, …) or null |
| `role_scorecards` | yes with `factory` | the rows of `list` kind `role_scorecards` with `factory_id`: `template`, `roles`, `computed_at`, and `measures` (a map: `value`, `people`, `flag`, `unreadable` or `not_applicable` with `reason`); `[]` when the factory has none |
| `gate_mode` | when the gate mode was read | one line, the Project's gate mode in the settings' own words |
| `overlaps` | when the register was read | pairs of cards, PRs or planned areas on the same ground: `a`, `b`, `note` |
| `fleet` | when the settings name `fleet` | `seats` (`name`, `status`: available/capped/disabled, `quota_5h`, `quota_week` as %), `rail_errors` (`at`, `rail`, `message`) |
| `rule_speed` | when the settings name `rules` | `rules` (`rule`, `mode`: pass/shadow/events, `actions`, `median_s`, `p95_s` over 7 days, `target_s`; times null when the rule did not act), `background_share_pct` (the share of actions found only by the background check; those actions are left out of the times) |
| `parked` | when the settings name `rules` | items the runner parked after five failures: `item`, `rule`, `reason`, `parked_at` |

A source you could not read is **left out and named**, with the reason, under *Not read*. Never
fill it from memory or an earlier answer. A snapshot with `factory` that lacks `flow_health`,
`incidents`, `cost`, `questions`, `waiting`, `programmes`, `rulings`, `advisor` or `role_scorecards` names each under *Not read*
(`<source>: not in the snapshot; not read`). An `advisor` without its `state`, or on without its
`proposals`, is named too (`advisor: the state (advisor.state.get) is not in the snapshot; not read`,
`advisor: the proposals (advisor.proposals.list) are not in the snapshot; not read`), never `none open`. `waiting`, `programmes` and `rulings` read the platform,
not the tracker: a workspace whose cards the platform alone holds still gets their sections.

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
3b. **Waiting, by level** (when `waiting` was read): every open item of the factory,
   `<kind> <card or pr> <title> — waits on <waits_on>, open <age>[, overdue]`, oldest first; the card's
   key, else the pull request as `<repo>#<n>`; `overdue` only when the row says so.
3c. **Programmes** (when `programmes` was read): one line per programme in the factory's order,
   `<parent key> <parent title> — approved|not approved; groups: <state> <n> · …` (states in the order
   planned, held, filed, merged, then any other; none counted is left out), then each held group as its
   own line, `held: §<number> <hold>`.
3d. **Newest rulings** (when `rulings` was read): the newest five, `<when> <text> — <reason> (<who>)`,
   newest first. An answered decision's text is `<card> <label> <question> answered <letter> (<answer_text>)`;
   an empty reason reads `no reason given`; `<who>` is the read's `by`, or `by default` for a decision
   taken by default; a replaced ruling ends `, replaced`.
3e. **Advisor** (when `advisor` was read): one line, by case: advisor on with open proposals,
   `<n> open, the oldest <age>; last run <time>, <outcome>` (only rows whose `state` is `open` count; the
   oldest from their largest `age_seconds`, written in days from 48 h); on with none open,
   `none open; last run <time>, <outcome>` (`no run yet` when it never ran). `<time>` is the last run's
   `ended_at`, and `<outcome>` its value with `_` as spaces (`nothing to propose`); off, `the advisor is off`. Applying or dismissing is not done here.
3f. **Role scorecards** (when `role_scorecards` was read and has rows): one line per role,
   `<Role>: <headline> (people's <figure>); flagged: <measure names>`. The headline is the planner's
   `first_time_ship` (people's figure beside it, or `too few`) and the verifier's `settled_share`; a headline
   that is unreadable or not applicable says so with its reason. A card whose `computed_at` is more than a day
   old ends `; not current (computed <age> ago)`. No rows gives no line. A record only: no incident, no notice.
   Each of 3b to 3f under *Not read* gets no section, never `none`.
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

## The check-in

`scripts/status.py checkin` renders the factory skill's check-in (`references/check-in.md` of the
`factory` skill) from a snapshot of `factory`, `platform_url` (the portal address), `waiting` (the rows
of `list` kind `waiting` with `orchestratorId`), `questions` (the rows of `list` kind `questions` with
`orchestratorId` and `may_answer` true, for each question's `options` and `default_letter`),
`people_queue` (`"off"` when the waiting read was refused because the people queue is off), `answered`
and `unread`.

* The factory line (no line on how to change it).
* One numbered item per row, oldest first: `<n>. <kind> <card or pr> <title> — <level> level, open
  <age>, due <time>[, overdue]`, then, indented:
  * a `question`: its options as `<letter>) <text>`, the raiser's recommendation first (the option whose
    text says "(recommended)", else `default_letter`, marked `(recommended)`; else no mark, letter order),
    then `answer: a letter, and a reason if you like`;
  * a `task` (a row of kind `task`, or of kind `step` from a platform not yet renamed; both are shown as
    `task`): its `instructions` when the row carries them, `reopened: <detail>` when it has a `detail`,
    `closes with: <action>` when the row's `answer` names one, then `answer: done or cannot, with a note`;
  * every other kind: its `detail` when it has one, then `page: <platform_url><path>` for an answer
    that is a page, else `answered in the portal: <repo>#<n> on <card>; not here`. No answer is offered.
* Nothing waits: `Nothing waits on you in <factory>.`
* `people_queue` off: `The people queue is not switched on for this workspace, so only questions were
  read.`, then the questions as items (none: `No question is waiting on you.`).
* `waiting` not read for another reason: `what waits on you could not be read (<reason>); nothing is
  listed.`
* `answered` (what the person answered this session): `Read back:`, then per answer
  `Answered <letter> on <card> <label>[, reason kept: <reason>]` only when its `result` says `status`
  answered with that letter and the fresh `waiting` no longer lists it; `Closed task <title>: <outcome>[,
  note: <note>]` only when its `result` carries that `status` and the fresh read no longer lists it;
  `<card> <label> already answered <letter>; yours is kept as a comment only`; `refused: <the platform's
  words>; <item> is still open`; otherwise `not confirmed answered` (or `closed`).
* Last, the reads and the time: `(list kind waiting, list kind questions, <time>)`.

## The cap

At most `token_cap` tokens, estimated as characters ÷ 4. When over, drop items from the bottom of
the lowest-priority section first (10, then 9, … up to 3), and end a cut list with
`+N more (ask for the full list)`. The header, board and *Not read* lines, and the open questions'
count line, are never cut.

## After the report

The report is the answer to "what's happening". Follow it with one or two sentences naming what
needs the asker (their decisions, PRs at their gate), if anything. Anything more specific (one
card, one PR, why one thing is stuck) is a follow-up read, answered as `SKILL.md` describes.
