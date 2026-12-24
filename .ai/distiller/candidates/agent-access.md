{
  "generator": "eb38c4ada17e7b001315a6a1e9ee5909fc3d38df19f22dcce5a093ac26232b87",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/auth.md": "dca2a06a6faa6e4b2a741a0d3879a679e90fa3b52b2ad81e51028674f0e99278",
    "docs/src/api/errors.md": "58d5b9806244fe693637bfff1cd35f3edfb6147d191ddd4bea4f66f33479daa0",
    "docs/src/api/mcp.md": "dd2be8d60281e5fd3a2c96a9d55e760d8c25d86fa03201594205fd10aa3d6e21",
    "docs/src/api/workflows.md": "5425f2f79d52f287f15de53aae5b39786991d927ba536b7978e08a0b5677371b",
    "docs/src/getting-started/connect.md": "df4bc12ca9c2ed81cc398428e2c8d7d0e063305dc261d48733f9d9fa706bc599",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "guide": {
      "Actions": "Complete the chosen sign-in and local approval process.",
      "Inspect": "Choose Connect or direct native MCP. Confirm the installation and account.",
      "Prerequisites": "A named account and an approved MCP client. Connect requires public HTTPS.",
      "Purpose": "Connect an agent for read access",
      "Recovery": "If access fails, check the account, client approval and route scope before retrying.",
      "Verify": "List visible routes and check readiness for one permitted route."
    },
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "## Choose the authentication mode",
        "source": "docs/src/api/auth.md"
      },
      {
        "anchor": "Use `/api/auth/status`",
        "source": "docs/src/api/auth.md"
      },
      {
        "heading": "## Register the Installation",
        "source": "docs/src/getting-started/connect.md"
      },
      {
        "heading": "## Connect an AI agent",
        "source": "docs/src/getting-started/connect.md"
      },
      {
        "heading": "## Troubleshooting",
        "source": "docs/src/getting-started/connect.md"
      },
      {
        "heading": "## Prepare the instance",
        "source": "docs/src/api/mcp.md"
      },
      {
        "heading": "## Roles",
        "source": "docs/src/api/auth.md"
      },
      {
        "heading": "## Session Expiry",
        "source": "docs/src/api/auth.md"
      },
      {
        "heading": "## Categories",
        "source": "docs/src/api/errors.md"
      }
    ],
    "sources": [
      "docs/src/api/mcp.md",
      "docs/src/api/auth.md",
      "docs/src/api/errors.md",
      "docs/src/api/workflows.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh",
      "docs/src/getting-started/connect.md"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

- **Purpose** — Connect an agent for read access
- **Prerequisites** — A named account and an approved MCP client. Connect requires public HTTPS.
- **Inspect** — Choose Connect or direct native MCP. Confirm the installation and account.
- **Actions** — Complete the chosen sign-in and local approval process.
- **Verify** — List visible routes and check readiness for one permitted route.
- **Recovery** — If access fails, check the account, client approval and route scope before retrying.

Source: docs/src/api/auth.md

## Choose the authentication mode

GraphQL HTTP and WebSocket requests use named-user browser sessions. The configured sign-in mode determines how those sessions are created.

Without browser OIDC, `/api/auth/login` accepts the local username and password. Keep its returned `fluxomni_session` cookie and send it with GraphQL HTTP and WebSocket subscription requests.

With browser OIDC configured, sign in through the configured issuer in the operator UI. `/api/auth/login` cannot create a password session in that mode. See [unified sign-in and account enrollment](../api/mcp.md#enroll-an-existing-local-account). The verified callback creates an opaque Fluxomni browser cookie; issuer email and role claims do not choose the local account or its permissions.

MCP OAuth credentials work only at the configured MCP resource. They cannot authorize ordinary GraphQL or WebSocket requests. The public API does not provide an unattended GraphQL service-account credential for browser-OIDC installations. Use an explicitly approved read-only MCP connection for supported inspection; it is not a GraphQL credential.

Source: docs/src/api/auth.md

Use `/api/auth/status` to check the current session. Check `authRequired` and `currentUser` alongside `authenticated`. An open installation can return `authenticated: true` without a named user.

Source: docs/src/getting-started/connect.md

## Register the Installation

1. Sign in as a named local Admin and open **Settings → Connected apps**.
2. Select **Start registration**. The browser opens the configured Connect portal; no registration JSON needs copying.
3. Sign in through your invited Connect email account and select **Continue registration**.
4. Back on the Installation, review the exact Connect account and select **Confirm Connect account**.
5. The browser returns to Connect and completes the signed acknowledgment. Wait for **Installation registered**.

Keep the same local browser session until confirmation. Registration establishes the owner only; it does not approve any AI client, even for an Admin.

Source: docs/src/getting-started/connect.md

## Connect an AI agent

Use any AI agent that supports remote MCP over HTTPS with OAuth. Add the MCP endpoint supplied for your Connect environment and complete the agent's sign-in flow. Codex CLI is one example:

```sh
codex mcp add fluxomni --url https://connect.example/mcp
codex mcp login fluxomni
```

Other agents use their own MCP settings. These commands are not required when your agent provides a settings screen. A successful OAuth login alone does not grant Installation access.

1. Ask the agent to connect to your Installation. It calls `fluxomni_begin_link` and gives you a verification link.
2. Open that link, sign in with the same Connect account and select the registered Installation. A personal account can also enter an already registered public HTTPS origin.
3. On the Installation, sign in as your named local user. Review the global account and AI client, then select **Approve read access**.
4. The signed receipt returns automatically to Connect. Return to the original agent conversation and ask it to finish connecting. That same OAuth connection calls `fluxomni_complete_link` with its original request ID.
5. Confirm that the portal reports **Connected**, then ask the agent to list visible routes or check readiness for one listed route.

Approve each AI client separately. Current local roles, route limits and account security still apply. A readiness result permits an attempt; it does not prove playback or destination acceptance.

Source: docs/src/getting-started/connect.md

## Troubleshooting

- If Connected Apps is unavailable, confirm the control plane loaded the mounted gateway configuration, then sign in as a named local Admin.
- If starting registration fails after sign-in, check that the control-plane process owns its data directory and that the gateway key directory has mode 0700. This can fail when a host user creates a bind mount and the container runs under a different UID.
- If registration cannot verify the Installation, check that the public HTTPS origin is reachable, matches the JSON exactly and serves the gateway ownership endpoint without a redirect or browser challenge.
- If the page says Direct MCP is not configured, this describes the separate local OAuth endpoint. Check the Connect registration and personal approval below it.
- If Start registration is disabled, check the configured Connect portal origin and use matching guided-setup images.
- Keep the local browser session that started registration until you finish local confirmation. If the portal response is lost, use Continue in Connect or the explicit retry for the same transaction and Connect account. When the portal has already retained a signed callback, it reserves that registration for exact retry until 24 hours after the challenge expires. A fresh registration for that Installation or origin may be rejected during this window. If the local session changes or a pending action expires, start a new local transaction; do not extend or adopt the old session binding. A new portal login for the same global account is separate from the initiating local session.
- If a pending link expires, start a new request in the same AI agent. If local approval already committed, retry that original request to recover its receipt; do not create another approval just because a response was lost.
- If an AI agent can sign in but cannot inspect an Installation, check that the same agent connection completed the link and that its local approval is active. Review the local role and route scope before changing the approval.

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
