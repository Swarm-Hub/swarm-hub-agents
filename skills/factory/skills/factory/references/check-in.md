# Check-in and rulings: what waits on the person, and a ruling in one line

The front door handles both routes itself; there is no sub-skill. Settle the factory first (§1 of
`SKILL.md`) and open every answer with its factory line. Connection first (§0): with no platform MCP,
say which of the three cases you found and how to connect, check again, and list nothing from memory.

## Check-in

### List

Read `list` kind `waiting` with `orchestratorId` set to the settled factory's id, and page it with
`cursor` (50 a page) until there is no next page. Rows come oldest first and carry `kind` (question,
approval, request, task, secret, merge_gate, proposal, incident), `id`, `title`, `card` (`key`,
`title`), `pr` (`repo`, `number`), `level`, `opened_at`, `due_at`, `overdue`, `detail` and `answer`,
how it is answered: an action with its input, or a portal page (`how` page, `path`). An agent gets
none: nothing waits on an agent.

When a question is listed, also read `list` kind `questions` with `orchestratorId` and `may_answer`
true (paged the same way) for each question's `options` and `default_letter`, matched by `id`.

Show the list under the factory line, numbered, oldest first. Script path: put `factory`,
`platform_url` (this plugin's `PLATFORM_URL` setting), `waiting`, `questions` and `unread` in a
snapshot and run factory-status's `python3 scripts/status.py checkin --snapshot <file>`; show its
output as is. Tool-only, write the same lines from factory-status's `references/sections.md`
("The check-in").

* **Nothing waits:** "Nothing waits on you in <factory>", under the factory line.
* **The people queue is off:** a read refused because the people queue is not switched on for the
  workspace is said in one line; then list the questions route's way (`references/questions.md`,
  read 1) and say that only questions were read (snapshot `people_queue` `"off"`).
* **Any other failed read** is named with its error, and nothing is listed.

Then take the items one at a time, in that order.

### A question

Show the question and its lettered options, the raiser's recommendation first: the option whose text
says "(recommended)", else the question's `default_letter`, else no mark. Take a letter and, if the
person gives one, a reason (at most 2000 characters). Check the letter is one of the options before any
call. Run `action_run` with `work_item.decision.answer`, `decision` as the row's `id`, `letter`, and
`reason` when there is one. It returns a preview: show it, and run it only after the person says yes.
The questions route's read-back rules apply (`references/questions.md`, "Read back").

### A task

A thing a person must do. A row of kind `task` is one, and so is a row of kind `step`: the platform is
renaming that kind, and an older platform still returns `step`. Call it a task either way.

Show its title, its instructions where the row carries them, and its `detail` (the reason it was
reopened). Take done or cannot and a note (1 to 2000 characters; the note is required). Run
`action_run` with the action the row names in its `answer` field (`approval.task.answer`; the old
`step` action is deprecated), giving its input as the row's `answer` names it
(`taskId`) set to the row's `id`, plus `outcome` (`done` or `cannot`) and
`note`. Never use an action name the row does not name. Show the preview, and run it only after the person says yes.

### Every other kind

An approval, a rail's request, a merge gate, a secret, a proposal and an incident are given as their
page and answered nowhere in the conversation:

* an answer that is a page (`how` page): the portal address (`PLATFORM_URL`) plus its `path`; for an
  approval, `approvals_open` with its `id` hands the person the same link;
* a merge gate names its pull request as `owner/repo#n` and its card, answered in the portal;
* never close a merge gate or acknowledge an incident from the check-in, even when the row names the
  action that would, and never ask for a secret's value: it is typed on the secret's page only.

### Read back

Re-read `list` kind `waiting` with `orchestratorId` after the answers. A question is answered only when
the action's result says `status` answered with that letter and the fresh read no longer lists it
("Answered <letter> on <card> <Q<n>>"). A task is closed only when the result carries its outcome and
the fresh read no longer lists it. A refused call is reported as refused, in the platform's words, and
the item as still open; never retry it another way. Script path: add `answered` (each with `kind`, `id`,
the letter or outcome, the reason or note, and the action's `result` or the platform's `refused` words)
to the snapshot with the fresh `waiting` and render it again.

## Ruling

A message that starts "ruling:" asks to record a standing ruling on the settled factory.

1. Split the sentence at its "because": the text before, the reason after. With no "because", ask once
   for the reason; record nothing without one.
2. Show what will be recorded: the text, the reason, and the factory it stands on (its name). It is
   recorded on the workspace instead only when the person says "workspace ruling"; that is never the
   default.
3. Run `action_run` with `rulings.standing.record`, `orchestrator_id` as the settled factory's id (left
   out for a workspace ruling), `text` and `reason`. Show the preview, and run it only after the person
   says yes.
4. Read it back from `list` kind `rulings` with `orchestratorId` (newest first): say "Recorded on
   <factory>: <text> — <reason>" only when the newest current ruling there carries that text.
5. A refusal (only a lead or above on a factory, or a workspace owner or admin on the workspace, may
   record one) is reported in the platform's words, and nothing is recorded another way.

An agent is not offered `rulings.standing.record`: say so in one line and stop.
