# Routes

Each route in Fluxomni is a separate streaming pipeline. It has its own stream input, one or more outputs, an optional playlist, and a live playback monitor.

## Flow Overview

This video shows how to create an RTMP route, copy its publish URL into an encoder, wait for it to become live, check the HLS preview, and add an output such as YouTube.

<video controls muted playsinline width="100%">
  <source src="../videos/user-guide/flow-overview.webm" type="video/webm">
</video>

## Routes List

Open **Routes** in the sidebar (or visit `/routes`) to see all configured routes.

![The Routes page in the Compact view](../images/user-guide/routes-list.jpg)

The page header shows the route count, a **Guide** link and **+ New Route**. The toolbar below it has these controls:

- **Search** — find routes by route label, input label, or output label.
- **Sort & filter** — sort the list and filter it by state. It is available in the Compact and Signal views.
- **Select** — pick several routes, or all shown routes, and delete them with one confirmation. A route that could not be deleted stays selected with the reason.
- **View** — choose **Compact**, **Expanded**, or **Signal**. The browser remembers the choice. Compact is the default.

### Compact view

Compact shows one row per route with its status, **Active source** and **Delivery**. Select a row to see route details beside the list. The details show the active source, delivery counts, and reported output problems. When a preview is available, the details open a muted monitor. This does not change delivery. On a phone, the details open in a bottom sheet.

Each row also has **+** to add an output and a menu with the other route actions.

### Expanded view

Expanded shows a card per route with its inputs and outputs. Use **Scope** to choose whether search looks at **Inputs**, **Outputs**, or both. On each card:

- **Open workspace →** opens the route page.
- **Add output** opens the output dialog.
- The input switch enables or disables that input.
- The card menu holds the other route actions.

### Signal view

Signal draws every route as a line from its sources, through the route, to its outputs. Use it to see what is on air and where delivery stops.

![The Routes page in the Signal view](../images/user-guide/routes-signal.jpg)

- A red line stops before its destination. That output failed.
- An amber source line means the route runs on its backup.
- A route with many outputs groups them by platform and names the failed ones.
- A live route shows a small picture of its stream beside the name. The picture changes about every 10 seconds. A route without a signal shows an empty black box.
- The picture has a small sound level bar. Beside the route status, **No sound** means that the stream has no sound data. **Silent** means that the sound was silent in two measurements, about 10 seconds apart.
- Each live output shows its measured bitrate, and a group of outputs shows the sum. When a destination stops taking data, the number goes down.

Media nodes make the pictures, so update the media nodes together with the control plane. An older node gives no pictures.

Signal also works on a phone.

### Route status

A route shows the same status in every view and on its own page:

- **Pending** — the route waits for a source.
- **Running** — the route carries media, but no output is live.
- **LIVE** — at least one output is live.
- **Disabled** — the route is turned off. Its configuration is kept.

A route can also show **Idle**, **Converging**, or **Error**.

Admins and Operators can enable or disable a route from the list and from the route page. Disabling asks for confirmation.

## Creating a Route

Click **+ New Route** on the routes list page (or the empty-state create prompt) to open the route setup dialog.

![The Create Route dialog with identity, owner, source, and advanced routing options](../images/user-guide/create-route.jpg)

The dialog has four parts.

### 1. Route identity

- **Route label** — a human-readable name for the route, such as `Main broadcast`.
- **Owner** — for admins, choose whether the route stays **Shared** or is assigned to a named user. Shared routes are visible to every signed-in user. Owned routes are visible only to their assigned user and admins.

Fluxomni generates the publish key when the route is saved.

### 2. Route protocol

Choose the ingest protocol for the route:

- **RTMP** — the usual choice for OBS, FFmpeg, and most hardware encoders.
- **SRT** — useful for contribution over less stable networks.
- **WebRTC** — low-latency browser publishing.

**Generated publish address** appears after the route is saved and assigned to a media node.

### 3. Execution placement

Keep **Media node** on **Auto**, or pin the route to one media node.

### 4. Advanced routing

Keep **Advanced routing** collapsed for a basic setup. Select **Show** to change these settings:

- **Switching mode** — **Node default**, **Standard (FFmpeg)**, or **Smooth switching (Libav)**. Standard uses less CPU for a steady live feed. Smooth switching reduces interruptions when the source changes and uses more CPU.
- **Failover policy** — keep the system defaults or change how long the route stays on a backup before it returns to the primary source.

Add live backups and a file fallback later on the route page, in the **Sources** panel.

### Step-by-step: create a route

1. Start from the Routes page and use **+ New Route**.

   ![The Routes page before opening the Create Route dialog](../images/user-guide/flows/create-route-1-open.jpg)

2. Name the route and choose the protocol.

   ![The empty Create Route dialog](../images/user-guide/flows/create-route-2-dialog.jpg)

3. Submit the form with **Create route**.

   ![The Create Route dialog with route identity filled in](../images/user-guide/flows/create-route-3-identity.jpg)

4. Read the **Route created** dialog. For an RTMP route it shows the **Publish address** and the **Stream key** for your encoder, each with a copy button. The key stays hidden until you select **Show key**. For SRT and WebRTC, the address is one full URL with the key hidden inside it. If the route has no media node yet, the dialog says that the address is not ready. Select **Done** to close it.

   ![The Route created dialog with the publish address and the hidden stream key](../images/user-guide/flows/create-route-4-connection.jpg)

5. Confirm that the created route appears. The picture shows it in the **Expanded** view.

   ![The newly created route after the Create Route flow completes](../images/user-guide/flows/create-route-5-created.jpg)

You can copy the same values later from the route actions or from the **Sources** panel of the route page.

## Route Workspace

Select **Open workspace →** on a route card, or the arrow beside the status in the Compact view, to open the route page.

![The route page in the Split layout](../images/user-guide/route-workspace.jpg)

The header shows the route name, its status, the number of sources and outputs, and the baseline. Select the route name to switch to another route. The header also has the workspace view selector (**Auto**, **Live Ingest**, **Playlist Playout**, or **Relay**), **Edit route**, **Export route**, and a menu with the other route actions.

Below the header:

- **Go-live readiness** — a checklist for the flow you plan to run. See [Playlist programming](#playlist-programming).
- **Baseline** — the video and audio format the route expects. **Auto** takes it from the source.
- **Sources** — the live inputs, with copy and show controls for the publish address, **Add backup**, and the **File fallback**.
- **Playlist** — the file queue, when the workspace view includes it.
- **Outputs** — every destination with its state, a filter, a switch for all outputs, and **Add output**. A failed or degraded output shows the reason in its row. A route with more than 10 outputs shows the first 8 and a button to show all. Failed outputs always stay visible.
- **Monitor** — the browser preview of Program, over **WebRTC** or **HLS**.

### Layouts

The layout buttons beside the section links change how the page is arranged. The browser remembers the choice.

- **Split** — panels on the left and the Monitor on the right. This is the default.
- **Stacked** — all panels in one column.
- **Signal** — one picture of the route. Lines go from the sources to the Monitor and on to every output.

![The route page in the Signal layout](../images/user-guide/route-signal.jpg)

In the Signal layout, outputs of a large route are short tiles grouped by platform. A failed output is red with the word "failed". Each platform and the total show the sum of the output bitrates. Search finds an output by name, platform, or state. To put outputs in another order, use Split or Stacked.

### Step-by-step: add an output

1. Open the route page and find the **Outputs** panel.

   ![The route page with no outputs yet](../images/user-guide/flows/add-output-1-workspace.jpg)

2. Select **+ Add output** and choose a destination: **YouTube**, **Facebook Live**, **Twitch**, **Kick**, **Instagram**, **TikTok**, **Custom**, **Local recording**, or **Another route**. **Import list or JSON** adds several destinations at once.

   ![The Add output destination dialog with the destination types](../images/user-guide/flows/add-output-2-dialog.jpg)

3. On **Connection**, choose the server and paste the stream key from the platform. For **Custom**, paste the full destination URL. The stream key stays hidden until you select **Show**. Change the output label if needed.

   ![The Connection step with a server, stream key and output label](../images/user-guide/flows/add-output-3-connection.jpg)

4. Select **Add destination**. The output is added and starts disabled. Turn on its switch when you are ready to send.

   ![The Outputs panel after a new destination has been added](../images/user-guide/flows/add-output-4-added.jpg)

The output dialog also supports:

- **Preview URL** — an optional URL associated with that destination.
- **Video framing** — **Original** sends Program video as it is. **Portrait Fit** sends a vertical 720×1280 copy. New Instagram and TikTok destinations start in Portrait Fit.
- **Video & audio** — an optional step to change the audio or add mix-ins.

### Editing advanced routing

Click **Edit route** in the workspace header to reopen the route modal with the current route values.

![The Edit Route dialog with advanced routing expanded](../images/user-guide/route-edit-advanced.jpg)

Admins and operators can change the placement, switching mode, and failover policy here after the route starts.

### Playlist

Switch the route workspace to **Playlist Playout** to manage file-based playout:

- **Now playing** — current file, codec summary, progress, and transport controls.
- **Queue status** — readiness, local-file count, mismatch warnings, and stream errors.
- **Google Drive import** — load files from a Drive folder or file URL/ID, then start downloads to the assigned media node. Configure the required API key first in [Settings → Artifacts → Google Drive](settings.md#google-drive).
- **File list** — codec metadata plus signal-integrity badges such as **REF**, **DIFF**, or **ERROR**.

### Playlist programming

This video opens planned timing, chooses a stinger, saves a weekday schedule, and shows the readiness checklist. It does not start playback.

<video controls muted playsinline width="100%">
  <source src="../videos/user-guide/playlist-programming.webm" type="video/webm">
</video>

Open **Playlist settings** to see the planned program. Each queue row can show its planned duration and offset. The summary shows the finite total when every duration is known. Unknown durations and loops stay marked as uncertain.

![Planned playlist item timing and the program total](../images/user-guide/v264/playlist-timing.jpg)

**Playlist stinger** holds an optional Library clip. **Choose clip** selects it, and **Enable** inserts that clip between completed content files during sequential playback. Manual controls skip it.

![A library clip selected as the playlist stinger](../images/user-guide/v264/playlist-stinger.jpg)

**Schedule playlist start** sets when sequential playback should start. Choose **Once**, **Every day**, or **Selected weekdays**, then set the time and an IANA time zone. The route shows the next start, including the zone. Pause, resume, and replacement of an existing schedule stay on this control.

![A weekday playlist schedule with its time zone and next occurrence](../images/user-guide/v264/playlist-schedule.jpg)

When playback is confirmed, **Edit playback time** opens the timestamp editor on the progress line. You can also scrub **Playback position**. Until playback is confirmed, the progress line stays idle and the timestamp editor is not available.

![Playlist progress, including the timestamp editor when cueing is enabled](../images/user-guide/v264/playlist-cue.jpg)

**Add** opens the Library picker. **Playback preparation** can prepare the selected videos, and the current queue, for this route baseline. Checking **Prepare selected videos for this baseline**, or choosing **Normalize files**, starts preparation.

![The playlist picker with preparation available and left unchecked](../images/user-guide/v264/playlist-prepare.jpg)

Open **Go-live readiness** to see the findings for the selected flow. Choose **Playlist**, **Live source**, or **Relay** under **Flow**. Each line shows **Ready**, **Waiting**, or **Context**, and **Open** jumps to the panel that controls it. The checklist previews placement and capacity rules. It does not start streams.

![The route readiness checklist for the playlist flow](../images/user-guide/v264/route-readiness.jpg)

Saved program order lives on the [Rundowns](rundowns.md) page. Apply one saved revision from **Rundowns** in the Playlist panel when the route is idle and has no schedule.

### Monitor

The **Monitor** panel plays Program for the route in the browser. Choose **WebRTC** or **HLS**, open it full screen, or open the player in a separate page. Before a source arrives it shows **Waiting for stream**.

When the route runs on a [private node](../getting-started/private-nodes.md), the control plane gets the video from the node. While the video plays, the Monitor shows **Via server**. When the video cannot be shown, the Monitor says why:

- the route has no node now, or the node is not connected;
- the node must be updated;
- the node has no picture from this route yet;
- too many previews are open. Close one to see this route;
- this browser cannot play the live preview;
- the server did not answer. The Monitor tries again.

## Output Protocols

When adding an output destination, Fluxomni supports several destination URL families:

- **RTMP / RTMPS** — the common choice for YouTube, Twitch, Facebook Live, and custom RTMP servers.
- **SRT** — useful for contribution or delivery over less predictable networks.
- **Icecast** — for Icecast-compatible audio publishing.
- **Local recording** — writes a recording to disk on the media node.

## Mix-ins (Audio Mixing)

Outputs support mix-ins: extra audio sources mixed into the output before it reaches the destination. Use them for background music, commentary, or TeamSpeak/VoIP audio.

Each mix-in can define:

- **Source URL** — an HTTP(S) MP3 URL or TeamSpeak source.
- **Volume** — gain control for the added source.
- **Delay** — an optional offset before the mix-in starts.
- **Sidechain** — ducking that lowers the mix-in when the main route audio is active.

## Alerts

Route, fleet, and storage issues appear in [System health](attention.md). Open it from the bottom of the sidebar.

![The System health panel with no active issues](../images/user-guide/system-health.jpg)

Select **Mark known** to move an issue to the **Known** tab. It then no longer counts as active. When no issue is active, the panel shows **All clear**.

Each route issue links to the affected route.
