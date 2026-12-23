# Gathering the snapshot

Read each source once, now, through the platform MCP, and keep only the fields in
`references/sections.md`. Write the snapshot to a scratch file outside any repository. Times are
UTC ISO strings, exactly as the reads return them.

## The platform MCP's reads

Every source comes from the platform MCP, and the snapshot's `read_via` names the read
behind each one. Keep only the fields `references/sections.md` lists; a field a read does not give
is left out, never guessed. Every read here that takes a factory is passed the settled factory's
`orchestratorId`, and the snapshot's `factory` names it: `{"name": ..., "workspace": ...,
"source": "request" | "choice" | "repository" | "only", "first": true}` (`first` on the session's
first answer only).

| Source | Read | `read_via` |
| --- | --- | --- |
| `cards` | `list` kind `work` with `orchestratorId`, filter `state` for each open state (and always `state` beside `labels`), then once more for `completed` and `canceled` with `created_after` at the window start; never `limit` | `list kind work` |
| stuck cards | `list` kind `stuck_cards` with `orchestratorId` and `older_than_minutes` from `stuck_hours`; it gives no holder today, so `delegate` stays unset | `list kind stuck_cards` |
| `prs` | `list` kind `prs` with `orchestratorId`, `state` open, then merged with `days` covering the window, per repo of the Project; never `limit` | `list kind prs` |
| `fleet` | `list` kind `quota` with `orchestratorId` (each agent's windows and collector failures) for `seats`; `list` kind `routing` with `orchestratorId` inside the window for `rail_errors` | `list kind quota` |
| `overlaps` | `register_overlaps` for the Project (a person's sign-in; an agent is not offered it) | `register_overlaps` |
| the headline counts, and `cost`: the overview's spend over the last 7 days (`last_7_days` under `spend`: `total_usd`, `metered_usd`, `subscription_usd`, `list_price_usd`, and `subscription_other_currencies` when it is there) with `"period": "7d"`; never sum or convert them. For today's figures instead, `today` under `spend` with `"period": "today"` | `workspace_overview` with `orchestratorId` | `workspace_overview` |
| `flow_health` | `list` kind `flow_health` with `factory_id` set to the settled `orchestratorId`: copy its one row as it comes, keeping `factory_id`, `evaluated_at`, `age_minutes`, `current`, `silence_limit_minutes`, `reason`, `verdict` (`state`, `signals`, `not_applicable`, `reason`), `areas` (each area's verdict), and `signals`, the reading document (its `paused` and its inner `signals` map: each signal's `title`, `unit`, `window`, `area`, `state`, `value`, `threshold`, `refs`, `unknown_sources`, `reason`); put the factory's open incidents the row carries in the row's `incidents` (`id`, `signal`, `opened_at`, `acknowledged_at`). A row with no `verdict` keeps it as `null`: never fill it in. Not found or failed: `unread` with the read's error | `list kind flow_health` |
| `incidents` | `list` kind `incidents` with `factory_id` set to the settled `orchestratorId`, `open` true and `days` 90; keep each row's `id`, `signal`, `opened_at`, `acknowledged_at` | `list kind incidents` |
| `questions` | `list` kind `questions` with `orchestratorId`, twice: with `may_answer` true, whose rows (`label`, `card` `key`, `question`, `answer_role`, `opened_at`, `due_at`) go in `may_answer`; and without it, whose row count is `open`. Page each with `cursor` (50 a page) until there is no next page | `list kind questions` |
| `waiting` | `list` kind `factory_waiting` with `orchestratorId`, paged with `cursor` (50 a page) until there is no next page; keep each row's `kind`, `id`, `title`, `card` `key`, `pr`, `waits_on`, `opened_at`, `due_at`, `overdue`. Refused because the people queue is off for the workspace: `unread` with that reason | `list kind factory_waiting` |
| `programmes` | `list` kind `programmes` with `orchestratorId`, as it comes (the factory's order); keep `parent`, `approved` and each group's `number`, `title`, `state`, `hold`, `card` | `list kind programmes` |
| `advisor` | two reads of the settled factory: `list` kind `advisor_proposals` with `orchestratorId` (action `advisor.proposals.list`), kept as `proposals`, its rows as they come (open ones first, then past ones, each with `state` and `age_seconds`; the script counts only the open); and `list` kind `advisor_state` with `orchestratorId` (action `advisor.state.get`), kept as `state` as it comes (`enabled`, and `last_run`, the run's row with `ended_at` and `outcome`, or null). A read that fails is named `advisor` under `unread` with its reason; never leave `proposals` out of an advisor that is on | `list kind advisor_proposals`, `list kind advisor_state` |
| `role_scorecards` | `list` kind `role_scorecards` with `factory_id` set to the factory's id, the rows as they come (`template` `planner` or `verifier`, `roles`, `window`, `computed_at`, `measures`; each measure `value`, `people`, `flag`, or `unreadable` / `not_applicable` with `reason`). A factory out of reach answers not found: say nothing of it. A read that fails is named `role_scorecards` under `unread` with its reason; no rows is `[]` | `list kind role_scorecards` |
| `rulings` | `list` kind `rulings` with `orchestratorId`, the first page only (newest first); keep each row as it comes | `list kind rulings` |

These three read the platform, not the tracker, so a workspace whose cards the platform alone holds
gathers them the same way. A factory the person has no level on answers not found to each; the
report then says "There is no such factory." and reads nothing else, as the `factory` skill's §1 does.

**All factories.** Gather one snapshot per factory, each from its own reads with its own
`orchestratorId`, and put them in a list: `{"generated_at": ..., "workspace": ..., "factories":
[<snapshot>, ...]}`, where each snapshot carries its own `factory` (source `request`). Never merge
two factories' rows into one snapshot and never add their figures.

A read that fails or is refused goes under `unread` with the read and its error
(`{"source": "flow_health", "reason": "list kind flow_health failed: <error>"}`); one of the two questions
reads failing makes `questions` unread. The report never fills an unread source in, and never calls a
factory healthy without its reading. Who holds a card, the gate mode and rule speed have no MCP read yet: they are named under
`unread` (for holders: `{"source": "holders", "reason": "who holds a card is not read: list kind stuck_cards gives none"}`).
Put the Project's or workspace's name in `workspace`, and any setting the person gives (their
timezone, a stuck threshold) in `settings`; then run `status.py render --snapshot <file>`. For a flow
question, make the health read alone (after the read that settled the factory), gather only `factory`,
`flow_health` (the row, with its `incidents`) and `unread`, and run `status.py flow --snapshot <file>`.
