# route-setup

Release reference: v26.4.2

Scope: checkout docs; verify running installation version before applying changes; public schema pinned to release where listed

[Source hashes and content identity](manifest.json)

## Flow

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

4. In 26.4.2, encoder details still open by default after you create a push route. To skip the dialog, turn off **Settings → General → This browser → Show encoder details after creating a route**. The change applies immediately in this browser only. The browser saves your choice locally unless storage is blocked. To open the details manually, select **Encoder setup** in the **Route created** notice once the route card appears and you can edit it.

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
- **Horizontal** or **Vertical** — the shape of the picture that the output gets, for an RTMP or RTMPS address. This text describes edge builds after 26.4.2; see the note below for 26.4.2 and the first edge image.
  - **Horizontal** sends the picture the same as the program.
  - **Vertical** sends a 720×1280 picture for phones. It first sends the centre of the picture full screen, with no bars, and the parts outside the frame are cut. A drawing of the program shows the part that is sent. Tap the drawing to keep the left part, the centre or the right part.
  - **Show the whole picture instead**, a checkbox under the drawing, puts the whole picture into the vertical frame with black bars above and below.

  New Instagram and TikTok destinations start with **Vertical** and the centre. The **Vertical** mark of the output row shows the choice when you point at it, for example "Vertical, left part · 720×1280".

  Each vertical layout that a route uses (whole picture, left, centre, right) runs its own vertical encoder on the node, so a route can run up to four. Node capacity limits do not count them. Update the media nodes together with the control plane. An older node does not get outputs that cut the picture until it is updated; its other outputs keep running.

  Older names for the same choices: 26.4.2 has the buttons **Original** (Horizontal) and **Portrait Fit** (Vertical with the whole picture), and it cannot cut the picture. The edge image `main-7f68f7e` has three buttons: **Program**, **Vertical, whole** and **Vertical, fill** with **Left**, **Centre** or **Right**. Its row mark is **9:16**.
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
