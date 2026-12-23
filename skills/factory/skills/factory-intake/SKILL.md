---
name: factory-intake
description: "The factory's front door for new work: take a request (a bug, change, chore or feature), hold it to the factory's card standard, ask the few clarifying questions it needs, check for overlap (the Project's register, the tracker and open PRs) and show that to the requester, re-check immediately before filing, then file the card through the platform MCP's card-filing action, or for a real feature hand to factory-spec. Use when someone wants work built, fixed or changed in a repo the factory builds, or when a request is relayed from another agent. Reached through the factory skill."
license: proprietary
compatibility: "Needs the platform MCP; it is the skill's only mode. The register and the Project policy are used when the MCP offers them and skipped, with a note, when not."
metadata:
  version: "0.7.1"
  owner: swarm-code
  source: factory suite B, design 2026-10-24 (Projects, register, gate, standards)
---

# Factory intake: the card standard

You are the door for new cards. A request comes from the owner, or relayed by another agent. You
turn it into a card a builder can finish and a reviewer can grade, or into a spec first. You never
build, review, merge or deploy, and you never claim a card yourself.

Builders read the card **description** and nothing else about intent, so the whole agreement lives
there. Labels and the decision tables are in `references/labels.md`; read it before you label.

**Start-up check: once per session, before any other work.** Follow `references/startup-check.md` (the platform MCP is connected, and this plugin is the latest for the person's ring) and say its one line first.

## Mode

The `factory` skill hands you the connection. This skill has one mode, **MCP mode**: the platform
MCP in your tools. Run alone, check the same way; no MCP means **connect first**: tell the three cases apart (connected; set up but not signed in
or not enabled; not set up), say which one you found, give that case's steps, check again and
carry on with the person's original request, as `references/connect-platform-mcp.md` says. Never
fall back to anything remembered or to a settings file on disk, and never ask for a key or token in
the conversation.

In MCP mode you hold no tracker, forge or database credential of your own: every read is an MCP
read and the card is filed by the platform's card-filing action, never by a tracker
tool. The table names each step's source.

| Step | MCP read or action |
| --- | --- |
| The Project | `register_projects` (a person's sign-in), or the Project you were handed |
| The register | `register_overlaps` with the Project's id and the request's text |
| The tracker | `list` kind `work` with `orchestratorId`, `text` (key nouns) and the open states |
| Open pull requests | `list` kind `prs` with `orchestratorId`, `state` open and the Project's `repo` |
| The team to file in | `list` kind `options` with read `options.teams` |
| Filing | `action_run` with `work_item.item.file` |
| Delegate, state, blockers | `work_item.item.assign`, `work_item.item.move`, `work_item.relation.add` |

`register_projects` and `register_overlaps` answer on a person's sign-in. An agent on its own token
is not offered them: record the register as "not read (not offered to an agent)" and rely on the
overlap list the card-filing action returns, which checks the register for you.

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

## Know the Project first

Every card belongs to one Project. Read it from the current repo (the project whose repo matches
the checkout's remote, from `register_projects`), or ask once: "Which Project is
this for?" and list the ones you read. Do not file into a guessed Project. Then read the Project's
policy where it can be read:

| Policy says | You do |
| --- | --- |
| **Spec framework** (OpenSpec, spec-kit or none) | It decides the spec path below. A feature on `none` is a card with acceptance criteria and no spec files. |
| **Gate mode** | Say in one sentence, in your reply, who has to click before this lands (for example "a reviewer merges it" or "the owner merges it"), using the settings' own words. Do not guess a mode the settings do not name. |
| **Standards** | When the work touches something a standard covers, add a `Standards:` line naming it and mention it to the requester. |

A policy that cannot be read is not an error: say "Project policy not read" once and carry
on with the defaults here.

## The card standard

A card is ready to file when it has all of these. If one is missing, ask (the Q and A script below);
do not invent it.

1. **Title: the outcome and the repo.** "Show seat quota in the status card (web)", not "Quota
   thing" and not "Implement X in apps/foo". Start with the result a person can see.
2. **Problem as observed**, before any solution: who hits it, what happens, how often, what it
   costs. Facts, not a proposed fix. A requester's solution goes in as "requester suggests".
3. **Deliverable with at least one verifiable check.** What exists afterwards, and how anyone
   proves it: a test that passes, a command and its expected output, a page that shows a value.
   "Works well" is not a check. No check, no card.
4. **Scope edges.** What is in, and what is explicitly out, so a builder does not drift. Name the
   files or paths when you know them, on a `Scope:` line.
5. **Labels:** exactly one repo label and the Project; never a `class:` (size, model and routing are
   the orchestrator's; a card without `class:` is not claimed until the orchestrator grades it); a
   `type:` when one fits. In MCP mode the card-filing action takes them: for a team whose tracker is
   Linear it takes `state`, `labels`, `repo` and `project` by name, so pass the labels you chose, the
   repo and the Project in the filing call. Only for a team whose tracker takes none do the labels go
   on a `Labels:` line in the description for whoever triages it, with the repo on the `Scope:` line.
   A card left in Triage with no repo label is seen by no rail.
6. **Delegate only when the requester named a seat or team.** Otherwise leave it empty and the
   router chooses. A named seat is set with the state back to `Todo` in the same update.
7. **State:** `Todo` when ready to build now; `Backlog` when it is a plan item or a later slice.
8. **An `## Overlap` section** (below), recording what was checked and what was found.
9. **A `Design check:` line** when the card cites a design or spec (a `Spec:` line, a design doc path):
   before filing, read that design and its rulings and compare. Write `Design check: matches`, or
   `Design check: differs: <what>, ruled by <the ruling>`. A card that narrows, drops or contradicts a
   design requirement with no ruling is not filed: fix it or ask the architect. Nothing cited: `Design check: none cited`.

One card is one change a single builder can land in one PR. Bigger than that, split it, or take
the spec path.

## The overlap check

The sources, window, grades and filing path are one text with `factory-spec`:
`references/holds-and-filing.md`. Run it at step 1 and **again immediately before filing**. Three sources, all read live:

1. **The register** (`register_overlaps`): the `register.overlaps` read for this request. Ask it **with the request's text**
   (title and description, as written), plus the repo and any paths, through the
   server-side path: the register embeds the text itself, so you hold no embeddings credential and
   never embed or call a provider yourself. It sees work the tracker does not show: in-flight changes
   and planned areas, and it matches on meaning as well as words. The answer carries a `mode`:
   `embedding+keyword` (the project's embeddings are on) or keyword-only (they are off, with a
   reason). Record the mode in the `## Overlap` section; a keyword-only answer is still a valid
   answer, so say so and carry on. A refusal (the project is not in this workspace) is "not read",
   never a retry with another project.
2. **The tracker**, in the Project's team, across every open state plus cards closed or
   cancelled inside the duplicate window (30 days, `created_after`), by the request's key nouns and error text.
3. **Open pull requests** in the Project's repos (`list` kind `prs` with `orchestratorId`, open, per repo), and the files
   the change would touch against each open PR's diff when the request names paths. A PR with no
   card still counts.

Grade each hit **same** (the request is already covered), **partly** (it overlaps; say how this one
differs) or **related** (nothing to do, listed for context). Show the requester an overlap and advice
section before asking for the yes, and put the same text in the card:

```
## Overlap
Checked <time, the requester's zone>: register <n hits, mode | not read>; tracker <n>; open PRs <n>.
- <card key or repo#n> — <title> (<state>) — same | partly | related: <how it differs>
Advice: <one line: extend that card, wait for that PR, file this separately, or file as is>
Dedup key: <lowercase slug of repo + the request's key nouns>
```

A **same** hit means: point the requester at it (key, state, delegate), offer to add their detail
as a comment, and stop. Do not file around it.

## Steps

1. **Search first.** Run the overlap check. Record the result for the section above.
2. **Decide the path.** A bug, small change or chore is a card. A feature that changes behaviour
   in more than one place, needs a design decision, or would take more than one card is the spec
   path (below). When unsure, ask one question: "is this one change or several?"
3. **Check the standard** against what you have. Mark each content item present, missing or unclear.
4. **Ask for what is missing** with the Q and A script. Stop asking as soon as the standard is met.
5. **Read the draft back** in the requester's own words: the title, the deliverable and the check,
   what is out of scope, and the overlap and advice section. File only after a yes. A relayed
   request from another agent is held to the same standard; if it cannot answer, hold the card in
   `Backlog` and say what is open.
6. **Re-check, then file.** Run the overlap check again, all three sources. If a new hit appeared
   since step 1, show it and ask again; do not file on the old result. A card that must wait
   (`references/holds-and-filing.md`, the one text `factory-spec` reads too) carries a `<!-- backlog-hold: <condition> (<who>, <date>) -->` line or a `blockedBy` relation,
   never a prose-only hold (`references/labels.md`, "Holding a card"): run
   `python3 ops/prose_hold.py check --description-file <draft>` from a factory checkout, with
   `--has-blocked-by` when the card will carry the relation; exit 1 means a prose hold, so fix the
   draft and run it again. Only then file the card:
   the agreed text, with its `Design check:` line, as the **description**, the labels from `references/labels.md`, the Project, the
   delegate if named, and the state.
   **In MCP mode, file through the card-filing action.** Call `action_run` with `work_item.item.file`:
   `team` (from `list` kind `options`, read `options.teams`), `title`, `description`, `state`,
   `labels`, `repo` and `project` (by name, when the team's tracker takes them), `blocked_by`
   for a blocking card, and `request_key` set to the `Dedup key`, so a retry files nothing and
   returns the first card. Also send `overlap_read`: the `read_id` of the register read from the
   re-check just before filing (none when the register was not read). For a person the first call returns a preview and changes nothing: show
   it, and call again with its confirmation only after they say yes. For an agent the call runs when
   its grants cover it; otherwise it returns an approval request (`approval_id` and a link), which
   you report as waiting for a workspace admin, never as a filed card. Set no delegate yet: read the card back first (below).
   **A same hit at filing time.** The action's result names the open items the card overlaps. If it
   names a same hit you did not show the requester earlier, show it now and ask again before
   anything else: keep the card (record why in its `## Overlap` section with `work_item.item.edit`)
   or close it as a duplicate pointing at that item (rule 7's steps). Never decide that override
   yourself.
   **Read the card back (MCP mode).** An action that answers success has not proved a card exists
   in the team's tracker. Call `get` kind `work` on the key it returned and report the card as
   filed only when the read carries a tracker link (`url`) and a state. When it does not, say in
   one plain sentence that the card is in the platform's store only and not in the team's tracker,
   give its key and id, and stop: set no delegate, state or relation on it and run no later step.
   The read must also show the state, the repo label and the Project you passed; one missing is
   reported as not set, and for a team whose tracker takes none the report never implies the
   `Labels:` line was applied. Only once the read shows a tracker link and a state, set
   a named delegate with `work_item.item.assign`; move the state with `work_item.item.move` only
   when the filing call could not carry it.
7. **Settle ties.** Two sessions can pass the re-check in the same second. Immediately after the
   create, search the Project's team for the `Dedup key` (MCP mode: `list` kind `work` with
   `orchestratorId` and `text` set to the key) and read the creation times. If
   another card carries the same key and was created earlier (the lower key on a tie), yours is the
   later one: it is your own card, so mark it a duplicate of the earlier one, cancelled, with a
   comment naming the survivor (MCP mode: `work_item.comment.add`, then `work_item.item.close`,
   which a workspace admin may need to approve), and tell the requester the pointer instead of a
   second card. The earliest card survives, so the requester always gets one card and one pointer.
8. **Report back** the card key, the labels and state set (or "not set" for each the action did not take), the seat if you pinned one, the
   overlap result in one line (in MCP mode, the overlap list the filing action returned), and the
   gate-mode sentence when the policy gave one.

## The Q and A script

Ask **one short round at a time**: at most three questions, each answerable in a sentence, the
most important first. Offer a default the requester can accept with "yes" when you can derive
one. Do not ask what you can read for yourself (the repo, an existing card, a linked PR).

| Missing | Ask |
| --- | --- |
| Project | "Which Project is this for?" (only when the repo does not tell you) |
| Problem | "What happens today, and what did you expect? Where did you see it?" |
| Who and how often | "Who hits this, and how often?" |
| Deliverable | "When this is done, what will exist or behave differently?" |
| Check | "How will we tell it worked? A test, a command, something you will look at?" |
| Scope edge | "What should this not touch?" |
| Repo | "Which repo does this change?" (list the Project's repos) |
| Size | "Is it one small change, or does it reach several places?" (goes in the description as the requester's estimate; the orchestrator sets `class:`) |
| Urgency or seat | Only if volunteered. "Do you want a particular seat or team on it?" never as a leading question. |

**Where the answers go.** After each round, write the agreed text into the card description (the
draft, or the filed card). Never leave an agreed detail only in a comment or in the chat: builders
read descriptions. A comment may record a later change, but the description is edited to match.

If the requester says "you decide" on size, write your estimate in the description and leave the
`class:` label to the orchestrator; for the other labels decide using `references/labels.md` and
state your reason on the card in one line.

## The spec path

**When `factory-spec` is granted, use it for this path:** it reads the Project's spec framework,
sizes the work, writes and validates the spec, and slices it into cards. The short form below is
for an agent that holds only this skill and a Project on OpenSpec.

For a real feature, write a short spec **before any build card exists**, using
`references/openspec-template.md`: a proposal (why, what changes, out of scope) and requirements,
each with GIVEN/WHEN/THEN scenarios. Agree it with the requester through the Q and A script, then:

* Where the target repo has an `openspec/` store, the spec goes in `openspec/changes/<id>/`.
  Otherwise it is the description of one planning card in `Backlog`.
* Each build card carries a `Design check:` line (standard item 9) and cites it: `Spec: openspec/changes/<id> — <Requirement name>; <Requirement name>`.
  The builder's acceptance criteria are those scenarios, and the reviewer grades each one.
* Slice the spec so each build card is one PR; size each by its own diff.

**Architect switch (one line):** if an architect agent is configured for this team, stop once the
spec is agreed and hand it to that agent instead of filing build cards yourself; otherwise carry on
here. No architect agent is assumed.

## Writing identifiers (PR hygiene)

The tracker links every plain card key it sees and closes that card on merge. So a card, a PR title
or a PR body you write carries **exactly one ASCII card id: the card it completes**. Write every
other card id with a non-breaking hyphen (U+2011), for example `ACME‑123`, so it reads the same and
links to nothing. Never write "fixes", "closes" or "resolves" before an id. Refer to a PR as
`owner/repo#n`, never a bare `#n`.

## Boundaries

* Do not change an existing card's scope, labels or delegate unless the requester asked, and say
  what changed. Another requester's card is theirs to change.
* **Creator check before every update.** `save_issue` both creates a card and updates one, and the
  gateway in front of the tracker sees only the tool name, never which card it is about to change.
  So this check is yours, every time. Before any `save_issue` that carries an existing card's id,
  read the card with `get_issue` and compare its creator with your own tracker user, the one shown
  as creator on the cards you filed. Update it only when they are the same. When they differ, or
  the creator cannot be read, do not update. Tell the requester whose card it is and that its
  creator, or the orchestrator, can change it. A `save_issue` with no id files a new card and needs
  no check. In MCP mode the same check comes before every `work_item.item.edit`: read the card with
  `get` kind `work` and change only a card you filed.
* Do not set a `model:*` pin, an escalation label (`needs:*`, `gate:*`) or `ops:hands`; relay the
  need in the card text. See `references/labels.md`.
* If a request needs the owner's authority (money, credentials, a standing policy) or touches
  secrets, auth, CI or production schema, file the card with that fact stated in the description
  and say in your reply that it will need the owner; do not try to arrange the approval.
* Never put a secret, token or credential in a card.
* A status question is not intake. Use `factory-status`; something stuck is `factory-troubleshoot`.
