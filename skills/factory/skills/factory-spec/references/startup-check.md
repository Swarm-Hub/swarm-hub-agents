# Start-up check: connected, and the latest for your ring

Every factory skill (`factory`, `factory-intake`, `factory-spec`, `factory-status`,
`factory-troubleshoot`, `factory-architect`) carries an identical copy of this file. Change all six
copies together.

Run it **once per session**, before any other work. When another factory skill already ran it in
this session, do not run it again: repeat its one line only if the person asks.

## 1. Connected?

Follow `references/connect-platform-mcp.md`, its three cases unchanged. When the platform MCP is
not connected, give that guide's steps; the version check below needs the MCP, so report
`UNVERIFIED (platform MCP not connected)` for it and carry on once the guide's section 5 is done.
(`factory-architect` ships no connect guide: a skill without that file names the missing MCP as the
reason and goes on to section 2.)

## 2. Is this the latest for your ring?

1. Read this plugin's own version: `version` in the `.claude-plugin/plugin.json` of the plugin that
   ships this skill (two folders above the skill's folder). A copy with no such file (a repo's
   `.claude/skills/`) cannot read it: report it as unreadable.
2. Call `get` with kind `release`. It answers with the version the person's ring resolves to, and
   the ring's name. When the answer carries a `plugins` list (the ring registry's skill versions),
   the version is the `factory` entry's. An **empty** `plugins` list means the registry holds no
   skill versions: report `UNVERIFIED (the ring registry holds no skill versions)`, never current.
   A list without `factory` is `UNVERIFIED (the ring registry holds no factory version for ring <ring>)`.
3. Compare the two **by number** (0.9.10 is newer than 0.9.3), not as text, and say one line, first:

   | Running against the ring | Your one line | Then |
   | --- | --- | --- |
   | same | `factory 0.9.3 — latest for your ring (internal) ✓` | carry on |
   | behind | `⚠ factory is behind your ring: running 0.9.1, internal has 0.9.3` | give the update step below, then **stop until the person has updated** |
   | ahead | `factory 0.9.5 — ahead of your ring (internal has 0.9.3); carrying on` | carry on; when an action comes up that the workspace does not offer, name it (the per-call action list decides, as today) |
   | not readable | `factory 0.9.3 — UNVERIFIED (<reason>)` | carry on |

   Not readable means: no MCP, an older portal with no `release` kind, an answer without a valid
   version or ring, an empty `plugins` list, or no plugin file to read. Say the real reason in the brackets, never a generic
   one. Never report ✓ without having read both versions.

`python3 scripts/version_check.py --channel ring --running <version> --file -` in the
`factory-architect` skill prints these lines from the `get` answer on stdin (`--unreadable
"<reason>"` when the call failed); exit 0 carry on, 1 behind, 3 unverified.

## 3. The update step, for the client in use

* **Claude Code, terminal** (`factory@litellm`): `claude plugin update factory@litellm`, then start
  a new session.
* **Claude Tag or cloud** (an organisation plugin): Organization settings, Plugins & skills, the
  agents repo's marketplace, **Re-sync**, then a new thread or session.
* **Any other copy** (a repo's `.claude/skills/`): that copy is out of date; say where it was loaded
  from.

## 4. Never

* Never skip the line, and never fall back to a remembered version or a remembered ring.
* Never stop for an unreadable check: only a version behind the ring stops the session.
