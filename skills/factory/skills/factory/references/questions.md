# Questions: list and answer the ones waiting on the caller

The front door handles this route itself; there is no sub-skill. Settle the factory first (§1 of
`SKILL.md`) and open the answer with its factory line. A question here is one open decision on a
card of that factory. Opening, reopening or raising a question is not a route of this door. The
check-in (`references/check-in.md`) covers questions too, beside everything else that waits on the person.

## List

Read `list` kind `questions` twice, each with `orchestratorId` set to the settled factory's id, and
page each with `cursor` (50 a page) until there is no next page:

1. with `may_answer` true: the questions the caller may answer;
2. without `may_answer`: every open question of the factory.

Rows come oldest first and carry `id`, `card` (`key`, `title`), `label` (`Q<n>`), `question`,
`options`, `answer_role`, `due_at` and `age_seconds`. An answered question is never listed.

Under the factory line, list each question the caller may answer, oldest first: its card key and
title, its `Q<n>`, the question, each lettered option, its age, and the due time when it has one.

**Nothing waiting.** With none to answer, say "No question is waiting on you", and give the count
waiting on others: all open questions (read 2) less those the caller may answer (read 1). An agent
gets the same line: for an agent, `may_answer` true returns none, because an agent answers no
question.

## Answer

The person names the question (its card and `Q<n>`) and a letter. Match the card and `Q<n>` against
the rows of read 1; a question that is not there is not one they may answer, so say that and make
no call. Check the letter is one of the question's options before any call; if it is not, say
which letters it has and ask again.

Run `action_run` with `work_item.decision.answer`, `decision` as the row's `id` and `letter` as the
letter. It returns a preview: show it, and run it only after the person says yes. An agent answers
no question and is not offered this action.

## Read back

Report the question answered only when both hold: the action's result says `status` answered with
that letter, and a fresh read of `list` kind `questions` with `orchestratorId` no longer lists it.
Then say "Answered <letter> on <card> <Q<n>>".

* **Already answered.** A result with `changed: false` and `already_answered` means the first answer
  stands. Say "already answered <letter>; yours is kept as a comment only", with the letter that
  stands.
* **Refused.** A refused call (for example "Only a person allowed to answer this decision can answer
  or reopen it") is reported as refused, in the platform's words, and the question as still open.
  Never say it was answered, and do not retry with another route.
* A result that is neither answered nor refused is reported as it came, and the question as not
  confirmed answered.
