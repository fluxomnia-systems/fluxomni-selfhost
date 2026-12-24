# Start with AI

Copy the prompt below into your agent. Add a task and the version you run.
For a new installation, start with the latest stable release.

```text
{{#include prompt.txt}}
```

## Choose how to work

- **Learn or plan.** Give the agent the [task index](../llms.txt) or
  [complete text](../llms-full.txt). If it cannot browse, attach the text.
  You can follow the steps yourself without connecting an account.
- **Inspect through Connect.** For a public HTTPS installation, follow
  [Fluxomni Connect](../getting-started/connect.md). A named local Admin
  registers the installation in **Settings → Connected apps**. Add the MCP
  endpoint from your Connect operator to your agent and sign in. Ask it to
  start linking. Open its verification link, select the installation, review
  the client and approve read access. Return to the same conversation to
  finish linking. Ask for the visible routes to verify access.
- **Inspect directly.** If your team runs its own issuer, follow
  [Native MCP](../api/mcp.md) for local OAuth setup and approval.
- **Make changes.** Use the operator UI or a separately authorized
  [API session](../api/auth.md). Both inspection paths are read-only.

## Try a task

- Help me install Fluxomni on Ubuntu and verify my first Admin account.
- Connect to my installation and report which routes you can inspect.
- Prepare a 24/7 playlist from my Library. Check readiness before playback.
- Investigate why my route receives no video. Check the source and node first.
- Review node capacity and explain which assignments need attention.
- Help me connect OBS Desk and rehearse a cue off air.

## Review an installation

Use [Diagnostics](../agent-context/diagnostics.md) to review health, alerts and
playlist file errors. Use [Agent access](../agent-context/agent-access.md) to
prepare access. [Native MCP](../api/mcp.md) currently provides read-only
inspection through the user's role and independent local approval.

Ask the agent to identify the installation version, affected route or node,
observed state and supporting evidence. Review its findings before choosing
a repair.

## Set up a workflow

Choose the flow that matches your task:

- [First launch](../agent-context/first-run.md) for installing Fluxomni.
- [Route setup](../agent-context/route-setup.md) for routes and outputs.
- [Add a media node](../agent-context/add-media-node.md) for nodes on other machines and private networks.
- [Playlist management](../agent-context/playlist-management.md) for queues,
  preparation, schedules, stingers and saved rundowns.
- [OBS Desk](../agent-context/obs-desk.md) for local OBS integration.

For example, give your agent this request:

> Read the published playlist-management and diagnostics flows for my
> installation version. Review this route's queue readiness and preparation
> issues. Explain what you find and propose the changes needed. Verify the
> resulting state after I authorize the changes.

## Resolve an issue

Start with Diagnostics, then use the affected workflow. For node maintenance,
backup or restore, read [Fleet recovery](../agent-context/fleet-recovery.md).
Check the target and command preconditions before changing state. Query again
after the change to verify the result.

The agent needs an authorized interface for each operation. Native MCP supports
inspection. Public API mutations use a session with the required role.
Read [Authentication](../api/auth.md), [Errors](../api/errors.md) and
[Automation workflows](../api/workflows.md) when building a client that makes
changes.

## Published context

The [context catalog](../agent-context/index.md) provides readable flows.
The [machine-readable manifest](../agent-context/manifest.json) records text
paths, release references, scopes, content hashes and source hashes.
The [public API metadata](../api/llms.txt) describes the API release separately.
