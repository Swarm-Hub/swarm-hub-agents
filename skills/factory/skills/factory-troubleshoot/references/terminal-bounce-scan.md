# The terminal-bounce scan: fix the system, not just the card

A card family that bounced between build and rework until the rework rail stopped it has already
cost several builds and reviews. The rail's own question asks how to route *this card*. The scan
asks the other question: **did something in the factory make the bounce likely, and is there one
small durable change that would stop the next family doing it?**

Two rules: **attribute before proposing**, and **not every failure is a system gap**.

The scan proposes; it never changes the factory. It edits no skill, prompt, rail, hook, doc or
test, and opens no PR. Its output is a new card, so it is drafted, read back to the requester and
filed only on their yes (the skill's authority table).

## When it runs

Once per trigger, never on a schedule:

* **Terminal bounce:** a card carries the `terminal_marker` in a comment.
* **Repeat trip:** a seat's breaker tripped again without recovering. The subject is the seat; read
  the inputs below as its trip notices, its recent runs and the cards it was on.

**Dedupe.** The scan's card carries `<!-- terminal-bounce-scan card=<KEY> -->`. Search the
tracker, open and closed, for that marker first; a family that already has one is not scanned
again unless a later bounce post-dates it.

## Inputs (read-only)

Newest evidence first. Note which could **not** be read; a gap is reported, never treated as
nothing there.

| Input | Where |
| --- | --- |
| The card and its rework children | `get` kind `work`: description, comments, bounce counters |
| The PR body and its checks | `get` kind `prs` on the family's PR |
| The verdicts | `list` kind `verdicts` with `orchestratorId`: each review at each head, with its blocking finding |
| The rails that ran | `list` kind `routing` with `orchestratorId`, for the card key, in order |
| The prompts and skills that ran | the build and review prompts at the commit the build ran on |
| The plan, if one exists | the plan section of the PR body; its absence is not a finding |

## Method

1. **Reconstruct.** One line per bounce: the blocking finding, its class (spec miss, test gap,
   wrong tier, red check, stale body, conflict), and whether the next build addressed it.
2. **Attribute each bounce** to exactly one cause, with evidence:
   * **Card** — the description was ambiguous, contradictory or missing a check.
   * **Prompt or skill** — a template, rule or skill step was absent, wrong, or misread.
   * **Rail** — a gate, router or sweeper acted wrongly or not at all.
   * **Reviewer** — a finding was wrong, contradicted an earlier review, or moved the goalposts.
   * **Builder** — the work was wrong and every rule that applied was clear.
   * **One-off** — the card was unusually hard, or an external dependency failed.
3. **Systemic?** Only if the same failure would plausibly recur on a different card: another
   family bounced for it, or the rule it broke is missing or unclear. Builder error under a clear
   rule, and one-offs, are not system gaps; saying so is a valid result.
4. **The smallest durable change,** if any. Prefer, in order: a one-line clarification to an
   existing rule, a missing step in a template or skill, a test or guard that fails loudly, a new
   rail. Name one change; if two seem needed, name the one that would have stopped the earliest
   bounce.
5. **Name the component and quote the lines:** `path:line`, the current text, the replacement,
   and whether the path needs the owner's review under the workspace's review policy.

## Output: one card, drafted for confirmation

Title: `Terminal-bounce scan: <KEY> — <proposal in six words, or "no system change">`, with the
owner label. The body is the decision block, then the evidence:

```
<!-- terminal-bounce-scan card=<KEY> -->
<decision_header> — <KEY> bounced to its terminal limit; apply the proposed system change?
A) Apply — file the change below as a build card — <one-sentence consequence>
B) No system change — it was a one-off; close this card with the attribution as the record
C) Different change — the owner names it; the scan's evidence stands
Recommend <A or B>.
Default if no answer by <date + 7 days>: B
```

Then **Attribution** (one line per bounce: cause, evidence tier, `path:line` or link),
**Proposal** (component, quoted lines, replacement, review cost) or `No system change: one-off —
<why>`, and **Not read**. The default is always B: an unanswered proposal never changes the
factory.

The scan never re-rules the card itself (split, ride, promote): that is the rail's own question
with its own default.
