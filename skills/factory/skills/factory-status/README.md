# factory-status

An on-demand status report for a software team's work: what is on the board, what is stuck and
who holds it, which decisions wait on the owner or the architect, which PRs are open, at the
owner's gate or merged. Ask your agent "what's happening?" and it reads the platform's MCP **now**
and answers. Nothing runs on a schedule and nothing is stored.

It is an [Agent Skills](https://agentskills.io) skill, so any harness that reads that format can
use it: Claude Code, OpenCode, Codex, Cursor, or an agent with only MCP tools. It ships in the
`factory` plugin.

## Install

```sh
# into the current project (writes the harness's skills folder and skills-lock.json)
npx skills add <owner>/<skills-repo> --skill factory-status --copy
```

Commit the copied folder and `skills-lock.json`. `npx skills update` moves you to a newer version.

## Settings

The skill keeps no settings file. Every figure comes from the platform MCP, and the snapshot it
renders may carry a `settings` map that overlays the defaults (`DEFAULTS` in `scripts/status.py`):

| Key | What |
| --- | --- |
| `name` | the label in the report header (default: the snapshot's `workspace`) |
| `owner_label`, `architect_label` | the labels that mean a decision waits on them (default `needs:owner`, `needs:architect`) |
| `owner_gate_labels` | PR or card labels that also put a PR at the owner's gate |
| `stuck_hours`, `merge_window_hours`, `token_cap`, `timezone` | thresholds, report size, an IANA zone |

An unknown key is refused, so a key or token can never ride along in it.

## What the agent needs

The platform MCP, granted to the agent or signed in by the person. With code execution the agent
gathers a snapshot and runs `scripts/status.py render` (Python 3.9+, stdlib only; install `tzdata`
if your OS has no timezone database). Without it, the agent writes the same report by following
`references/sections.md`. `references/gather.md` lists the read behind each source.

## Dry run against the fixtures

```sh
python3 scripts/status.py render --snapshot tests/fixtures/snapshot.json
python3 -m unittest discover -s tests      # or: python3 -m pytest tests
```

The fixture is a made-up team (`ACME`, `acme/web`, `acme/api`); the test compares the rendered
report with `tests/fixtures/expected-report.txt`.
