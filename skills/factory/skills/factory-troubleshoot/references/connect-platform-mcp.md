# Connecting the platform MCP

Every factory skill (`factory`, `factory-intake`, `factory-spec`, `factory-status`,
`factory-troubleshoot`) carries an identical copy of this file, so a skill run on its own gives the
same help as `/factory`. Change all five copies together.

## 1. Which case is this?

Check in this order and stop at the first that holds. Say which case you found in your first line.

| Case | How you know | First line of your reply |
| --- | --- | --- |
| **Connected** | The platform's tools are in your tool list, under any server prefix: the ones your skill's `contract.json` names (`list` among them). | nothing extra: this is MCP mode |
| **Set up, not signed in or not enabled** | The platform server exists but its tools are not offered. You can see it as a sign-in or authenticate tool for that server; as a server listed by `/mcp` or `claude mcp list` that needs authentication, is disabled or failed; as a connector shown but not connected or switched off in this chat; or as this plugin being installed with its `PLATFORM_URL` setting filled (it declares the server, see section 4). A platform server whose address has no host is **not** this case: see the note below. | "The platform MCP is set up but not signed in (or: not enabled for this session)." |
| **Not set up** | None of the above, or the only platform server is one with no host in its address. | "The platform MCP is not set up in this client." |

**An empty address is not set up.** This plugin always declares its `platform` server, so with its
`PLATFORM_URL` setting empty `/mcp` can still list a `platform` server, usually as failed. When that
server's address has no host (it reads `/api/mcp` alone, or still shows `${user_config.PLATFORM_URL}`),
or you can see the setting is empty, the case is **Not set up**: give section 3's steps, never the
**Authenticate** step of section 2.

When you cannot see enough to choose between the last two (no shell, no server list), say so in the
first line and give the set-up-but-not-signed-in step first, then the full set-up steps.

An agent (not a person) never signs in itself: a workspace admin grants the MCP to the agent, or to
its role, in the portal. Say that and stop; there is nothing to re-check.

## 2. Set up, not signed in or not enabled: the one step

Give only the step for the client in use:

* **Any client that shows a connect prompt for the platform connector in this conversation:** use
  that prompt; it signs in and switches the connector on in one go, so skip the steps below. In
  claude.ai and the desktop app the prompt exists only for a connector the organisation lists.
* **Claude Code, terminal:** run `/mcp`, choose the platform server, then **Authenticate** (a
  browser opens to sign in to the workspace) or **Enable** if it is disabled.
* **Claude Code, desktop app:** open the connectors menu in the prompt box and switch the platform
  connector on for this session, or sign in when it asks; `/mcp` works there too.
* **claude.ai:** Settings, Connectors, choose the platform connector, **Connect**, and sign in to the
  workspace; then switch it on for this chat from the tools menu in the prompt box.

Then ask the person to reply "done" and go to section 5.

## 3. Not set up: the steps

First get the **address**: the workspace's portal address followed by `/api/mcp`.

1. Read it from where this plugin records it: the `PLATFORM_URL` setting of the `factory` plugin
   (Claude Code: `/plugin`, the factory plugin, configure). It comes set to the hosted platform's
   portal, so with the plugin installed its own server already points there and the case is "set
   up": go back to section 2. Only an organisation that runs its own instance changes it.
2. Otherwise ask the person for the portal address they sign in to the workspace at, and add
   `/api/mcp`. An address is not a secret.
3. Never use an address from memory, from an earlier conversation or from a guess.

Then give the steps for the client in use:

* **Any client that shows a connect prompt for the platform connector in this conversation:** use
  that prompt; it signs in and switches the connector on in one go, so skip the steps below. In
  claude.ai and the desktop app the prompt exists only for a connector the organisation lists.
* **Claude Code, terminal:** either fill the plugin's setting (`/plugin`, the factory plugin,
  configure, `PLATFORM_URL` = the portal address) and restart the session, or add the server
  yourself: `claude mcp add --transport http --scope user platform <address>`. Then run `/mcp`,
  choose the platform server, **Authenticate** and sign in.
* **Claude Code, desktop app:** Settings, Connectors, **Add custom connector**, name it
  `platform`, paste the address, **Add**, then **Connect** and sign in; switch it on for this
  session from the connectors menu in the prompt box.
* **claude.ai:** Settings, Connectors. If the organisation already offers the platform connector,
  **Connect** it and sign in. Otherwise **Add custom connector** with the address (on a team or
  enterprise plan an owner adds it under the organisation's connector settings first), then
  **Connect** and sign in, and switch it on for this chat from the tools menu.

Then ask the person to reply "done" and go to section 5.

## 4. The plugin carries the connection

The `factory` plugin declares the platform server itself (`.platform_mcp.json` in the plugin, address
from the plugin's `PLATFORM_URL` setting, which comes set to the hosted platform's portal). So on the
hosted platform, installing the plugin leaves only the sign-in: run `/mcp`, choose the platform
server, **Authenticate**. An organisation that runs its own instance changes the setting to its own
portal first. On claude.ai the plugin's server is not used; the organisation's connector is.

## 5. Check again, then carry on

* When the person says "done", look at your tool list again.
* Connected: say "Connected; MCP mode." and carry on with the person's **original request**, the
  one that started this, without asking them to repeat it.
* Still not offered: some clients load a new connection only at the start of a session. Say so,
  tell the person to start a new session (Claude Code: `/exit` and run `claude` again; the desktop
  app or claude.ai: a new chat), and quote their original request back so they can paste it there.
* Check again at most twice. After the second miss, say which case still holds and stop.

## 6. Never

* Never fall back to anything remembered: no remembered status, Project, address or result.
* Never ask for a key, token, password or credential in the conversation, and never accept one
  that is pasted. Sign-in happens in the browser the client opens, and nowhere else.
