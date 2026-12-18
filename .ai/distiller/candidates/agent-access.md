{
  "generator": "7048344ba627598a67edafca9a18bd4684b65aba78539f21b68e398546621ac0",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/auth.md": "3524ee7cb4113bd403bc67201dfd4e2212a82ac416090ccbeffe10fa8aa9860a",
    "docs/src/api/errors.md": "58d5b9806244fe693637bfff1cd35f3edfb6147d191ddd4bea4f66f33479daa0",
    "docs/src/api/mcp.md": "dd2be8d60281e5fd3a2c96a9d55e760d8c25d86fa03201594205fd10aa3d6e21",
    "docs/src/api/workflows.md": "a41358efab33a60e0e010c9ca01378c3fc9182c6a10fb970083342226720c71b",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "# Automation Workflows",
        "source": "docs/src/api/workflows.md"
      },
      {
        "heading": "## Prepare the instance",
        "source": "docs/src/api/mcp.md"
      }
    ],
    "sources": [
      "docs/src/api/mcp.md",
      "docs/src/api/auth.md",
      "docs/src/api/errors.md",
      "docs/src/api/workflows.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

Source: docs/src/api/workflows.md

# Automation Workflows

Use a desired-state loop for automation: read the current state, calculate a change, apply a public mutation, then query again or subscribe until the expected state appears.

## Route Desired State

Use `routes.allRoutes` to inspect route structure and presentation. Use `routes.setRoute` to create or update route identity and sources. Use `routes.setOutput` for output destinations.

Key result payloads:

- `RouteMutationResult { status, routeId }`
- `RouteSourceMutationResult { status, routeId, sourceId }`
- `OutputMutationResult { status, routeId, outputId }`

The executable `ensure-route-desired-state.ts` example in the Fluxomni source repo demonstrates this loop.

## Route Controls

Public route-control workflows include:

- rotate or revoke a route-source publish credential
- prefer or clear a route source
- adjust source failover policy
- enable, disable, reorder, or remove outputs

The `manage-route-controls.ts` example covers these operations.

## Playlists, Artifacts, And Settings

Public automation can:

- set playlist queue order
- enable sequential playback
- tag reusable library artifacts
- export settings
- import a controlled route spec

Use `LibraryFile` rows as durable artifact catalog records. Runtime file-state rows are for observation and troubleshooting.

The `manage-playlist-artifacts-settings-fleet.ts` example covers these flows.

## Fleet Commands

Fleet command mutations are special operator actions. Check the current node state before using them.

Public commands:

- `fleet.drainMediaNode(nodeId)`
- `fleet.enterMediaNodeMaintenance(nodeId)`
- `fleet.exitMediaNodeMaintenance(nodeId)`
- `fleet.removeMediaNode(nodeId)`

Always query `fleet.mediaNodes` before issuing a command. Check the target node, `state`, `operatorStateOverride`, `acceptsNewWork`, `assignedRouteCount`, and assigned route manifest delivery state.

After a command, query `fleet.mediaNodes` again and check the result:

- draining or maintenance nodes should stop accepting new work
- exiting maintenance should clear `operatorStateOverride`
- removing a node should remove it from `fleet.mediaNodes`

Do not repeat Fleet commands rapidly. Read Fleet state again and check that it still meets the command's preconditions before retrying.

Source: docs/src/api/mcp.md

## Prepare the instance

Use the same public HTTPS origin for the operator UI and MCP resource, for example `https://stream.example.com/mcp`. Run a separate HTTPS issuer, for example `https://auth.example.com/realms/fluxomni`.

You need:

- A reviewed Fluxomni source checkout matching the deployed control plane and frontend.
- PostgreSQL and the normal production TLS configuration for the separate issuer.
- A local named Fluxomni user bound to a verified issuer account. New instances use the host setup below.
- The exact callback URLs reported by the local client and web connection.
- The inspection scope and three tool names agreed for your installation.

The endpoint, scope, tool names and client IDs are deployment inputs. Examples in this guide do not establish a default product catalog. Keep the two client IDs distinct.

Follow [the normal maintenance procedure](../getting-started/capacity-upgrades.md) before recreating an existing control plane. This guide does not change media-node admission or publish ports.

