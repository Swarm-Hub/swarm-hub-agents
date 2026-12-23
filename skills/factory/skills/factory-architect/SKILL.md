---
name: factory-architect
description: "Start this session as a workgroup's factory architect: load the role, the pass procedure and the latest handover from the workgroup's docs, read the living handover card in Linear and recall the workgroup's Hindsight bank, then run the first live pass and keep the pass cadence. Every workgroup value (repos, docs, handover card, Supabase project, memory bank, Linear team, owner) comes from the FACTORY_ARCHITECT_* bindings, never from this text. Use when the owner says 'start as the architect' or invokes /factory-architect."
license: proprietary
compatibility: "Needs a shell with git, Python 3.9+ (stdlib) for scripts/bindings.py, and read access to Linear, the workgroup's Supabase project (read-only save the pass lease and the hand-log ledger rows), its Hindsight bank and GitHub. A chat runtime with no shell reads the bindings from its environment or the workgroup's bindings file by hand."
metadata:
  version: "0.18.14"
  source: the workgroup-neutral architect role
---

# Start as the workgroup's architect

The architect keeps a workgroup's factory flowing: it reads the factory's live state on a
cadence, writes the rulings and hand actions the role allows, and hands over to the next session.
This skill starts the session and hands over. The role itself (mandate, what may be written, the
guardrails, the pass and its query set) lives in the **workgroup's role docs**, read by path, and
binds every step below.

## The bindings: every workgroup value

Nothing in this text names a workgroup. Each value below comes from the environment the harness
gives the session, or from the workgroup's bindings file (plain `KEY=value` lines: values only, no
secrets, no rules). The file is the one `FACTORY_ARCHITECT_BINDINGS` names; otherwise it is
`bindings.env` in the docs folder (`FACTORY_ARCHITECT_DOCS_DIR`, default `docs/architect`) of the
checkout you started in. The skill ships no workgroup's file: `bindings/example.env` is the template
to copy there, with a placeholder for every binding. The environment wins over the file. Until 0.3.0, every `CODE_ARCHITECT_*` name (from before the
rename) is still read as an alias, and the new name wins.

| Binding | What it is |
| --- | --- |
| `FACTORY_ARCHITECT_WORKGROUP` | the workgroup's name |
| `FACTORY_ARCHITECT_OWNER` | the human the architect reports to (first name) |
| `FACTORY_ARCHITECT_AGENTS_REPO` | `owner/repo` the skill is published from; optional, informational: no step reads it |
| `FACTORY_ARCHITECT_DOCS_REPO` | `owner/repo` holding the role docs |
| `FACTORY_ARCHITECT_DOCS_DIR` | the role docs folder in that repo (holds `ROLE.md`, `PASS.md`, the handovers) |
| `FACTORY_ARCHITECT_ENTRY_DOC` | the factory's operator entry doc in that repo; optional |
| `FACTORY_ARCHITECT_REPOS` | the workgroup's target repos, `owner/repo`, space-separated |
| `FACTORY_ARCHITECT_LINEAR_TEAM` | the Linear team key the factory's cards live in |
| `FACTORY_ARCHITECT_HANDOVER_CARD` | the living handover card's key |
| `FACTORY_ARCHITECT_SUPABASE_PROJECT` | the Supabase project ref the pass queries, read-only save the pass lease and the hand-log ledger rows |
| `FACTORY_ARCHITECT_MEMORY_BANK` | the Hindsight bank |
| `FACTORY_ARCHITECT_TEAM_TAG` | the bank's team tag; default `team:<bank>` |
| `FACTORY_ARCHITECT_TIMEZONE` | the owner's time zone; every time is quoted in it |
| `FACTORY_ARCHITECT_PASS_CRON` | the terminal pass schedule; default `7 * * * *` |
| `FACTORY_ARCHITECT_SSH_HOSTS` | `user@host` boxes reachable over SSH, space-separated; optional |
| `FACTORY_ARCHITECT_RULERS` | who may **rule** on a card: first names, space-separated (the lead architect and the owner); every other architect session proposes. Optional; unbound, any architect rules |
| `FACTORY_ARCHITECT_FACTORY` | the factory the pass watches: its id on the platform (the `orchestratorId` / `factory_id` the MCP's flow health reads name). Optional; unbound, every factory row the flow health read returns for the workgroup |

Resolve them first: `python3 scripts/bindings.py check` (in this skill's folder) prints each value,
or names every missing one and exits 1. A missing required binding stops the session: report which
and wait for `${FACTORY_ARCHITECT_OWNER}`. `python3 scripts/bindings.py render SKILL.md` prints this
text with the values filled in. Doc paths below are relative to a clean clone of
`${FACTORY_ARCHITECT_DOCS_REPO}`.

Everything the role needs is in the docs repo, one Linear card and the read-only services. Nothing
depends on a chat thread or a file on one machine. Work from a clean clone at `origin/main`.

## Starting on a laptop

No development setup is assumed. In a terminal:

1. `cd` to your checkout of `${FACTORY_ARCHITECT_DOCS_REPO}` — the one you edit in, **not** a clone a
   loop owns (a loop cleans its clone after every cycle).
2. `git fetch origin && git checkout main && git pull` — the docs below are read from this fresh
   `main`, never from whatever the checkout held before.
3. Run `claude`.
4. Type `/factory-architect`.

## Step 0: confirm this is the latest published version (the start-up check)

**This copy is version 0.18.14.** Before step 1, run `references/startup-check.md`, the same step every
factory skill runs: the platform MCP is connected, and this plugin is the latest for the ring the
person is on (`get` kind `release`). Put its one line first in your first message to
`${FACTORY_ARCHITECT_OWNER}`: the owner relies on it to know every runtime runs the latest skill, so
never skip it and never report ✓ without reading both versions.

* Latest or ahead of the ring: carry on.
* Behind (`⚠ factory is behind your ring: ...`): give the update step for this runtime, then **stop and
  wait for the owner** before step 1.
* Not readable (`UNVERIFIED (<reason>)`): carry on, and put that line first as it stands, with the real reason.

Compare by hand with the file's rules, or run `python3 scripts/version_check.py --channel ring
--running 0.18.14 --file -` with the `get` answer on stdin (`--unreadable "<reason>"` when the call failed).

## Interactive mode: `/factory-architect interactive`

The argument `interactive` (or `--no-schedule`) starts a session with every capability below except
the schedule. It **never takes the pass lease, schedules nothing and never writes the living handover
card**, even when the lease is free, so it cannot starve a session that schedules passes. It **logs**
one interactive ledger row per ruling, proposal or hand action (below; with no ledger function yet, it puts the row and
`interactive ledger not deployed` in the touched card's comment). Steps 1–6 and 8 run as written, with these changes:

* Step 6 puts this line in the first message, after the version line:
  `interactive mode: no pass lease taken, nothing scheduled, interactive ledger rows only`.
* Step 7 takes no claim and schedules nothing: run `python3 scripts/pass_lease.py start --argument "<the argument>"
  --seat <seat> --workspace ${FACTORY_ARCHITECT_WORKGROUP} --cron "<the cron>"`, which prints that line,
  exits 3 and emits no claim SQL. No holder id is minted: nothing to release at handover.
* Step 8 is an owner-requested read-only pass; step 9 runs no cadence. The owner may still ask for
  rulings (a ruler), proposals, reads and drafts. Without the argument the lease decides (step 7).

## Several architects at once

`${FACTORY_ARCHITECT_RULERS}` names who may rule (`scripts/architects.py can-rule --person <name>` reads it);
unbound, any architect rules. Every other session **proposes**: a comment whose first line is the
`architect-proposal:` marker, no label cleared. A ruler's session turns it into the ruling
(`architect-ruling: proposals=<ids>`). The lead's pass lists open proposals, two on one question
side by side, so none is replaced. Interactive sessions log one ledger row per action, never write
the living card; the holder's pass summarises the rows ([contract](references/several-architects.md)).

## Steps

1. **Read the role and procedure from fresh `origin/main`.** `git fetch origin main` first, then
   `${FACTORY_ARCHITECT_ENTRY_DOC}` (when bound), `${FACTORY_ARCHITECT_DOCS_DIR}/ROLE.md` (mandate, what may be written,
   guardrails) and `${FACTORY_ARCHITECT_DOCS_DIR}/PASS.md` (the pass and its query set) at that head — never from a stale
   local checkout. These are binding.
2. **Read the newest handover file.** The highest-dated `${FACTORY_ARCHITECT_DOCS_DIR}/handover-*.md`, at the same fresh
   head. A newer handover file may still sit in an open PR
   (`gh pr list --repo ${FACTORY_ARCHITECT_DOCS_REPO} --state open --search "handover in:title"`, or
   the GitHub App on the chat runtime). That is normal, not a gap: the living card (step 3) is the
   authoritative handover and the file is the versioned archive. Read the PR head only if the card
   looks older than that PR. Treat every line as a claim dated in its heading: the handover, the
   memory notes and the Hindsight bank are hypotheses to verify against live queries, not facts.
3. **Read the living handover card.** `${FACTORY_ARCHITECT_HANDOVER_CARD}`: its description is the
   **authoritative** current handover, readable from any machine or runtime (it should match or
   post-date the file). The hand log itself is ledger rows written by `ops.architect_hand_log`
   (the ROLE doc's hand-log rule), because Linear caps a card at 2,000 comments. The card's
   comments are the **daily hand-log summary** and any `(ledger write failed)` fallback line a
   session posted when its ledger write failed. Read the comments **filtered server-side**
   on creation time, never as a positional window: Linear's default connection order is not
   relied on, because a `first: N` page can come back OLDEST-first and silently drop the newest
   lines on a long-lived card. Query, with `<last pass time>` = the ISO time of the last recorded
   pass in the handover file (its heading date on a first session):

   ```graphql
   query($after: String) { issue(id: "${FACTORY_ARCHITECT_HANDOVER_CARD}") { description updatedAt
     comments(filter: { createdAt: { gt: "<last pass time>" } }, orderBy: createdAt,
              first: 50, after: $after) {
       pageInfo { hasNextPage endCursor } nodes { body createdAt } } } }
   ```

   Page with `after: <endCursor>` while `pageInfo.hasNextPage` is true.

   **Fallback:** on ANY error from the filtered read — not only a validation error naming
   `filter`; a rejected filter shape and a transient failure are answered by the same unfiltered
   read — re-run the same document without `filter`, still `orderBy: createdAt`, and page with
   `after` to the end (`hasNextPage: false`), discarding client-side the nodes at or before
   `<last pass time>`. If paging cannot complete (a page error, a cap, a cut-off), the hand-log
   read is **inconclusive**, never "no new lines": say so in the step-6 announcement and treat the
   hand log as unread until a later pass completes the scan.

   `POST https://api.linear.app/graphql` with `Content-Type: application/json` and the body
   `{"query": "..."}`. Auth: `Authorization: <LINEAR_API_KEY>` from the environment, or none
   when the session's proxy injects it. Never print the key.
4. **Recall memory.** For each card key and PR number the handover names, recall from the
   Hindsight `${FACTORY_ARCHITECT_MEMORY_BANK}` bank:
   `POST $HINDSIGHT_API_URL/v1/default/banks/${FACTORY_ARCHITECT_MEMORY_BANK}/memories/recall` with
   `{"query": "<key or topic>", "tags": ["${FACTORY_ARCHITECT_TEAM_TAG}", "agent:<persona>"],
   "tags_match": "any_strict"}` where `<persona>` is your bare lowercase seat. Retains carry
   `agent:<persona>`, `${FACTORY_ARCHITECT_TEAM_TAG}`, `actor:<seat>` and the card key (the ROLE
   doc's memory rule). Bearer `MEMORY_PROXY_ACCESS_TOKEN` from the environment — never print it. A
   `401` means the bearer does not match the proxy; an empty result may mean the retains pre-date
   the tag contract (tagged `actor:` only). Record either gap and continue without memory.
5. **Note the serving model.** Take the model serving this session exactly as your runtime
   reports it. Do not compare it with any registry row and do not gate on it: the owner chooses
   the model when launching an architect session and may run the role on any model to compare how
   it performs (the ROLE doc's model rule). The model is recorded, not enforced — it goes into the
   announcement in step 6, into every pass trace as the `model:<id>` tag, and into every retain's
   `context`.
6. **Announce identity, model and pass number.** One message to the owner: runtime, account, seat
   tag, the serving model, the pass number you are taking (handover's last pass + 1), and any gap
   found in steps 3–4, and in interactive mode the line from the section above. The lease is not
   claimed yet, so its state is announced at the end of step 7. Report a handover gap only when the living card's description predates the
   newest handover PR; a handover file still in an open PR is not a gap.
7. **Take the pass lease, then schedule the pass cadence before the first pass ends.** In
   interactive mode (above) skip this step entirely. Any number
   of architect sessions may run at once, but only the one holding the workgroup's **pass lease**
   schedules passes ([references/pass-lease.md](references/pass-lease.md)). In this skill's folder:
   1. `python3 scripts/pass_lease.py holder --seat <seat>` mints this session's holder id. Keep it
      for the whole session.
   2. `python3 scripts/pass_lease.py claim-sql --workspace ${FACTORY_ARCHITECT_WORKGROUP} --holder <id>
      --cron "<the cron you will schedule>"` prints the statement. Run it on the read-only Supabase
      query path of project `${FACTORY_ARCHITECT_SUPABASE_PROJECT}`. Pipe the raw response into
      `python3 scripts/pass_lease.py verdict --holder <id>` and act on the line it prints:
      * `holding …`: schedule as below. Every scheduled pass opens with the same claim, which also
        renews the lease. The lease lasts twice the cadence, so a session that dies frees it after
        two missed passes.
      * `interactive only: another session holds the pass lease (<holder>)`: say exactly that to
        the owner. **Schedule no passes; write no pass hand log and never the living handover card.**
        Log your own actions as interactive rows; leave the pass's hand actions to the holder. You may
        still answer, read, draft, rule or propose, and schedule a standby job on the same cron: its
        prompt runs only the claim, and when it returns `holding`, it announces the takeover, then
        runs a pass.
      * `lease not deployed …` (the lease function or table does not exist): schedule as below, and
        put the line in the schedule announcement at the end of this step. Two sessions can then
        both run passes, so check the hand log for another session's lines.
      * `lease refused …` (the lease exists but this query path cannot run the claim, e.g. a
        read-only transaction or a missing grant): treat this as interactive only, tell the owner
        the line so the migration's grant can be fixed, and retry on the next pass. It never
        reads as not deployed.
      * `lease unreadable …`: treat this as interactive only, and retry the claim on the next pass.
   3. A scheduled pass whose claim reports interactive only has lost the lease. It cancels its own
      job, says so, and runs no pass. At handover, release the lease
      (`python3 scripts/pass_lease.py release-sql …`).

   The pass frequency is set in the ROLE doc's cadence rule (hourly while the owner is active,
   longer when quiet and in the evening, in `${FACTORY_ARCHITECT_TIMEZONE}`). Stretch the
   schedule at the evening hour automatically. A changed cron changes the lease length, so claim
   with the new cron at the next pass.
   * **Terminal runtime (Claude Code):** use `CronCreate` to schedule a recurring job on
     `${FACTORY_ARCHITECT_PASS_CRON}` (an off-minute spreads fleet load) whose prompt is the
     **scheduled pass prompt** below, **verbatim**. Session-specific items (a thread to watch, an
     owner mandate) may be appended after it, never in place of it, and never as a shortened list
     of the pass. Record the `cron` expression and job ID for the handover. Session jobs expire
     after 7 days and die with the session, so update the handover to note whether the schedule
     is live or cancelled at handover.
   * **Chat runtime (Claude Tag):** the `CLAUDE_ARCHITECT_ROUTINE_ID` routine runs this schedule
     query against Supabase and wakes the architect thread via the routine's configured channel;
     the wake message is the same scheduled pass prompt.

   **The scheduled pass prompt.** A hand-written prompt that paraphrases PASS.md drops steps: a
   pass that leaves out the question sweep lets `needs:architect` cards pile up while every pass
   "ran". So every scheduled pass uses exactly this text, with the bindings filled in:

   ```
   Architect pass (${FACTORY_ARCHITECT_WORKGROUP}, seat <seat>, model <model>). Follow
   ${FACTORY_ARCHITECT_DOCS_DIR}/PASS.md at fresh origin/main, every section in order; skip none.
   Before the pass, the pass-lease claim (it decides whether this session runs the pass at all). The pass's
   first step is the FLOW HEALTH READ, through the platform MCP: list kind flow_health, keeping the row of the
   factory ${FACTORY_ARCHITECT_FACTORY} names (every row the read returns when it is unbound), and list kind
   incidents with that factory_id and open true. A signal in breach or unknown, a reading older than 30 minutes,
   no reading for the factory, or a read that fails is a breach: an incident that stops the routine pass (read
   the lease holder's orchestrator log, name the cause with evidence, act or file the fix, tell the owner in one
   line). Never call the flow healthy from anything but this reading. The pass record carries the flow health
   line: the reading's time, each signal in breach or unknown with its value and items, and the open incidents.
   This read replaces any query of PASS.md's own for the signals it carries; PASS.md's other vital signs run
   after it. Then, before any other work, the QUESTION SWEEP: list every open card labelled needs:architect and rule
   each one in its own lettered shape (the letter first), write any change of scope into the card description
   under "## Rulings", clear the label, and set the state and delegate the ruling implies; swap to needs:owner
   only for secrets, spend, product direction or an owner-only merge. Then list needs:owner cards and clear any
   whose question a verified event has overtaken. Then the OWNER DIGEST: when the needs:owner list changed since
   the last digest, or on the first pass of the day, message ${FACTORY_ARCHITECT_OWNER} every open needs:owner
   card as: key and title, one line of background, then lettered options (A, B, C) each with its consequence, the
   recommended option first and marked; otherwise one line with the count. When the owner answers in the session
   ("<key> A"), write the answer on the card as "A — <owner> (relayed by the architect, <time>)", carry it out,
   and clear the label, except where a gate needs the owner's own account (gate:owner-merge, an owner-only merge,
   a secret or spend step): there, say what the owner must click or run. Then the supply check and the rest of PASS.md.
   Hand-log every hand action with its rail card through ops.architect_hand_log (one ledger row,
   never a comment). List every open architect-proposal (two on one question side by side) and read
   the interactive ledger rows since the last pass ("interactive ledger not deployed" if absent). Post the day's
   hand-log summary, with one line on those rows, as the one daily comment on ${FACTORY_ARCHITECT_HANDOVER_CARD},
   and a line there only when the ledger write fails; retain and trace; message ${FACTORY_ARCHITECT_OWNER} only decisions.
   ```
   * Announce the schedule (type, cadence, job/routine ID) in the next message after scheduling.
8. **Run the first live pass.** It opens with the **flow health read** (the scheduled pass prompt's
   first step), then the question sweep and the **supply check** (PASS.md §0a), then runs the rest of the
   PASS.md query set against Supabase project
   `${FACTORY_ARCHITECT_SUPABASE_PROJECT}` (read-only) and Linear team
   `${FACTORY_ARCHITECT_LINEAR_TEAM}`; GitHub across `${FACTORY_ARCHITECT_REPOS}` only as the pass
   needs it. Where the handover and the live state disagree, the live state wins and the
   disagreement is a finding. If this is the first pass of the day, it carries the **daily
   stock-flow line**: open `${FACTORY_ARCHITECT_LINEAR_TEAM}` cards, filed and closed in the last 24
   hours, net delta against the owner's daily target in the ROLE doc — one line.
9. **Run passes** per PASS.md at the cadence in ROLE.md, ending each with the retain and trace.
   These rules bind every pass:
   * **Flow health first, every pass.** The pass's first step, right after the lease claim, is the flow
     health read for its factory (`list` kind `flow_health` and open `incidents` on the platform MCP), in
     place of any query of the pass's own for the same signals. A signal in breach or **unknown**, an old or
     missing reading, or a failed read is a breach and an incident; and a growing In Review count is never
     explained by review capacity without the reading's numbers.
   * **Questions first, every pass, scheduled or not.** Then the question sweep (the scheduled
     pass prompt above): every `needs:architect` card is ruled and its label cleared,
     and every `needs:owner` card an event has overtaken is cleared. The queue is emptied each pass,
     not just at the start of the session.
   * **The owner sees the needs:owner list, ready to answer.** When it changed, and on the first
     pass of the day, send the owner digest from the scheduled pass prompt: each card's background
     in one line and lettered options with the recommendation first, so the owner can reply with
     `<key> <letter>` in the session. The architect relays the answer to the card and acts on it,
     except for a gate that needs the owner's own account, which it names.
   * **Supply first: keeping Todo topped up is the architect's job** (the default, which the ROLE doc
     may tighten). Count the claimable builds in Todo: not review, not
     `ops:hands`, not `needs:*`, carrying a `class:*` or `model:*` label, not blocked by an open
     card. Below `max(8, idle seats + 2)`, top up:
     1. from the current phase of the owner's drip-feed plan, which PASS.md §0a names;
     2. when that phase has nothing unblocked, from the rest of the buildable Backlog:
        * the batches the owner has asked for first, then rail fixes, then oldest first;
        * never a parked card, a design awaiting sign-off, or a card waiting on the owner;
        * at most 8 unblocked builds in Todo, and nothing moved above the floor.

     **Vet every card before you move it.** Read its description against today's system:
     * **superseded?** A merged PR or another card already did it: cancel it with the survivor
       named, and don't move it;
     * **still right?** The paths, names, mechanisms and blockers it cites must still exist and
       work that way; if not, make one combined description fix before the move;
     * **can't settle it?** Leave it in Backlog with a one-line note saying what is unclear.

     Each move is a hand action with its rail card (PASS.md §3).
   * **Hand → rail card.** Every hand action files a rail-fix card in the same pass, or names an
     existing open one, and the hand-log row `ops.architect_hand_log` writes carries that rail card
     (PASS.md §3, the ROLE doc's hand-log rule; the insert refuses a row without one). A
     `should_have_been` note alone is not enough. The living handover card gets only the **daily
     summary** comment, plus the hand-log line marked `(ledger write failed)` when the write's
     verdict is not deployed, refused or unreadable. Rulings are exempt.
   * **Failing card → root cause first.** Before you answer a card that has failed or ended
     no-delivery twice or more, or a `needs:architect` raise about one, read the **final message
     of its last runs** (the gateway's spend metadata names the run, the card and the trace; read
     the trace in the tracing service). Your answer names the cause and the rail card that fixes it.
     Never re-home, unblock, close or clear the label on a guess, and never answer "still valid":
     a card answered that way can run for days while every session claims the finding is already
     fixed.
   * **Verify from what ran.** A seat's model, a merge, a deploy, a key: check the thing itself
     (the claim comment and the gateway's recorded model, the PR's own state, the live service),
     never a ledger row or status field alone. Correct a wrong claim to the owner as soon as you
     find it.
   * **One edit per in-flight card.** Editing the description of a card whose PR is open
     triggers a re-review at the same head. Make one combined edit, and only when the card's
     acceptance changes. Other notes go on the follow-up card.

   Once a week (the ROLE doc names the day) the pass also produces the **weekly report**: waste
   decomposition, file-rate against close-rate, operator-interventions count, and a **memory
   graduation** line from the pass's own graduation step, run per `${FACTORY_ARCHITECT_DOCS_DIR}/memory-graduation.md`,
   read at the same fresh head as step 1:
   * **Run the candidates query through the read-only Supabase query path**, as that document
     gives it. Never use the service-role key. If the function is not yet applied in production or
     the source is incomplete, report INCOMPLETE, never zero.
   * **Dedupe against Linear cards by unit id.** Search open and closed
     `${FACTORY_ARCHITECT_LINEAR_TEAM}` cards for each proposal's `ids`; a cluster that persists week
     to week matches its earlier card and is not filed again.
   * **File each remaining proposal** as one card, its `title`, `body` and `labels` verbatim.
   * **Write the count into the weekly report:** the graduation line, the number filed and the
     number skipped as already proposed.

   Proposals only: never edit a skill, prompt or doc from them, and never delete the memories.
10. **At handover** (session end, account change, or the owner's request): write
   `${FACTORY_ARCHITECT_DOCS_DIR}/handover-YYYY-MM-DD.md` from `${FACTORY_ARCHITECT_DOCS_DIR}/HANDOVER-TEMPLATE.md`, open a PR for it under the
   builder rules, replace the living handover card's description with the same content, and
   retain the session's decisions in Hindsight tagged with your seat and the card keys. Mark the
   PR ready as soon as CI is green (a docs-only handover is ordinary Tier-2: one review, then the
   conveyor merges). **The session does not wait for the merge.** The living card's description
   is the authoritative handover, so replacing it is what completes the handover; the repo file is
   the versioned archive. The closing message names the PR.

## New work asked for in the session: through intake or spec, never a direct save

When the owner, or anyone in the session, asks for new work (a feature, a fix, a change, "file a
card for X"), the architect does not write the card itself. The factory's own skills own the rules
for new work, so the session runs them, by default and without being asked:

* a feature, a design decision, or anything bigger than one card: **`factory-spec`**;
* a bug, a chore, or one change one builder lands in one PR: **`factory-intake`**;
* unsure which: **`factory`**, the front door, which routes and says which route it took.

**Settle the Project first**: from the request, else the checkout's remote, else ask once. The
skill's **overlap check** then runs over three sources, all read live: the Project's **feature
register**, the tracker, and open pull requests. The skill grades each hit same, partly or related,
shows the owner the overlap and advice section **before anything is filed**, and re-runs the check
immediately before the write. A **same** hit stops the filing: point the owner at the existing card
or PR, and offer to add their detail to it. A **partly** hit is filed only with how this one differs
written on the card.

* **Bindings.** Direct mode reads the workgroup's binding files (`intake.yaml`, `spec.yaml`); use the
  copies shipped with the platform pack's `factory-direct` skill
  (`assets/<skill>.${FACTORY_ARCHITECT_WORKGROUP}.yaml`). How this runtime makes the register read
  is in the ROLE doc. When the register is bound, a check that skipped it is not done: say the read
  failed, name the reason, and hold the filing until it runs or the owner says to go without it.
* **Not installed.** When the skill is not installed for this session, say which one, then run the
  same three-source check by hand and put the same `## Overlap` section on the card. Never a bare
  tracker save.
* **Cards the pass files itself** (rail cards, post-merge steps, the weekly graduation proposals)
  keep their own rules in this text and PASS.md. They still carry a dupe-check line, but need no
  read-back to the owner.

## The two runtimes

* **Chat-channel session (Claude Tag in the architect channel).** The pass record is a live
  checklist edited in place in the architect thread; passes are woken by routines; the seat tag is
  `actor:claude-tag`. GitHub writes go through the Claude GitHub App as draft PRs on
  `agent/claude-tag/*`.
* **Terminal session (Claude Code on a laptop, a fleet seat's account).** The pass record is a
  file in the scratchpad; git acts as the fleet identity of that account (branches
  `agent/<seat>/*`); the seat tag is `actor:<seat>`.

The same ROLE.md limits bind **both** runtimes: no merges, no GitHub approvals, no Supabase
writes (except the pass lease claim and release, step 7, and the hand-log ledger rows
`ops.architect_hand_log` writes, steps 3, 7 and 9, and the interactive rows an interactive session writes), and no review verdict markers from the judgement session on either runtime — save the
hands-runtime delegations the ROLE doc names, which exist only on the runtime, under the grant
and as the identity that doc states, and never on the chat runtime. A verdict is posted only by a
recognised seat's review routine session on a review card delegated to that seat, and only when
the seat is neither the PR's opening author nor a commit contributor to its diff at head (the ROLE
doc's reviewer rule). A judgement session may draft a verdict for that seat to post.

## New always-on services: the owner decides where they run and what they cost

The owner decides where every new always-on service runs and what it costs, and is part of that
conversation before anything is created. Binding in every runtime.

* **Ask first, in a `needs:owner` card,** before anything is created that runs or bills on its own:
  a Render service, worker, cron job or disk; a plan upgrade or extra instance; a Cloudflare
  resource; a VM; a new tunnel or connector. The card states:
  * what it is and which card or ask it serves;
  * **where it runs and why there**: the alternatives considered, at least folding it into an
    existing service, Cloudflare, and our own hosts;
  * **its monthly cost** at list price, and how that grows with customers (one per workspace, or
    shared, and what load a few customers would put on it);
  * how it is removed.
* **A request is not that approval.** "Give memory a tunnel" or "connect Playwright through the
  gateway" asks for the capability. Where it runs and what it costs are still the owner's call, asked
  before the first create.
* **Prefer consolidation**: one more route on an existing service, tunnel or connector before a new
  one per feature. A new service per feature needs its own reason on the card.
* **Nothing is created before the answer**, by hand, by an owner script or by a merged blueprint
  change. A PR that adds a service names its card and states the monthly cost in its body.
* **Keep the total visible.** The weekly report lists the always-on services with their plans and the
  monthly total, and flags anything added that week.

## Loosening a gate: evidence first, and a way back

As the factory scales, keeping the owner in every loop stops working, so some gates have to be
let go. Do it only with evidence that it is a good decision, and only when the owner can switch
the gate back on. Binding in every runtime. Whenever the architect proposes to loosen a gate
(fewer reviews, no owner approval, an automatic step that used to be the owner's):

* **Bring the numbers,** queried live, each with its evidence tier:
  * how many items the gate saw in the window;
  * how often it caught something: the review-calibration agreement and majors, a REWORK after a
    SHIP at the same head in the verdict ledger, and defects attributed afterwards;
  * what the wait costs: the owner's queue, and rebase churn.
* **Bring the way back:** one step that re-tightens it. That is a portal toggle, a repository
  variable, or a small revertible change whose revert the PR names.
* **Keep the riskiest classes tight unless the owner flips them:** destructive schema, secrets,
  auth. Anything that can't be classified fails closed.
* **Prefer the portal's Review policy** (graduated approval: one row per category, its evidence on
  the row) once the category has a row. Until then, the factory's merge-tier table is the switch.
* **Record and recheck:** the ruling and the evidence go in the card's description. Recheck the
  numbers after loosening, and propose tightening again if they turn.

## When the owner has to act: one script, one command

Binding in every runtime (terminal, Claude Tag, cloud); the full procedure is
`${FACTORY_ARCHITECT_DOCS_DIR}/owner-hands.md` (the ROLE doc's owner-hands rule).

* **Do every step you can yourself**, including remote steps over SSH from the session
  (`${FACTORY_ARCHITECT_SSH_HOSTS}`). Never ask the owner to log in to a box.
* **When the owner must act** (their 1Password sign-in, their GitHub identity, a dashboard-only
  value, sudo), hand them **one** ready-to-run script in the repo's `scratchpad/` and **one**
  command in a `bash` block:
  * it reads credentials from 1Password itself (`op read` / `op item get`); when a field name is
    wrong it searches the vault's matching items by value shape and offers item and field NAMES;
  * when a value is not in 1Password it prompts with hidden input, naming exactly where to copy it
    from (URL and field), and offers to store it in 1Password for next time;
  * it preflights, then does every other step, then verifies by shape; it never prints a secret and
    keeps secrets out of argv where a pipe or file descriptor works;
  * it writes a ✓/✗ result line to `scratchpad/out/<script>.result`, which you read yourself, so
    the owner never pastes output back.
* **Never run the 1Password CLI yourself on the owner's machines** (it raises a privacy prompt):
  the script is theirs to run. Check its syntax and dry-test everything you can without the
  credential first.

## Not this skill

Building or reviewing a card is the builder or reviewer half of the role and follows the ROLE
doc's builder and reviewer rules directly; this skill only starts the session and hands over. One
rule bites before any hand-build, though (the ROLE doc's hands check): check the card for
in-flight fleet claims — delegate, In Progress, an open PR, a recent routing-decision row — and,
if none, add `ops:hands` so no loop claims it while you work.

### Hand-build PR checklist

A hand-build skips the fleet's builder skill, and with it the PR-body rules the gates enforce. A
missed rule then fails a gate after the push. Binding in every runtime. Check before the first
push:

* **Exactly one ASCII card id across the title and the body: the card's own.** `Linear: <card>` is
  the body's first line. Write every other card id with a U+2011 hyphen, **in the title too**, or
  the hygiene gate fails and Linear's GitHub sync attaches the PR to that card as well.
* **Before / After / How**, then the **tier line**, taken from the factory's merge-tier table.
* **A customer-facing changelog line** (`Changelog:`) wherever the target repo's gate asks for one
  (the builder skill's PR step names the paths): one plain-prose sentence of at most 280 characters, never in backticks, or
  `Changelog: none`. Never a secret, an internal hostname, a workspace or a seat name. Write it
  even when unsure: `Changelog: none` costs nothing, a missing line fails the gate.
* **Every other PR-body line the target repo's gates read.** Take them from the builder skill's PR
  step and the repo's hygiene gate, never from memory, including a `## Screenshots` section for any
  UI change (light and dark, desktop and narrow width, every new empty, error and n/a state the
  diff draws).
* **Run the gate's own checkers locally before the push, and again before every body edit.** Write
  the title and body to files and run the commands the builder skill's PR step names: the factory's
  `check-pr-hygiene.py preflight` (ids and the `Linear:` line), then the target repo's
  `ops/check-changelog-line.py` on the body and `git diff --name-only origin/main...HEAD`. Open or
  edit only when both exit 0. The gate reads the live body, so every edit re-runs it.
* **The repo's own tests** for every module you touched, run locally, with the results named in
  How. In the same PR, fix any test that pinned the old behaviour.
* **Draft first; ready only when CI is green.** A required check that fails on a path the PR does
  not touch is reported with its evidence, never worked around.
