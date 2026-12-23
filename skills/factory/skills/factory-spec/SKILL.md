---
name: factory-spec
description: "Turn a feature request into a specified, sliced set of cards the factory can build: read the Project's spec framework (OpenSpec, spec-kit or none), check for overlap with the register, the tracker and open PRs, size the work (one card, a spec change, or a change plus a short design doc for a feature that needs sign-off), clarify the open questions as lettered options (always asking what should wait), write and validate the spec, then file in rolling waves: a parent card mapping every group, and cards for only the first ready groups, detailed against current main, with `next wave` and `refresh` modes. Each card carries a Spec line the build and review prompts read; overlap is re-checked before filing, which goes through the platform MCP. Use when someone wants a new feature, capability or feature defined or specced, asks to plan work bigger than one card, or says spec, proposal, OpenSpec or design doc. Not for a bug fix or a one-card change: that is factory-intake. Reached through the factory skill."
license: proprietary
compatibility: "Writing and validating an OpenSpec change needs a shell, git and the openspec CLI pinned in assets/cli-pins.yaml (Node 20+); a spec-kit feature needs the repo's own `specify init` copy or the specify CLI pinned there (uv, Python 3.11+). An agent with no shell drafts the change text and hands it to a seat on a card to land and validate. The register reads, the Project policy and card filing go through the platform MCP, the skill's only mode."
metadata:
  version: "0.11.4"
  owner: swarm-code
  source: "Absorbs swarm-code's spec-driven-features skill (a spec-kit adaptation, now retired); wraps the vendored OpenSpec skills in skills/swarm-code/vendor/openspec; factory suite B"
---

# Factory spec: intent before implementation

The spec is the source of truth. Each step refines the one before it, and nothing is built until
the spec has survived clarification. Which spec standard applies is the **Project's** choice (below);
where it is OpenSpec, the vendored skills (`openspec-propose`, `openspec-explore`,
`openspec-update-change`, `openspec-archive-change`, ...) do the file work. This skill decides **how
much** spec the work needs, holds the content to the factory's bar, and turns the result into cards.
Do not create scaffolding for a standard the Project did not choose: one standard, one place.

You plan; you never build. Writing a spec authorises planning only, even when the request says
"build it". Stop when the cards are filed (or handed over) and the requester has the list.

**Start-up check: once per session, before any other work.** Follow `references/startup-check.md` (the platform MCP is connected, and this plugin is the latest for the person's ring) and say its one line first.

## Mode

The `factory` skill hands you the connection. This skill has one mode, **MCP mode**: the platform
MCP in your tools. Run alone, check the same way; no MCP means **connect first**: tell the three cases apart (connected; set up but not signed in
or not enabled; not set up), say which one you found, give that case's steps, check again and
carry on with the person's original request, as `references/connect-platform-mcp.md` says. Never
fall back to anything remembered or to a settings file on disk, and never ask for a key or token in
the conversation.

| Step | MCP read or action |
| --- | --- |
| The Project | `register_projects` (a person's sign-in), or the Project you were handed |
| The Project's spec framework, gate mode and `wave_size`, each with where it came from | `action_run` with `orchestrator.project_policy.get` for the Project (a read) |
| The register | `register_overlaps` with the Project's id and the request's text |
| The tracker and open PRs | `list` kind `work` (with `text`) and `list` kind `prs` (open, per repo), each with `orchestratorId` |
| Landing the change or feature folder | the branch pushed from your shell, then `action_run` with `repository.pull_request.open` (`repo`, `head`, `base`, `title`, `body`), as below |
| Filing the cards | `action_run` with `work_item.item.file`, team from `list` kind `options` (read `options.teams`); a wave card also carries `programme` and `group` |
| The programme record | `action_run` with `programmes.programme.write` (once, after the parent files), `programmes.programme.sync` (when `tasks.md` disagrees with the record) and `programmes.approval.give`; read it back with `list` kind `programmes` (`orchestratorId`) |
| A card that waits on another | `blocked_by` on the filing call, or `work_item.relation.add` |

A spec lands through the platform: the branch is pushed from your shell, and the pull request is
opened by `repository.pull_request.open` (or by the lander, below), never by `gh pr create`, and no
code-host token is asked for. Writing and validating the spec files is
always local work with the pinned CLI. `register_projects` and `register_overlaps` answer on a
person's sign-in; an agent on its own token records the register as "not read (not offered to an
agent)" and relies on the overlap list the card-filing action returns.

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

## Modes of work

| Ask | You do |
| --- | --- |
| A feature to specify | The steps below, ending with the parent card and the first wave. |
| `next wave <feature parent>` | **Next wave** (below). |
| `refresh <card>` | **Refresh** (below). |

## What comes from the repo, not the MCP

Nothing workspace-specific is kept in this skill or beside it. What the MCP does not answer comes
from the Project's repo or the requester, read live:

* **The CLI pins** are the skill's own, in `assets/cli-pins.yaml`: `openspec_cli`, the version the
  vendored OpenSpec skills were generated by, and `speckit_cli` for a spec-kit Project whose repo
  has no `specify init` copy. Never a newer one.
* **The store** is the Project repo's own: OpenSpec's `openspec/` (with its `config.yaml`), spec-kit's
  `specs/` and `.specify/`. A Project whose changes live in another repo says so in its repo's
  instructions; when they do not, ask once.
* **The design folder** is `docs/design/` in the repo that owns the surface, unless the repo's
  instructions name another.
* **The standing rules** are the repo's own instruction files (`AGENTS.md`, `CLAUDE.md`) and the
  documents they cite.
* **`wave_size`** comes with the Project policy read (default 3 when it names none).
* **The lander** for an agent with no shell is the seat or team the requester names; none named
  leaves the hand-over card undelegated for the router to choose.

## Settle the Project, its factory and its framework (first, always)

1. **The Project first.** Use the Project the request names; else the single Project whose repos
   match the current repo's remote; else ask once. Nothing below is read before the Project is
   settled.
2. **Its factory is the settled one** (Factory, above). Say which factory will build the cards in
   the read-back. When the Project's team builds in another factory than the session's, say so and
   ask which to use; never file into a factory the session is not on.
3. **Read the resolved settings for that Project, with their source.** The spec framework, the
   gate mode and `wave_size` each resolve in one order: the Project's own value, then its
   factory's, then the workspace's. Use one read that answers each value and where it came from
   (`project`, `factory` or `workspace`): `orchestrator.project_policy.get`. Use it and nothing else. When the MCP read fails or is refused, say
   "Project policy not read" and ask which framework to use.
4. **Never infer the framework from the repo's folders.** An `openspec/` or `specs/` folder shows
   what earlier specs used (forward-only, below), not what the Project uses now. When the read fails
   or is missing, say so and ask; record the answer as `asked`.
5. **Say it back and carry it.** The read-back starts with `Project:`, `Factory:` and
   `Spec framework: <framework> (from <project|factory|workspace|asked>)`, and the feature parent
   card carries the same three lines plus a `wave_size: N` line, the value this step resolved
   (`all` stays `all`), which the rolling-wave rail reads.

Then act on what the policy says:

| Policy says | You do |
| --- | --- |
| **Spec framework: OpenSpec** | The change path below, with the vendored skills. |
| **Spec framework: spec-kit** | The spec-kit flow below: spec-kit's own commands write the artifacts; the sizing, overlap check, clarify gate, card slicing and `Spec:` line still apply, with the line pointing at the feature folder. Do not create an `openspec/` tree. |
| **Spec framework: none** | No spec files. A feature is split into cards that each state their own deliverable and check (the intake standard), and the clarify gate still runs. Say that is the Project's setting. |
| **Gate mode** | Tell the requester, in one sentence and in the settings' own words, who has to click before the cards' PRs land. Do not guess a mode the settings do not name. |
| **Standards** | When a requirement touches something a standard covers, cite that standard in the requirement or card (`Standards:` line) and mention it. |

Policy unreadable: say "Project policy not read" and ask which framework to use. Never
pick one because a folder exists.

## Check for overlap, twice

A spec duplicates work more expensively than a card does, so look before you write and again
before you file. Three sources, all live, through the reads the Mode table names: the **register** (`register.overlaps`) for
in-flight changes and planned areas; the **tracker** in the Project's team, every open
state plus cards closed or cancelled in the window; and **open pull requests** in the Project's
repos by key nouns and by the paths the change would touch. Grade each hit same, partly or related.
The sources, the 30-day window, the grades and the filing path are in `references/holds-and-filing.md`,
the one text `factory-intake` reads too. A **same** hit means extend that change or card instead of opening a parallel one. Show the
requester an overlap and advice section when you read the spec back, and put the same text, with a
`Dedup key:` line, in the planning card or change proposal. Immediately before filing the cards,
run the check again; if a new hit appeared, show it and ask again. After filing, apply the
tie-break in `factory-intake` (earliest card with the same dedup key survives).

## Size the work first (one spec standard, sized to the work)

| The request is | Path | What exists afterwards |
| --- | --- | --- |
| A bug, a chore or a small change one builder lands in one PR | **Card** | One card to the intake standard. Use `factory-intake`; no spec files. |
| A feature: more than one card, or a design decision to record | **Change** | One OpenSpec change in the store; its cards carry `Spec:` lines. |
| A large feature across repos that needs the owner's sign-off | **Change + design doc** | The change, plus a short design doc in the design folder whose merge triggers the sign-off rail. Cards are filed only after sign-off. |

When unsure, ask one question: "is this one change or several?" A card that grows a second PR is
a change; do not stretch a card to avoid writing a spec.

## Steps (change path)

1. **Search first.** Run the overlap check above, and look in the store for an active change or a
   current spec covering this (`openspec list --json`, `openspec show <id>`). Extend an existing
   change rather than open a parallel one.
2. **Explore if it is fuzzy.** When the requester is still deciding what they want, use
   `openspec-explore`: think aloud with them, read the code, write nothing yet.
3. **Clarify (the gate).** List every point that would change scope, observable behaviour,
   compatibility or acceptance as a lettered question: `Qn — <question>? A) <option — consequence>
   B) <option — consequence> Default: <letter> — <why it is safe>`. No prose questions. Minor points
   you decide yourself and record as assumptions. Do not pass this step with a material question
   open; parking here with the questions asked is a finished state, not a failure.
   **Always ask this one, whatever else is clear** (`references/holds-and-filing.md` names the
   markers): `Qn — Is any part experimental, optional or to wait until the rest is done?
   A) None. B) Split it into its own feature: filed as its own parent, parked with a
   <!-- backlog-hold --> line, approved on its own. C) Keep it here as a held group: marked
   <!-- group-hold: <condition> (<who>, <date>) --> on its checklist line. D) Keep it here, ordered
   last: a `Needs:` line naming every other group.` Recommend B for an experiment or a trial, D for a
   plain "after the rest", C only when the part cannot stand as a feature of its own. Default: A only
   when the requester has said nothing waits. Name the part's groups in the answer, and carry it:
   B means two changes and two parents (the second one's cards are never filed until its hold lifts),
   C a `group-hold` on that group's line, D the `Needs:` line in `tasks.md`.
4. **Propose.** Run `openspec-propose` against the Project's store: it scaffolds the change and writes
   `proposal.md`, `specs/<capability>/spec.md`, `design.md` (only when a decision needs explaining)
   and `tasks.md` from the CLI's own templates. Hold each artifact to `references/change-bar.md`.
5. **Validate.** `openspec validate <id> --strict` must pass before anyone else reads it.
6. **Analyze before filing** (`references/cards.md`, the checklist): every scenario maps to exactly
   one `tasks.md` group, no group exceeds one PR, no two groups rewrite the same surface, every deferral points at a live
   card, and the security, tenancy and modularity answers each have a card that delivers them.
   Then check each card against the design it cites (the design check, `references/cards.md`).
7. **Land the change** in the store through a reviewed PR, the same as code. Push the branch from
   the shell, show the person the pull request's preview (repo, head, base, title, body) and, once
   they confirm it, open it with `action_run` `repository.pull_request.open`. When the platform
   refuses, report it in the platform's own words ("No repository … in this workspace", "Pull
   request actions are not on for this workspace", or the level refusal) and open nothing another
   way: no `gh pr create`, no token asked for. A change that cites an unmerged path is invisible to
   the builder.
8. **Re-check overlap, then file the parent and the first wave** (`references/cards.md`, "Rolling
   waves"). The spec stays whole: the full change and its `tasks.md` groups, each with its real
   prerequisites, are written and landed up front. The **feature parent card is the map**: its
   description lists every group as one checklist line, a placeholder with no acceptance criteria,
   and no child card is filed for a placeholder. A group held by answer C carries its
   `<!-- group-hold: ... -->` marker on that line and is never filed while it stands; the parent
   also carries the `wave_size: N` line. File only groups whose prerequisites are all merged
   (or that have none), at most `wave_size` open children per feature (`all` files every ready
   group at once, as before rolling waves). Each wave card is a group
   detailed **now**, against current `main`: re-read the files and functions it touches, then
   state the deliverable, the check and what is out of scope. Each card has its
   `Spec:` line, its own deliverable and check, its `Design check:` line, and the intake standard's labels. Cards land in
   the backlog state when the change waits on sign-off. A card that must wait carries a
   `<!-- backlog-hold: <condition> (<who>, <date>) -->` line or a `blockedBy` relation, never a
   prose-only hold: run `python3 ops/prose_hold.py check --description-file <draft>` on each card
   first (`references/cards.md`, "Holds"); exit 1 means a prose hold to fix before filing.
   **The parent writes the programme record.** Once the parent is filed and read back, call
   `action_run` `programmes.programme.write` with `orchestrator_id`, `parent` (the parent's id),
   `spec` (the change path), `wave_size` and every `tasks.md` group, each with `number`, `title`,
   `needs` and, where a group-hold marker stands, `hold` (its condition). Then file each wave card
   with `programme` and `group` on `work_item.item.file`: the platform marks that group filed and
   writes the parent's checklist, so do not hand-tick it while a record exists. When the
   `programmes.programme.write` result reads `approved: true` (a spec already merged approves its
   programme), ask nothing and call no approval: say the programme is already approved. Otherwise ask the person
   once: "Approve this programme for automatic next waves? A) Yes. B) No, a person runs each next
   wave." Call `programmes.approval.give` only on A. When the platform refuses it with
   `PROGRAMME_LEAD_DENIED` (the person is below lead), say "only a lead approves; your lead approves
   it" and record nothing.
   In MCP mode each card is one `action_run` call with `work_item.item.file` and a `request_key` of
   the change id plus the tasks group number, so a retry files nothing. The call carries `state`,
   `labels`, `repo` and `project` by name when the team's tracker takes them (Linear does); the
   `Labels:` line is only for a team whose tracker takes none. It also carries the `read_id` of the
   register read (the re-check before filing) as `overlap_read`; no `read_id` (not read, refused): none sent. A person sees each preview
   and says yes before it runs; an agent's call that its grants do not cover becomes an approval
   request, reported as waiting, not filed. If a filing result names a same hit you had not shown,
   stop filing, show it and ask again.
   **Read each card back before the next one.** After every filing that answers success, call `get`
   kind `work` on the returned key and report the card as filed only when the read carries a
   tracker link (`url`) and a state. When it does not, say in one plain sentence that the card is
   in the platform's store only and not in the team's tracker, give its key and id, and stop: file
   no further card of the change and set no delegate, state or relation on it. The read must also
   show the state, repo label and Project passed; the report names any missing as not set, and for
   a team whose tracker takes none never implies the `Labels:` line was applied.
9. **Archive when the last card merges.** `openspec-archive-change` folds the deltas into
   `openspec/specs/`, so the specs stay the record of what the system does. Make that the last
   card's done step, or say whose it is.

The design-doc path adds one step between 3 and 4: write the design doc
(`references/design-doc.md`) so the owner signs off the *what* and the *why* before cards exist.
The design doc carries the user stories, open questions, plan, security answers and slices; the
OpenSpec change carries the testable requirements. Do not copy one into the other: link.

## Next wave

Why waves: a plan written weeks ago is stale by its later groups. Each wave is the moment to check
the plan still holds: what was built, what moved, what something else already delivered. That is
the **Adapt** step below, mandatory on both paths. Without that check, filing everything at once
with dependencies would be just as good.

`next wave <feature parent>`: read `list` kind `programmes` (with `orchestratorId`) and take the
record whose parent is the card. Save it to a file and run `scripts/waves.py plan --record <file>
--report`: it selects ready groups from the record's group states, needs and holds, up to
`wave_size` open. Say the plan came from the programme record. Run **Adapt** (below) on the
groups it picked, then file each group Adapt leaves with `programme` and
`group` on `work_item.item.file`; the platform marks the group filed and writes the checklist.
**A parent with no record:** say "this programme has no record yet; the runner writes one on its
next pass", file nothing, and do not fall back to the checklist. The `tasks.md` and `--parent`
path below is only for a factory with no platform.

**When `tasks.md` disagrees with the record.** Before planning, read the change's `tasks.md` from
the default branch and compare its groups' `number`, `title` and `needs` with the record's; never
compare `hold` (the sync keeps every hold the record has, and holds a group new to the record only
when its `tasks.md` heading carries a `group-hold` marker). A group that `tasks.md` no longer has
and the record holds as filed, merged or held is not a difference: the sync keeps it. When they
differ (a spec change amended `tasks.md`), the record is stale: call `action_run`
`programmes.programme.sync` with `orchestrator_id` and `parent` only. The platform reads `tasks.md`
from the default branch itself, so pass no groups. Then read the record back (`list` kind
`programmes` with `orchestratorId`) and check the result's `changed`, that each group filed or
merged before is still filed or merged, and that the programme's `approved` reads as before; when a
state or the approval was lost, say so and stop. Plan from the record read back. On `changed: true`,
add a `Record updated: <what changed>` line to the block. On `changed: false`, add none, and when the
record still disagrees with `tasks.md`, say so and stop. When the answer is `Nothing changed: …`, or
the call is refused, stop: quote the platform's words, file nothing, and do not rewrite the record
another way. Never plan from a record that disagrees with `tasks.md`, and never edit `tasks.md` from
here.

Without a platform: read the parent's checklist and the change's `tasks.md`, and list the
children (open and merged). Merged groups are ticked. A group whose checklist line carries a
`group-hold` marker is skipped: say which group and its condition. When every group still to file is
held (or needs a held one) and none is open, file nothing and report `waiting-on-owner`, naming the
held groups and their conditions. Count the open children; if that is already
`wave_size`, file nothing and say so. Otherwise file the next ready groups (prerequisites merged, no
surface shared with an open child) until `wave_size` are open, each detailed against current `main`
as in step 8 and with the same overlap check, `request_key` and holds. Then tick the parent's
checklist in its description. When the change itself has moved on, update the description of the
group (and `tasks.md` through a reviewed PR), never a comment. `scripts/waves.py plan --parent <parent description file>`
(which reads the holds and the `wave_size:` line) and `checklist` do the selection and the lines (for both OpenSpec groups and spec-kit phases); the
tracker calls stay yours. For spec-kit, the change's `tasks.md` is the feature folder's.

**State of a filed wave card.** A wave card is filed in **Todo**: the wave only picks ready groups,
so the card is ready to build. A `group-hold` group is never filed (it is skipped, as above).
Backlog applies only to a card that itself carries a `<!-- backlog-hold: … -->` line or a
`blockedBy` relation, or whose change waits on sign-off (step 8). Say the state outright in the
filing, and name it per card on the `Filed:` line.

### Live needs check (before filing any group)

Before filing a group, read the programme record's `waiting_on` for it and check **every** need
against live state, not against the plan: its own programme's groups (merged, not just filed),
other programmes' groups (read their records), and live settings (read the setting itself).

- File nothing for a group while any need is unmet.
- Never file on a card's or a ruling's word that a precondition holds: a card says it is Done, a
  ruling says a setting is on. Read the group, PR or setting itself; if it cannot be read, the need
  is unmet.
- Report such a group under `Held:` in the block, naming the need (`Held: group 25 — needs
  programme X group 3 merged (open)`). A held group is not Already built and not Revised.

### Adapt (mandatory, before each ready group is filed)

Each wave is planned against what the earlier waves really built, so never file a picked group as
the plan wrote it without these steps, on either path above:

1. **Read what was built.** For the cards the group needs, and for every card of the programme's
   last wave: each merged PR's changed files, the names (functions, tables, flags, files) it added
   or renamed, and the follow-ons, deferrals and residue cards it declared.
2. **Already built?** Search three sources for the group's deliverable: the tracker's Done cards
   and the merged PRs, by its key nouns and the paths it touches, including split cards
   (`<n>a`/`<n>b`) and cards filed outside the programme; and the Project's **feature register**,
   `register_overlaps` with the group's deliverable text. A `same` hit in the register is built.
   When the register answers keyword-only, its matches are weaker: say so on that group's
   `Adapted:` line (finding `register: "keyword-only"`). When it is built, file nothing for it: add an
   `Already built: group <n> — <card or PR>` line to the block, and the loop marks the group in the
   record.
3. **Still true?** Check the group's `tasks.md` text against `main`: `scripts/waves.py stale` for
   the paths, then each function, table, flag and file it names. Find where the code went.
4. **Adapt or ask.** A small difference (a path, a name, one more step, a prerequisite delivered
   under another name) is fixed in the card's description before filing, with an
   `Adapted: group <n> — <what changed since the plan>` line. A difference that changes what the
   group delivers, or its order, files nothing for that group: it goes on the `Revise:` line, which
   the loop sends to the factory's lead. A named path whose new home you cannot find is a revise,
   never a guess. Never edit the change files from here.
5. **Show it.** `scripts/waves.py adapt <plan.json> --findings <findings.json>` takes the picked
   groups and, per group, what you found (`built_by`, `register`, `stale`, `moved`, `changes`, `revise`), and
   prints the groups still to file and the block's lines.

The run ends with the NEXT WAVE PLANNED block. Adapt adds three optional lines to it, the live needs check a `Held:` line, and a synced record a `Record updated:` line:
`Already built:` and `Adapted:` (one per group, repeatable) and one `Revise:` line, which carries
every revised group, separated by `;`, because the block takes that field once:

```
📋 NEXT WAVE PLANNED — <Next wave card>
Parent: <parent>
Wave size: 3
Filed: <key (Todo), key (Backlog), or none>
Held: group 25 — needs <the unmet need, named>
Already built: group 23 — <card or PR>
Adapted: group 24 — `ops/old.py` is now `ops/new.py`
Revise: group 26 — its table was replaced by the key-pair store
Record updated: group 27 was added to tasks.md
```

## Refresh

`refresh <card>`: before a Backlog card moves to the ready state, re-read it against current `main`.
For a spec-kit card, re-read the feature folder's `tasks.md` from the default branch too. Check
each file, function, table and path it names (`scripts/waves.py stale` lists the paths that
no longer exist), find where the code went, and rewrite the card's description where it has moved:
paths, line anchors, signatures, deliverable and check. Keep its `Spec:` and `Design check:` lines
current and say what changed in a `Refreshed <date>` line. A revision goes in the description,
never in a comment. This is how a feature filed before rolling waves keeps its cards: its
Backlog cards are the placeholders, and none is promoted unrefreshed.

## Steps (spec-kit flow)

spec-kit's commands author the spec; this skill adds the overlap check, sizing, slicing into
cards, the gate and the register. Use the repo's own installed copy when it has one (a `.specify/`
folder from `specify init`, with its `/speckit.*` commands); otherwise install the CLI pinned as
`speckit_cli` in `assets/cli-pins.yaml` and run `specify init --here` in a branch, never a newer one.

1. **Search first.** The overlap check above, plus the repo's `specs/` folders: a feature folder
   already covering this is extended (`/speckit.specify` on its branch), not duplicated.
2. **Constitution.** `.specify/memory/constitution.md` holds the project's standing rules. When it
   is missing or still the template, run `/speckit.constitution` with the repo's standing
   rules, and land it before any feature. Builders are handed it on every card.
3. **Specify.** `/speckit.specify <the request>` creates `specs/<NNN-feature>/spec.md` and its
   branch. Hold it to the same bar: observable behaviour, no tech in requirements.
4. **Clarify (the gate).** `/speckit.clarify`, then every remaining `[NEEDS CLARIFICATION]` and
   every material point becomes a lettered question as in the change path. The spec carries no
   open marker before the next step.
5. **Plan.** `/speckit.plan` writes `plan.md` (and its research, data model and contracts). The
   design-doc path writes its design doc here and waits for sign-off, as with OpenSpec.
6. **Tasks.** `/speckit.tasks` writes `tasks.md`. Then `/speckit.analyze` for consistency, and
   the Analyze checklist (`references/cards.md`) with each user story in place of a requirement.
7. **Land the feature folder** and the constitution through a reviewed PR. Builders are given
   the constitution, `plan.md` and `tasks.md` from the default branch, so an unmerged folder is
   invisible to them.
8. **Re-check overlap, then file the parent and the first wave:** the rolling-wave rules of the
   change path's step 8 apply, with a `tasks.md` **phase** as the group. A spec-kit wave is a set
   of phases: Setup and Foundational go first, because they block every story; then the
   user-story phases in priority order (P1, P2, ...), and stories spec-kit marks `[P]` can share a
   wave. The parent's checklist lists every phase with its task ids; each wave card names its task
   ids (`T012–T018`) and carries `Spec: specs/<NNN-feature>`. Holds and the prose-hold check are
   the same as the change path's step 8. spec-kit's own flow is untouched: its commands still write
   `spec.md`, `plan.md` and `tasks.md` in full.

**`/speckit.implement` is never used.** The cards and the factory's routed build, independent
review and merge gates replace it. A tasks.md checkbox is ticked by the card's PR, not by a run.

## Changing framework is forward-only

A Project's framework can change; nothing is converted. Each spec keeps the framework it was
written in: a card's `Spec:` line picks its reader by its shape (`openspec/changes/<id>` or
`specs/<NNN-feature>`), never by the Project's current setting, and the register reads every
framework's specs present in the repo. Write new specs in the new framework only, and never move
or rewrite an old one to match.

## The `Spec:` line

Every card filed from a change carries one line of its own in the description:

```
Spec: openspec/changes/<id> — <Requirement name>; <Requirement name>
```

A spec-kit card's line is `Spec: specs/<NNN-feature>`, with no names after it: the card's own
text names the tasks it delivers. For OpenSpec, the names are the `### Requirement:` headings the card delivers, copied exactly. Leave the names
(and the `—`) off only when the card delivers the whole change. The builder reads the change's
proposal, design and cited specs before coding; the reviewer grades every GIVEN/WHEN/THEN under the
cited requirements as met or not met, and an unmet scenario sends the PR back. So cite only
requirements this card's PR can fully meet. The line adds the spec; the card still states its own
deliverable and check.

## The `Design check:` line

Before filing, compare each card with the design it cites (the change's proposal, design and cited
specs, and the design doc when there is one) and write one line of its own in the description:
`Design check: matches`, or `Design check: differs: <what>, ruled by <the ruling>`. A card that narrows,
drops or contradicts a design requirement with no recorded ruling is not filed: fix the card, or ask the
architect for the ruling first. No design cited: `Design check: none cited`. The builder repeats the
result in its PR.

## No shell? Draft and hand over

An agent that cannot run commands or commit (a chat agent) still owns the conversation:

1. Run steps 1 to 3 with the requester through the platform MCP's reads.
2. Draft the change as text, artifact by artifact, using the shapes in `references/change-bar.md`
   (the CLI's own templates, reproduced there).
3. File **one** card (MCP mode: through `work_item.item.file`) to the lander (the seat or team the requester names; none named: undelegated), holding the drafted
   files verbatim, the change id, and the deliverable "the change is in the store, its pull request
   is opened through `repository.pull_request.open` (never `gh pr create`) and
   `openspec validate <id> --strict` passes". That card is the only one filed now.
4. Tell the requester the build cards follow once the change merges, and who files them.

Never guess that a draft validates: say it has not been validated yet.

## Rules (each has bitten a factory)

1. **The spec outlives the chat.** A decision that changes scope goes into the change (or the
   card), marked `revised <date> — authoritative`. Comments and chat are invisible to builders.
2. **Cite the standing rules, never restate or fork them.** The repo's standing rules
   are the constitution. A feature that needs a new standing rule is the owner's decision,
   recorded in those documents, not in the spec.
3. **No tech in requirements.** Requirements say what is observable; the stack and architecture go
   in `design.md` or the design doc's plan.
4. **No "as discussed".** Builders read only the card and the change.
5. **Never file cards from an unsigned design doc** or before the change is on the default branch.
6. **Analyze is cheap, rework is not.** Run the checklist every time before filing.
7. **Nothing names a model, a seat or a person in a requirement.** Those are routing.
8. **One ASCII card id per card or PR text: the card it completes.** The tracker links every plain
   key and closes it on merge. Write every other id with a non-breaking hyphen (U+2011), and never
   write "fixes", "closes" or "resolves" before an id.

## Not adopted from spec-kit (revisit only with cause)

* Script-enforced phase gates: discipline and review gates are enough so far.
* A per-feature artifact tree beside an OpenSpec store: a Project has one framework at a time, so
  new specs have one source of truth.
* A single-agent task executor (`/speckit.implement`): the factory's routed build, independent
  review and merge gates do that job better.
