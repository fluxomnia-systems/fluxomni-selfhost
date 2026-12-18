# route-setup

Release reference: v26.4.1

Scope: checkout docs; verify running installation version before applying changes; public schema pinned to release where listed

[Source hashes and content identity](manifest.json)

## Flow

Source: docs/src/user-guide/routes.md

### Step-by-step: create a route

1. Start from the Routes page and use **+ New Route**.

2. Name the route and confirm the source/profile defaults.

3. Submit the form with **Create route**.

4. Confirm the created route appears in **Expanded** view.

Source: docs/src/user-guide/routes.md

### Step-by-step: add an output

1. Open the route workspace and switch to **Routing**.

2. Click **+ Add output** to open the destination modal.

3. Enter the destination URL and an optional label, then save.

The output dialog also supports:

- **Preview URL** — an optional URL associated with that destination.
- **Audio mix-ins** — extra MP3 or TeamSpeak audio sources mixed into the output.
- **Import multiple destinations** — paste a list or JSON payload to add several outputs.

Source: docs/src/api/workflows.md

## Route Desired State

Use `routes.allRoutes` to inspect route structure and presentation. Use `routes.setRoute` to create or update route identity and sources. Use `routes.setOutput` for output destinations.

Key result payloads:

- `RouteMutationResult { status, routeId }`
- `RouteSourceMutationResult { status, routeId, sourceId }`
- `OutputMutationResult { status, routeId, outputId }`

The executable `ensure-route-desired-state.ts` example in the Fluxomni source repo demonstrates this loop.
