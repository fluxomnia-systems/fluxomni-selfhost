# agent-access

Release reference: v26.4.1

Scope: checkout docs; verify running installation version before applying changes; public schema pinned to release where listed

[Source hashes and content identity](manifest.json)

## Flow

Source: docs/src/api/workflows.md

Use a desired-state loop for automation: read the current state, calculate a change, apply a public mutation, then query again or subscribe until the expected state appears.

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

Source: docs/src/api/auth.md

## Roles

Automation uses the same role permissions as the UI:

- **Admin** — full access to routes, artifacts, Fleet, settings, user management, export/import, and ownership assignment.
- **Operator** — can manage visible routes, sources, outputs, playlists, and artifacts, plus self-service settings.
- **Viewer** — read-only access to visible routes and system surfaces.

Source: docs/src/api/auth.md

## Session Expiry

Session lifetime is controlled by the server `sessionTtlSeconds` setting. From 26.4.0, the default is 24 hours. Installations that already saved a TTL keep that value. A value of `0` or `null` disables expiry. Other values set the number of seconds from login until the in-memory session expires.

Treat HTTP `401` or GraphQL `extensions.code: "UNAUTHORIZED"` as a signal to authenticate again using the configured mode. Issuer sessions and browser cookies have separate lifetimes; an expired cookie needs a new verified browser sign-in. Provider account changes do not independently revoke an already issued Fluxomni cookie; local revision changes, configured expiry or explicit local sign-out do.

Use explicit [MCP client approval](../api/mcp.md#sign-in-and-approve-a-client) for read-only automation on an issuer-configured instance. Browser sign-in never creates that approval automatically.

Source: docs/src/api/errors.md

## Categories

- `unauthenticated` — no valid session is attached. Log in again and retry.
- `forbidden` — the session is valid, but the user role cannot access the resolver or object.
- `validation` — the input shape or value is not acceptable.
- `not_found` — the requested route, source, output, artifact, node, user, or settings target does not exist.
- `conflict` — the requested state conflicts with current durable state, ownership, or command preconditions.
- `persistence_failure` — saving persistent data failed.
- `runtime_unavailable` — runtime state needed by the resolver is not readable right now.
- `operation_rejected` — an exceptional operation, such as a Fleet command, was rejected or could not be safely applied.
- `unknown` — the client could not classify the server code.

Representative codes:

- `UNAUTHORIZED` maps to `unauthenticated`.
- `FORBIDDEN` maps to `forbidden`.
- `INVALID_USERNAME`, `INVALID_SPEC`, `EMPTY_PASSWORD`, and status `400` map to `validation`.
- `ROUTE_NOT_FOUND`, `FILE_NOT_FOUND`, `USER_NOT_FOUND`, and status `404` map to `not_found`.
- `DUPLICATE_ROUTE_NAME`, `FIRST_USER_MUST_BE_ADMIN`, `LAST_ADMIN_REQUIRED`, and status `409` map to `conflict`.
- `FILE_PERSISTENCE_FAILED`, `FILE_TAG_PERSISTENCE_FAILED`, and `USER_PERSISTENCE_FAILED` map to `persistence_failure`.
- `PLAYLIST_RUNTIME_STATE_UNAVAILABLE` and `OUTPUT_RUNTIME_STATE_UNAVAILABLE` map to `runtime_unavailable`.
- `STALE_ASSIGNMENT` and rejected Fleet command codes map to `operation_rejected`.
