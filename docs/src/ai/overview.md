# Use Fluxomni with an AI agent

Give your agent the [published context index](../agent-context/llms.txt).
It links to reviewed, versioned flows for operating Fluxomni. The agent can
read these files directly from the docs site.

Choose the docs version that matches your installation. Edge flows can describe
features that have not shipped. Each flow records its scope, release reference
and source hashes.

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

Maintainers generate candidates, review the diff and promote the reviewed
context through a normal documentation change. Agents consume the published
artifact without running the distiller. A release keeps its context in the
same tagged book snapshot as its other documentation.
