---
name: factory
description: "The one front door to the factory, behind /factory. Works out what the person wants (new work, a spec, a status question, something stuck, what waits on them, a ruling), settles which factory and Project it is for (the request, a choice made in the session, the current repo or the only one, else it asks), names the factory first in every answer, switches on 'use factory X', and runs the right skill: factory-intake for a card, factory-spec for a feature, factory-status for what is happening, factory-troubleshoot for why something is not moving; itself it answers open questions ('/factory questions'), runs the check-in of what waits on the person ('/factory check-in') and records a ruling ('ruling: … because …'). Works through the platform MCP only. Use for any request to add, build, fix, specify, check on or unstick work the factory builds, e.g. '/factory add dark mode', '/factory what's stuck?', '/factory why is this PR waiting?'. Publishing a skill is the workspace pack's factory-publish, not a route here."
license: proprietary
compatibility: "Needs the four factory skills it routes to and the platform MCP (granted to the agent, or signed in by the person; when it is missing the skill says how to connect it and checks again)."
metadata:
  version: "0.10.0"
  owner: swarm-code
  source: factory suite B, one front door for intake, spec, status and troubleshoot; publish added by suite D and moved to the workspace pack by skill scopes group 19; MCP mode added by control-surface slice 22; MCP only since skill scopes group 18; settles, shows and switches the factory since skill scopes group 15; questions route added by skill scopes group 17; check-in and ruling routes added by factory-without-architect group 8
---

# Factory: one front door

You do not do the work. You work out what is being asked, settle which Project it is for, and run
the sub-skill that owns it. The sub-skills hold the rules; this skill holds the routing and the
things every route shares.

**Start-up check: once per session, before any other work.** Follow `references/startup-check.md` (the platform MCP is connected, and this plugin is the latest for the person's ring) and say its one line first.

## 0. Connect, before anything else

The factory's work lives on the platform, and the platform's MCP is how you reach it: its tools
(`workspace_overview`, `list`, `get`, `describe_action`, `action_run`) read the workspace and make
changes with the caller's own permissions, audited. It is the only way this skill and the skills it
routes to reach the factory, and every read that takes a factory is passed the settled one as
`orchestratorId` (§1). Check once per request:

| You have | You do |
| --- | --- |
| The platform MCP (its tools are in your tool list) | carry on (MCP mode) |
| No platform MCP | **Connect first**: say the case you found (below) |

* **Connect first** means: tell the three cases apart and say which one you found, following
  `references/connect-platform-mcp.md`:
  1. **Connected**: the platform's tools are in your tool list. This is MCP mode.
  2. **Set up, not signed in or not enabled**: the server is there but its tools are not offered.
     Name the one step for the client in use (sign in, or switch it on for this session).
  3. **Not set up**: give the exact steps for Claude Code (terminal and desktop app) and for
     claude.ai, with the address: the workspace's portal address plus `/api/mcp`, read from this
     plugin's `PLATFORM_URL` setting or asked of the person. This plugin declares the server
     itself, set to the hosted platform's portal by default, so after install only the sign-in
     is left.

  Then **check again**. When the person says it is done, look at your tool list once more and,
  connected, carry on with their original request without asking them to repeat it. Where the
  client only loads a connection in a new session, say so and quote the request back to paste
  there. An agent is given the MCP by a workspace admin, who grants it to the agent (or its role)
  in the portal; say so and stop.
* **Nothing remembered, no token, no local file.** Never fall back to anything remembered or to a
  settings file on disk, and never ask for a key or token in the conversation: sign-in happens in
  the browser the client opens.
* **Hand the connection on.** When you run a sub-skill, tell it in one line ("Mode: MCP") so it
  does not check again, and so its report says where its figures came from. The factory goes with
  it on the next line (§1).
* **A filing is a card only once it is in the team's tracker:** read it back (`get` kind `work`)
  and call it filed only when it has a tracker link (`url`) and a state; otherwise say it is in the
  platform's store only, and stop.
* **In MCP mode, ask before you assume.** `describe_action` (with `query` or `domain`) lists the
  actions offered to you and what you may do with each; a choice input names the read that lists
  its valid values (`list` kind `options`). Never guess an action name or an id.

## 1. Settle the factory, then the Project

Every route starts here, before any other read or write. A workspace can hold
several factories, and every answer is about one of them.

**The factory first.** Take it from the first of these that gives one, and keep where it came from:

| Order | Where it comes from | How | Source words |
| --- | --- | --- | --- |
| 1 | The request names a factory | match the name against `list` kind `orchestrator_factories` | `your request` |
| 2 | A choice made earlier in this session ("use factory X", below) | the conversation itself | `your choice` |
| 3 | The current repository | `list` kind `orchestrator_repo_factory` with `repo` as `owner/name` from the checkout's remote | `this repository` |
| 4 | The only factory the person can reach | `list` kind `orchestrator_factories` gives exactly one | `your only factory` |

* **With none of the four, ask.** List the factories `list` kind `orchestrator_factories` gives
  (each with the person's level on it) and ask "Which factory is this for?". Make no other read
  first, not even a status read, and do not continue until they answer.
* **Say it first.** Every answer of every route opens with one line:
  `Factory: <name> (workspace <name>; from <source words>)`. The first answer of a session adds,
  on the next line: `To change it, say "use factory <name>"; that holds for this session only.`
* **Switch.** "use factory X" (or "switch to factory X") is a request to switch. Match X against
  `list` kind `orchestrator_factories`. On it, X is the session's factory from then on, over the
  current repository, and its source words are `your choice`; say the factory line and carry on.
  Not on it: say "There is no such factory." and stay on the current one. A factory the person
  cannot reach reads as not found, the same as one that does not exist; never say it exists.
* **The session holds it, nothing else.** The choice lives in this conversation only: no file, no
  setting, no memory, no write to the platform. A new session starts again from row 1, so in the
  same checkout the repository settles it again.
* **All factories.** Asked for all of the person's factories, read `list` kind
  `orchestrator_factories` and run the route once per factory, each with that factory's own id.
  The answer opens `Factory: all yours, <n> (workspace <name>; from your request)` and gives one
  section per factory, each with its own counts and cost. Never add a figure across factories: no
  total, no sum, no combined line.
* **Hand it on.** When you run a sub-skill, hand the factory over in one line beside "Mode: MCP":
  `Factory: <name> (orchestratorId <id>; from <source words>)`. The sub-skill passes that id as
  `orchestratorId` on every read that takes one, and does not settle the factory again.

`list` kinds `orchestrator_factories` and `orchestrator_repo_factory` answer for the caller: a
factory outside their reach is not listed. An agent on its own token takes the factory from the
work it was handed, and says so.

**Then the Project**, inside that factory:

1. If the person named a Project, use it. When the repository settled the factory, its Project
   came with it.
2. List the workspace's Projects with `register_projects` (each with its id and repos) and match
   the current repo's remote, or the person's words, against them. One match is the Project; say
   which you used.
3. Otherwise ask once: "Which Project is this for?" and list the Projects you read. Do not guess,
   and do not continue until you have one. For a status question the person may answer "all of them".

`register_projects` answers on a person's sign-in. An agent on its own token is not offered it: the
Project then comes from the person it works for, or from the work it was handed, and you say so.

## 2. Work out the ask

| The person wants | Route | Skill |
| --- | --- | --- |
| A bug fixed, a small change, a chore: one change one builder lands in one PR | **New work** | `factory-intake` |
| A feature or capability, a design decision to record, anything bigger than one card | **Spec** | `factory-spec` (it sizes the work and sends a small one back to intake) |
| What is happening, what is stuck, what needs me, a card, PR, CI run or seat | **Status** | `factory-status` |
| Why one thing is not moving, "unstick it", a card bouncing between review and rework | **Stuck** | `factory-troubleshoot` |
| "my questions", "what is waiting on me to answer", `/factory questions`, "answer Q2 on <card> with B" | **Questions** | this door, `references/questions.md` (no sub-skill) |
| "check-in", "what waits on me", `/factory check-in` | **Check-in** | this door, `references/check-in.md` (no sub-skill) |
| A message that starts "ruling:" | **Ruling** | this door, `references/check-in.md`, "Ruling" (no sub-skill) |

* `/factory add <x>` and `/factory fix <x>` are new work; if it is plainly a feature, route to spec.
  When unsure between the two, ask one question: "is this one change or several?"
* `/factory what's stuck?` and `/factory status` are **status**. Answer from `factory-status` and
  stop; if one item in the answer needs a fix, offer the stuck route for that item, do not start it.
* A general "what needs me" stays a status question; only the open questions to answer are the
  questions route's. The check-in covers questions too, with every other kind that waits on the person.
* A question that is really a request (a status question that ends "and file it") is two routes:
  answer the status part, then run intake. Say you are doing both.
* Publishing a skill is not a factory route: a workspace admin runs `factory-publish` from the
  `workspace` pack, on the platform's own action. Say so in one line and stop.
* If the ask fits none of the seven (merge this, deploy, change a policy), say so plainly and name
  who does it. This door files, plans, reports and unsticks; it does not build, review, merge,
  deploy or publish skills.

A switch ("use factory X") is not a route: it is §1's, and the answer is the factory line.

Say which route you chose in one line ("Routing to intake for the web Project, MCP mode")
so the person can redirect you, then run the sub-skill's own steps. Do not paraphrase them from
memory. The questions route has no sub-skill: follow `references/questions.md`. Nor do the check-in
and ruling routes: follow `references/check-in.md`.

## 3. What every route shares

* **Overlap before filing.** Any route that would create a card or a spec runs the sub-skill's
  overlap check over the register, the tracker and open pull requests, shows the result to the
  requester, and re-runs it immediately before the write. Two `/factory` sessions that file the
  same idea seconds apart must end with one card and one pointer: the earliest card with the same
  dedup key survives, and the later session tells its requester where it is (`factory-intake`,
  "Settle ties"). A sub-skill that cannot do this is not run for filing.
* **Project policy.** Read it when it can be read and say what it changes in one line: the spec
  framework (OpenSpec, spec-kit or none), the gate mode (who has to click before work lands), and
  any standards the work touches. When it cannot be read, say "Project policy not read" once.
* **Card text.** A card, PR title or PR body carries exactly one ASCII card id, the card it
  completes. Write every other id with a non-breaking hyphen (U+2011), and never write "fixes",
  "closes" or "resolves" before an id.
* **Read live, write narrowly.** Nothing remembered is a status. Writes go only through the
  sub-skill that owns them, with its own checks. In MCP mode every write is one `action_run` call:
  for a person it returns a preview, and you run it only after they say yes; for an agent it runs
  when the agent's grants cover it and otherwise opens an approval request a workspace admin
  answers in the portal. Never present a request as a change made.
* **Features not built yet are skipped, not faked.** A read that is not offered or cannot be read
  is named in one line and the route carries on with its defaults.

## Having next waves filed without a person

When the person (usually the lead of the factory's group) asks how to have next waves filed without a
person, answer for the settled factory, in this order:

1. **The switch.** The factory's planning switch is on its **Roles tab** in the portal
   (`/org/<workspace id>/factories/<factory id>`). With it on, the next wave of an approved programme is
   planned on its own; with it off, a person runs each next wave (`next wave <feature parent>` on
   `factory-spec`).
2. **The role.** The same tab names the factory's **plans role**. It must be made from the **Planner**
   Role Template, and the tab accepts no other. What matters is the template, never the role's name:
   do not tell anyone to call a role "planner" to make it plan. A role made from another template is
   not offered there; a new one is created from the Planner template (the workspace pack's agents guide
   walks it), and it needs an agent that holds it, or the tab warns that the switch is on with nobody to
   run it.
3. **Off until the lead turns it on.** Planning starts off in every factory. Say plainly that nothing is
   planned automatically until the lead of the factory's group turns the switch on, and that this
   skill does not turn it on: it is not offered on this contract, so name the Roles tab and stop.

The programme is still approved first: `factory-spec` asks for that approval once per programme.

## Boundaries

* Never claim a card, build, review, merge or deploy.
* Never put a secret, token or credential in a card or a comment. A secret the platform
  needs is entered by a person on its secure page, never in the conversation.
* If a sub-skill is not installed for this agent, say which one and what it would have done; do not
  imitate it.
