{
  "generator": "e14b4fa1d3c442a307e8aa855f4b07984e5d665a61d82869ee2f630637355895",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "9bcf0577d1754ed412cd168b9a8c9c67f0559266517dc661b4efc4aa6a7bcff1",
    "docs/src/api/workflows.md": "a41358efab33a60e0e010c9ca01378c3fc9182c6a10fb970083342226720c71b",
    "docs/src/getting-started/first-stream.md": "0e59d3b7e850f3d60ce4a26fd0fd1a6c3a8336c089a2b7135ddc2c88cccbefa6",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "docs/src/user-guide/routes.md": "50e7ca4c4197c16a35acb36d2b62ea6d0fca5cdd24fa2f166e1fa1fd69419130",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "contractFields": [
      "setRoute",
      "setOutput"
    ],
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "### Step-by-step: create a route",
        "source": "docs/src/user-guide/routes.md"
      },
      {
        "heading": "### Step-by-step: add an output",
        "source": "docs/src/user-guide/routes.md"
      },
      {
        "heading": "## Route Desired State",
        "source": "docs/src/api/workflows.md"
      }
    ],
    "sources": [
      "docs/src/getting-started/first-stream.md",
      "docs/src/user-guide/routes.md",
      "docs/src/api/workflows.md",
      "docs/src/api/schema.graphql",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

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
