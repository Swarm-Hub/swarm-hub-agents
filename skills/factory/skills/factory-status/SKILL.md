---
name: factory-status
description: "Answer a factory status question now, from the systems of record, through the platform MCP's reads. Use when anyone asks 'what's happening', 'status', 'what's stuck', 'what needs me', or about one card, PR, CI run or seat, for the whole workspace or one Project: produces a dated report for one factory (its flow health and open incidents, 7-day spend with its price basis, open questions with those the asker may answer first, what waits in the factory and on which level, its programmes with their groups' states, its newest rulings, board counts, stuck cards, decisions waiting on the owner and the architect, PRs open, at the owner's gate and merged, the Project's gate mode, overlapping work, optional fleet) or a short sourced answer. Portable to any workspace on the platform. Read-only, on demand, never scheduled. Reached through the factory skill."
license: proprietary
compatibility: "Needs the platform MCP, the skill's only mode. Script path needs Python 3.9+ (stdlib; tzdata for non-UTC zones where the OS has none)."
metadata:
  version: "0.14.0"
  owner: swarm-code
  source: factory status skill, brought up to date with Projects, register and gate mode in factory suite B
---

# Factory status: read now, answer short

This skill runs when someone asks and answers from what it reads at that moment. It never runs on
a schedule and writes nothing: no memory, no file in a repository, no card, comment or message. It
never moves a card, merges, reviews, deploys or re-runs anything. If the answer needs an action,
name who acts and stop.

**Start-up check: once per session, before any other work.** Follow `references/startup-check.md` (the platform MCP is connected, and this plugin is the latest for the person's ring) and say its one line first.

## Mode

The `factory` skill hands you the connection. This skill has one mode, **MCP mode**: the platform
MCP in your tools. Run alone, check the same way; no MCP means **connect first**: tell the three cases apart (connected; set up but not signed in
or not enabled; not set up), say which one you found, give that case's steps, check again and
carry on with the person's original request, as `references/connect-platform-mcp.md` says. Never
fall back to anything remembered or to a settings file on disk, and never ask for a key or token in
the conversation.

Every figure comes from an MCP read of the settled factory (Factory, below), and the answer names
the read behind it:

| What | MCP read |
| --- | --- |
| The headline: agents by availability, cards by state, open approvals, the last 7 days' spend (`total_usd` with `metered_usd` and `subscription_usd`, its price basis on the line; `list_price_usd` only as "list price") | `workspace_overview` with `orchestratorId` |
| Flow health: the read's verdict, its areas, the reading's age and whether it is current, each signal with its description, and the factory's open incidents | `list` kind `flow_health` with `factory_id` set to the settled `orchestratorId` |
| Open incidents | `list` kind `incidents` with `factory_id` set to the settled `orchestratorId` and `open` true |
| Open questions: those the caller may answer, and the count of all | `list` kind `questions` with `orchestratorId`, once with `may_answer` true and once without |
| What waits in the factory, every kind, and the level each waits on (snapshot `waiting`) | `list` kind `factory_waiting` with `orchestratorId` |
| The factory's programmes in its order, each group's state and hold (snapshot `programmes`) | `list` kind `programmes` with `orchestratorId` |
| The factory's advisor: open proposals with their age, and whether it is on with its last run (snapshot `advisor`, keys `proposals` and `state`) | `list` kind `advisor_proposals` and `list` kind `advisor_state`, each with `orchestratorId` |
| Each role's scorecard, Planner and Verifier, with its age (snapshot `role_scorecards`) | `list` kind `role_scorecards` with `factory_id` set to the factory's id |
| The newest rulings: answered decisions and standing rulings with their reasons (snapshot `rulings`) | `list` kind `rulings` with `orchestratorId`, first page |
| Cards (board, waiting on the owner or architect) | `list` kind `work` with `orchestratorId`; one card: `get` kind `work` |
| Stuck cards | `list` kind `stuck_cards` with `orchestratorId` |
| Stuck runs | `list` kind `stuck_runs` with `orchestratorId` |
| Pull requests with their CI state | `list` kind `prs` with `orchestratorId`; one PR with each check and its verdicts: `get` kind `prs` |
| Review verdicts, marked at the PR's head or not | `list` kind `verdicts` with `orchestratorId` |
| Seats and their windows | `list` kind `quota` with `orchestratorId` |
| Routing decisions (why a card was or was not routed) | `list` kind `routing` with `orchestratorId` |
| Approvals waiting for a person | `list` kind `approvals` with `orchestratorId` |
| Overlapping work | `register_overlaps` (a person's sign-in) |

* **Name the read.** The report's snapshot carries `read_via`, one entry per source (for example
  `"prs": "list kind prs"`), and the report prints it as one `read via:` line. A short answer ends
  with the read in brackets: *"(get kind prs, 13:05)"*.
* **A failed read is not read.** When a read fails or is refused, leave that source out of the
  snapshot and put it under `unread` with the read and the error it returned
  (`{"source": "prs", "reason": "list kind prs failed: dependency_unavailable"}`). The report marks
  that section as not read. Never fill it from a guess, memory or another read.
* **Not offered is not read.** A read the MCP does not offer you (an agent is not offered the
  register, and some reads are a person's) is named under *Not read* with that reason.
* **Pass `state` with every `labels` filter.** `list` kind `work` (with `orchestratorId`) and
  `labels` alone returns closed cards too (`needs:owner` came back with three Canceled ones): ask
  once per open state, and keep only open cards.
* **`limit` is refused by `list` kinds `work` and `prs`** ("unknown input: limit") and the call is
  lost. Narrow those with `state`, `labels`, `created_after` or `days`, never `limit`, and always
  `orchestratorId`. Pass `limit` to another read only when its schema lists it.
* **Who holds a card is not read.** `list` kind `stuck_cards` (with `orchestratorId`) gives no
  holder today, so name "who holds a card" under *Not read*; never write "held by nobody" for a
  card whose holder was not read.
* **Flow health is healthy only when read.** A flow health, incidents or questions read that fails goes
  under *Not read* with its error; a reading the read gives as not current says so with its age, and a row
  with no verdict says it has none. Never call a factory healthy from a reading you did not get, and never
  work out a verdict of your own: the read gives it.
* The Project's gate mode, rule speed, the orchestrator's lease and a card's class have no
  MCP read yet: each is named under *Not read* when asked.

## Factory

The `factory` skill hands you the factory in one line beside the mode:
`Factory: <name> (orchestratorId <id>; from <source words>)`. Run alone, settle it the way that
skill's §1 does: the request, else a choice made earlier in this session, else the current
repository, else the only factory the person can reach; with none of those, list the factories and
ask which, reading nothing else first. A switch ("use factory X") is §1's too, and holds for this
session only. Pass the factory's id as `orchestratorId` on every read below that takes one: without
it a read answers for the whole workspace, which is not what was asked. Open every answer with
`Factory: <name> (workspace <name>; from <source words>)`; the first answer of a session adds how to
change it: `To change it, say "use factory <name>"; that holds for this session only.`

## Project scope

Ask which Project the question is about, or read it from the current repo, unless the asker wants
the whole workspace. For one Project, narrow the cards to that Project and the PRs to its repos;
the header names the Project. Read `register_overlaps` for the Project into `overlaps` (pairs of
cards, PRs or planned areas that touch the same ground) so "what's stuck" can say a card waits
behind overlapping work. When a read gives the Project's gate mode, put it in the snapshot as
`gate_mode`, in the settings' own words (who has to click before work lands); the report then
carries one `gate:` line. Never guess a mode the settings do not name. A register or policy that
cannot be read is named under *Not read*, never filled in.

## Two kinds of question

* **"What's happening / status / what's stuck / what needs me"** → the **report** (below).
* **"How is the flow / is anything stalled / any incidents"** for a factory → the **flow answer**
  (below), from the health read alone.
* **One object** (a card, a PR, CI on `main`, a seat, the orchestrator) → a **short answer**
  (the rules further down). Do not produce the whole report for a single-object question.

## The flow answer

Two reads, and no other: the one that settled the factory (from the current repository, `list` kind
`orchestrator_repo_factory`; none when the request or a choice named it) and the health read, `list` kind
`flow_health` with `factory_id` set to the settled `orchestratorId`. Its one row gives the verdict, the
areas, the reading's age (`age_minutes`), whether it is `current`, every signal with its title, unit,
window, area and meaning, and the factory's open incidents. Lead with the verdict and the reading's age,
then each area that is not ok, worst first, with the signals its verdict names: title, value in its unit,
threshold and the items it names (pull requests as `owner/repo#n`, cards by key, never a title); then
the signals not applicable with their reasons, the open incidents, and the reads. Titles, units and areas
are the reading's, so a signal this skill has never heard of is reported the same way. Script path: put
`factory`, the row as `flow_health` (its open incidents as the row's `incidents`) and `unread` in a
snapshot and run `python3 scripts/status.py flow --snapshot <file>`; tool-only, write the same lines from
`references/sections.md` ("The flow answer").

* **The read fails** (or answers not found): say `flow health could not be read (<the read's error>)`,
  and that the factory is not reported healthy. Never answer from the report's other sources, memory or
  an earlier reading.
* **Not current is not healthy.** When the row says `current` false, say the reading is not current and
  how old it is, whatever verdict it carries. A row with no `verdict` is reported as having none.
  Neither is ever called healthy, and the skill never works out a verdict or a staleness of its own.

## The report

Gather a snapshot of every source now (`references/gather.md` says which read gives what),
then produce the report that `references/sections.md` specifies. Two paths, one output:

1. **Script path** (the agent can run code: Claude Code, OpenCode, a coding agent). Write the
   snapshot JSON to a scratch file outside any repository and run
   `python3 scripts/status.py render --snapshot <file>`. It renders with the built-in defaults,
   overlaid by the snapshot's optional `settings` (the person's timezone, a threshold they name);
   the snapshot's `workspace` names the header. Show its output as is. Exit 2 means the snapshot or
   its settings are malformed: report the message.
2. **Tool-only path** (no code execution). Read the same sources through the same tools and write
   the report yourself, following `references/sections.md` line for line: the same sections, order,
   definitions, line shapes and cap.

For the settled factory the report gives its flow health and open incidents, its spend over the last
7 days with the price basis on the cost line, and the open questions the caller may answer, listed before
the count of all its open questions; then what waits in the factory with the level each waits on, its
programmes with each group's state and its held groups, and its newest five rulings with their reasons; then one Advisor line: how many
proposals are open and the oldest's age, and the last run's time and outcome, or that the advisor is off; then one line per role scorecard (headline, people's figure beside the planner's, any flagged measure by name, and "not current" when older than a day), and no line for a factory with none. A scorecard is a record: nothing here opens an incident or sends a notice. A
factory's snapshot that lacks any of these names it under *Not read*. Those last four read the platform,
not the tracker, so a workspace whose cards the platform alone holds gets them too. A factory the person
has no level on answers not found: say "There is no such factory." and report nothing else.

The `factory` skill's check-in renders here too: `python3 scripts/status.py checkin --snapshot <file>`
(`references/sections.md`, "The check-in").

The snapshot's `factory` (`name`, `workspace`, `source`, and `first: true` on the session's first
answer) gives the report its first line, `Factory: <name> (workspace <name>; from <source words>)`,
and on the first answer the line that says how to change it. **All factories:** read each factory
separately, each read with its own `orchestratorId`, and put one snapshot per factory in
`factories`; the report gives one section per factory with its own counts and cost, and never a
figure added across them. A snapshot with both `factories` and top-level sources is refused.

Either way the report starts with `as of <now>` in the person's timezone (UTC unless they give one), stays within `token_cap`,
names any source it could not read under *Not read* instead of guessing, and is followed by one or
two sentences on what needs the asker, if anything.

## Which source answers a single-object question

| Question about | Ask | Not this |
| --- | --- | --- |
| A card: state, delegate, labels, blockers, comments | `get` kind `work` | a PR title, a chat message, a status file |
| A PR: open or merged, draft or ready, CI, review verdict, mergeable | `get` kind `prs` (each check and its verdicts) | the card's column, which is derived from the PR and can lag it |
| Merge readiness of a PR | `get` kind `prs` for the verdict and checks; `get` kind `work` for the card's column | either alone |
| A seat: capped, its windows | `list` kind `quota` with `orchestratorId` | a log line or a guess from commit times |
| Why a card was or was not routed | `list` kind `routing` with `orchestratorId` | a guess from the card's labels |
| The factory's flow: a stall, a breach, an incident | `list` kind `flow_health` with `factory_id` (the flow answer above) | time since the last merge or review, or a ledger query of your own |
| CI on `main`, the orchestrator's lease, how fast the rules are, a card's class | no MCP read yet: say so under *Not read* | log lines, a ledger row, or the class label alone |

When two sources disagree, say so and give both. Do not average them. A card that reads *In Review*
over a merged PR, or *Awaiting Merge* over a red check, is a finding, not an error in your answer.

## Rules

1. **Read live, every time.** Nothing in this skill, in memory, in an earlier answer in the same
   conversation or in a handover file is a status. Query again, even for something you checked a
   minute ago. If a source cannot be read, say which one and answer with what you have, marked
   unconfirmed. Never fill the gap from memory.
2. **Local time.** Give every time in the person's timezone, with the date when it is not today
   (`14:20 today`, `Tue 6 Oct 09:05`). Convert the APIs' UTC timestamps before quoting them.
   Durations are fine on their own (`open 3 h`).
3. **Single-object answers: one to three sentences, source named.** Lead with the answer, then
   where it came from: *"ACME-42 is In Review; its PR web#311 is ready with CI green and no
   verdict yet (get kind work, get kind prs, 13:05)."* No tables or process narration unless asked.
4. **Stuck means waiting on whom.** If something is not moving, name the one party it waits on: a
   reviewer (no verdict at the PR's head), a builder (rework in flight), the merge step (verdict
   in, checks pending), the owner (a merge click or an `owner_label` decision), the architect
   (`architect_label`), a red check nobody has picked up, or nobody (no delegate, not routed).
   "It is stuck" with no name is not an answer. If you cannot tell, say what you checked.
5. **Verdicts at the current head only.** Quote a PR's review verdict only from a review or
   comment at the current head commit; a verdict on an older commit is stale and you say so.
6. **State, never promise.** Do not predict a merge or a finish time. Say what is true now and
   what the next step is.
7. **Questions that are really requests.** If the person wants something filed, changed or
   unstuck, answer the status part and hand off: new work goes through the intake skill
   (`factory-intake`) where there is one; something stuck that needs a fix goes to
   `factory-troubleshoot`; anything that needs a human action is named, not done.
8. **Identifiers.** Quote at most the card the answer is about as a plain id in text you write to a
   card or PR; any other id is written with a non-breaking hyphen (U+2011) so nothing links or
   closes it. Refer to a PR as `owner/repo#n`.

## Quick reads

* A card: `get` kind `work` by key, with state, delegate, labels, blocked-by and the latest few
  comments. Read comments filtered by time, never a positional first-N window.
* A PR, its checks and its verdicts: `get` kind `prs`. Which PRs belong to a card: `list` kind `prs`
  with `card` and `orchestratorId`.
* A rework or rebase card attached to a PR is why a card reads In Progress while its PR is open;
  say that rather than calling it inconsistent.

Test: `python3 -m unittest discover -s tests` (or `python3 -m pytest tests`) from this folder
renders the fixture pair in `tests/fixtures/` and compares it with the expected report, renders the
flow answer from `tests/fixtures/flow-snapshot.json`, and the check-in from `tests/fixtures/checkin-snapshot.json`.
