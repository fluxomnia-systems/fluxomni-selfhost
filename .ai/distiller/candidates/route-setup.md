{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "9bcf0577d1754ed412cd168b9a8c9c67f0559266517dc661b4efc4aa6a7bcff1",
    "docs/src/api/workflows.md": "5425f2f79d52f287f15de53aae5b39786991d927ba536b7978e08a0b5677371b",
    "docs/src/getting-started/first-stream.md": "5625d1bfd7b9154ddc7e698f94a02b7bd0fa60e11d4e4fc3eda8f89508901952",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "docs/src/user-guide/routes.md": "34072353477980c277331ccff6c9f919b53f463bb4d75f2c02f5f03d7867bd92",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "contractFields": [
      "setRoute",
      "setOutput"
    ],
    "guide": {
      "Actions": "Create the route and add the destination. Publish from the encoder.",
      "Inspect": "Check existing routes and the intended source and output.",
      "Prerequisites": "A source and destination with valid publishing credentials.",
      "Purpose": "Send a live source to an output",
      "Recovery": "Check System health and the assigned node if the stream fails.",
      "Verify": "Confirm LIVE, expected playback and receipt at the destination."
    },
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
      },
      {
        "heading": "## Verify the stream",
        "source": "docs/src/getting-started/first-stream.md"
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

- **Purpose** — Send a live source to an output
- **Prerequisites** — A source and destination with valid publishing credentials.
- **Inspect** — Check existing routes and the intended source and output.
- **Actions** — Create the route and add the destination. Publish from the encoder.
- **Verify** — Confirm LIVE, expected playback and receipt at the destination.
- **Recovery** — Check System health and the assigned node if the stream fails.

Source: docs/src/user-guide/routes.md

### Step-by-step: create a route

1. Start from the Routes page and use **+ New Route**.

2. Name the route and choose how the video comes.

3. Submit the form with **Create route**.

4. In the proposed 26.4.2 flow, encoder details still open by default after you create a push route. To skip the dialog, turn off **Settings → General → This browser → Show encoder details after creating a route**. The change applies immediately in this browser only. The browser saves your choice locally unless storage is blocked. To open the details manually, select **Encoder setup** in the **Route created** notice once the route card appears and you can edit it.

5. If you use an encoder, copy the RTMP **Publish address** and **Stream key** separately. For SRT or WebRTC, copy the full URL. You can copy without revealing the key. Select **Done** to close the dialog. A pull source needs no encoder address.

If the address is not ready, check the media node assignment. Later, use **Route actions → Copy Primary publish URL** on the route card or select the primary source under **Sources**. See [First Stream](../getting-started/first-stream.md#create-an-rtmp-route).

Source: docs/src/user-guide/routes.md

### Step-by-step: add an output

1. Open the route page and find **Outputs**.

2. Select **+ Add output** and choose a destination: **YouTube**, **Facebook Live**, **Twitch**, **Kick**, **Instagram**, **TikTok**, **Custom**, **Local recording**, or **Another route**. **Import list or JSON** adds several destinations at once.

3. On **Connection**, choose the server and paste the stream key from the platform. For **Custom**, paste the full destination URL. The stream key stays hidden until you select **Show**. Change the output label if needed.

4. Select **Add destination**. The output is added and starts disabled. Turn on its switch when you are ready to send.

The output dialog also supports:

- **Preview URL** — an optional URL associated with that destination.
- **Video framing** — **Original** sends Program video as it is. **Portrait Fit** sends a vertical 720×1280 copy. New Instagram and TikTok destinations start in Portrait Fit.
- **Video & audio** — an optional step to change the audio or add mix-ins.

Source: docs/src/api/workflows.md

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

Source: docs/src/getting-started/first-stream.md

## Verify the stream

Check the following before using the route in production:

- The route header shows **LIVE**. **Running** means the route carries media but no output is live yet.
- The **Monitor** panel shows the expected stream.
- The destination has received the expected stream.
- [System health](../user-guide/attention.md) has no active critical issue for the route or its media node.

The [Routes guide](../user-guide/routes.md) explains the route page, output states, preview, playlists, and route-level alerts in more detail.
