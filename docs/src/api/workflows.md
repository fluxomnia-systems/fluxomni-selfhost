# Automation Workflows

Use a desired-state loop for automation: read the current state, calculate a change, apply a public mutation, then query again or subscribe until the expected state appears.

## Route Desired State

Use `routes.allRoutes` to inspect route structure and presentation. Use `routes.setRoute` to create or update route identity and sources. Use `routes.setOutput` for output destinations.

When creating a route, supply at least one source in `routeSources.sources`.
An empty list can return `ROUTE_SOURCES_EMPTY`. For an RTMP push route,
use a source with role `PRIMARY_LIVE` and input `{rtmpPush: {}}`.
Query `routes.allRoutes` again to confirm the returned route ID.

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

## Check playlist readiness

Use a visible route ID from `routes.allRoutes`. Run this read-only query
with the installation's authorized GraphQL client.

```graphql
query InspectPlaylist($id: RouteId!) {
  routes {
    readiness(id: $id, input: {intent: PLAYLIST}) {
      evaluatedAt
      validUntil
      readyToAttempt
      findings { code status message preventsAttempt }
    }
  }
}
```

Check `evaluatedAt` and refresh expired evidence after `validUntil`.
If `readyToAttempt` is false, inspect findings with `preventsAttempt` set
to true. Read each finding’s `message` before proposing a fix. Multiple findings
can block the same attempt. If placement is waiting for retirement or withdrawal,
find the matching route ID under `fleet.mediaNodes.assignedRoutes`. Compare
`desiredState.assignmentEpoch`, `appliedEpoch` and `manifestDeliveryState`.
Even matching epochs and `APPLIED` only confirm the current manifest.
An earlier node process may still hold a reservation if its shutdown was
never confirmed. Report the route ID, epochs and readiness message for
[ownership recovery](../getting-started/capacity-upgrades.md). Preserve
the ledger. Before planned restarts, disable routes and wait for reservations
to clear while the node is still connected.

On Edge builds that expose execution holds, add these fields inside
`readiness` after checking the running schema. Older releases can use the
query above.

```graphql
pendingWithdrawals { epoch wholeRoute }
retiringReservations { epoch wholeRoute }
```

A pending withdrawal lacks a committed shutdown receipt. A retiring reservation
retains capacity pending shutdown proof. Compare their decimal epochs with
the current assignment. A whole-route hold at an older epoch confirms
unresolved prior ownership even when the new manifest is applied. Output-only
holds have `wholeRoute: false`. Do not count both lists as separate incidents.
Null means the snapshot was unavailable. Refresh before drawing conclusions.
Empty lists do not rule out other placement constraints.

For a blocking `MEDIA` finding, check for an empty queue, missing
files or incomplete preparation. A healthy node alone cannot establish
playlist readiness. Recheck after resolving blockers. Confirm actual playback
and destination receipt separately.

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
