# Routes

Each route in Fluxomni is a separate streaming pipeline. It has its own stream input, one or more outputs, an optional playlist, and a live playback monitor.

## Flow Overview

This video shows how to create an RTMP route, copy its publish address and key into an encoder, wait for the stream, and add an output such as YouTube. It has captions on the picture and background music.

<video controls playsinline preload="metadata" width="100%" poster="../images/user-guide/flow-overview-poster.jpg">
  <source src="../videos/user-guide/flow-overview.webm" type="video/webm">
</video>

## Routes List

Open **Routes** in the menu (or visit `/routes`) to see all configured routes.

![The Routes page](../images/user-guide/routes-signal.jpg)

Every route is one lane. Lines go from its sources, through the route, to its outputs, so you see what is on air and where delivery stops.

### Counts and controls

Three counts are the headline of the page: all routes, routes on air, and routes that need attention. Select a count to show only those routes. Select it again to show all routes.

- **Search** — find routes by route label, input label, or output label.
- **Sort & filter** — sort the list and filter it by state.
- **Select** — pick several routes, or all shown routes, and delete them with one confirmation. A route that could not be deleted stays selected with the reason.
- **Lane size** — **Expanded** shows every lane in full and is the default. **Compact** gives every lane one short row with the number of live outputs, the number of failed or unstable outputs, and the sum of the bitrate. On a phone this switch is in **Sort & filter**.
- **+ New Route** opens the route form. A **Guide** link opens this page.

### A lane

- Select the name of a route, or a free part of its lane, to open the route page.
- **+** adds an output. The menu beside it holds the other route actions.
- A blue line carries media. A dashed blue line is starting. A gray line is off or on standby.
- A red line stops before its destination. That output failed, or the primary source is lost.
- An amber line is an unstable output, or a route that runs on its backup.
- A route with up to 6 outputs shows one row for each. A larger route groups them by platform and names the failed ones.
- A failed output can show a short reason, such as "connection refused". The lane never shows an address or the error text of the worker, because they can hold a stream key.
- A live route shows a small picture of its stream beside the name. The picture changes about every 10 seconds. A route without a signal shows an empty dark box.
- The picture has a small sound level bar. Beside the route status, **No sound** means that the stream has no sound data. **Silent** means that the sound was silent in two measurements, about 10 seconds apart.
- Each live output shows its measured bitrate, and a group of outputs shows the sum. When a destination stops taking data, the number goes down.
- Beside the status, the lane shows how long the source runs without a break.

Media nodes make the pictures, so update the media nodes together with the control plane. An older node gives no pictures.

### Views of the Classic look

In the Classic look a **View** switch chooses **Compact**, **Expanded**, or **Signal**. The browser remembers the choice. Compact is the default there.

- **Compact** shows one row per route with its status, **Active source** and **Delivery**. Select a row to see route details beside the list, with a muted monitor when a preview is available. On a phone, the details open in a bottom sheet.
- **Expanded** shows a card per route with its inputs and outputs. **Scope** chooses whether search looks at **Sources** (**Inputs** in 26.4.2), **Outputs**, or both. **Open workspace →** opens the route page, and the input switch enables or disables that input.
- **Signal** shows the lanes described above, always in full size.

![The Routes page in the Compact view of the Classic look](../images/user-guide/routes-list.jpg)

### Route status

A route shows the same status in every view and on its own page:

- **Pending** — the route waits for a source.
- **Running** — the route carries media, but no output is live.
- **LIVE** — at least one output is live.
- **Disabled** — the route is turned off. Its configuration is kept. Turning a route off also stops its playlist. See [When a playlist is not playing](#when-a-playlist-is-not-playing).

A route can also show **Idle**, **Converging**, or **Error**.

Admins and Operators can enable or disable a route from the list and from the route page. Disabling asks for confirmation.

### Deleting a route and its files

This section describes edge builds after 26.4.2.

The window that asks before a route is deleted has the checkbox **Also delete the files of this route**. It is off each time the window opens. The window for several selected routes has the same checkbox, named **Also delete the files of these routes**.

![The window that removes a route, with the checkbox for its files](../images/user-guide/after-2642/route-delete-files.jpg)

When the checkbox is on, deleting the route also deletes its playlist files, its stinger and its file backup from the Library:

- A file that another route, a rundown or a slideshow still uses stays.
- An operator deletes only files that the operator added. An administrator deletes them no matter who added them.
- Recordings stay.
- A file that stays is not reported. Check the Library afterwards.

A route deleted without this window keeps its files. This is the case for a delete through MCP, and for a single route deleted while delete confirmations are turned off. A linked route and several selected routes always get the window. In the API the choice is the optional `deleteFiles` argument of `removeRoute`.

## Creating a Route

Click **+ New Route** on the Routes page (or the empty-state create prompt) to open the route form.

![The New route form](../images/user-guide/create-route.jpg)

The form is short:

- **Name** — a human-readable name for the route, such as `Main broadcast`.
- **Video comes by** — how the source reaches the route:
  - **RTMP** — the usual choice for OBS, FFmpeg, and most hardware encoders.
  - **SRT** — useful for contribution over less stable networks.
  - **WebRTC** — low-latency browser publishing.
  - **Pull from URL** — the route takes the stream from an RTMP address that you enter.
- **Switch to a backup when the signal is lost** — on for a new route. The route then gets a second address for a backup encoder. Clear the checkbox when you do not need a backup.

For a push source, Fluxomni generates the publish key when you save the route. You can copy the address later under **Sources** on the route page.

### More settings

Keep **More settings** closed for a basic setup. It holds:

- **Runs on** — keep **Auto**, or pin the route to one media node. A pinned route waits when its node is not available.
- **When the source changes** — **Smooth** reduces interruptions when the source changes and uses more CPU. **Light** uses less CPU for a steady live feed. **As the node is set** takes the mode of the media node.
- **Return to primary after**, **Stay on a source at least** and **Skip a failed source for** — the switching times in seconds. An empty **Return to primary after** means 10 seconds, and 0 returns at once.
- **Owner** — for admins. A **Shared** route is visible to every signed-in user. An owned route is visible only to its user and admins.

Add a file fallback later on the route page, under **Sources**.

In the Classic look the same settings are in four sections: Route identity, Route protocol, Runs on (**Execution placement** in 26.4.2) and Advanced routing.

### Step-by-step: create a route

1. Start from the Routes page and use **+ New Route**.

   ![The Routes page before opening the Create Route dialog](../images/user-guide/flows/create-route-1-open.jpg)

2. Name the route and choose how the video comes.

   ![The empty New route form](../images/user-guide/flows/create-route-2-dialog.jpg)

3. Submit the form with **Create route**.

   ![The New route form with the name filled in](../images/user-guide/flows/create-route-3-identity.jpg)

4. In 26.4.2, encoder details still open by default after you create a push route. To skip the dialog, turn off **Settings → General → This browser → Show encoder details after creating a route**. The change applies immediately in this browser only. The browser saves your choice locally unless storage is blocked. To open the details manually, select **Encoder setup** in the **Route created** notice once the route card appears and you can edit it.

5. If you use an encoder, copy the RTMP **Publish address** and **Stream key** separately. For SRT or WebRTC, copy the full URL. You can copy without revealing the key. Select **Done** to close the dialog. A pull source needs no encoder address.

If the address is not ready, check the media node assignment. Later, use **Route actions → Copy Primary publish URL** on the route card or select the primary source under **Sources**. See [First Stream](../getting-started/first-stream.md#create-an-rtmp-route).

## Route Page

Select a route on the Routes page to open its page.

![The route page](../images/user-guide/route-signal.jpg)

The page is one picture of the route. Lines go from the sources to the Monitor and on to every output, so you see where delivery stops.

### Header

The header shows the route name and its status, how many outputs are live, for example "3 of 4 outputs live", and how long the source runs without a break. Select the route name to switch to another route.

- **Edit route** opens the route form with the current values.
- **Stop all outputs** turns off every output. It asks for confirmation every time. The route keeps running. The button is shown while an output is on.
- **Route actions** holds **Export route** and, while the route is enabled, **Disable route**.

The running time starts from zero when the route changes to another source or moves to another node, and after a stop longer than 15 seconds. It is not shown for about two minutes after the control plane starts.

### Views

The words under the header choose what the page shows. The browser remembers the choice for each route.

- **Everything** — sources, the Monitor, outputs, and the playlist below the Monitor.
- **Live** — no playlist.
- **Playlist** — the playlist above the Monitor.
- **Relay** — the playback links panel above the Monitor, no playlist.

### Sources

**Sources** is one list with fixed rows: **Primary**, **Backup**, **File fallback** and **Playlist**. Every row says its state in words.

- Select a row to open the panel of that one source. It has the publish address and key with copy and show controls, and the switches of the source.
- A missing backup says **Not set up** with **Add**. A missing file fallback says **No file yet** with **Choose file**.
- In the panel of a backup you can change it between receiving a stream and pulling one. The change asks first, because the old address and key stop working. It is offered when the primary source is RTMP.
- Removing a backup asks first, because its address and key stop working.

### Monitor and the facts under it

The Monitor plays Program in the browser. See [Monitor](#monitor). Under it the page shows two facts:

- the sound in words: **Sound OK**, **Very quiet** or **No sound**;
- the picture as one value, such as "1080p30".

The sound is measured on the server, so the mute button of the player does not change it.

Under the facts, these details open one at a time:

- **Output format** — the video and audio format the route expects. **Auto** takes it from the source. The Classic look names it **Baseline**.
- **Playback links** — addresses for players and the list of viewers. In 26.4.2 the Classic look names it **Relay**.
- **Ready to go live?** — a checklist for the flow you plan to run. See [Playlist programming](#playlist-programming). The Classic look names it **Go-live readiness**.
- **Diagnostics** — while it is open, the page also shows all measured numbers: **Coming in**, **Picture**, **Frame rate**, **Sound** and **Going out**, and the node that runs the route.
- **Translation** — shown when the route has it.

### Outputs

- A route with up to 6 outputs shows one full row for each. A larger route shows short tiles grouped by platform. Select a tile to open the full row.
- In edge builds after 26.4.2, an output row with a vertical picture has the **Vertical** mark. On a wide route page with up to 6 outputs, each vertical layout that the route uses is a node on the lines between the Monitor and its outputs: **Vertical** with **Centre**, **Left part**, **Right part** or **Whole picture**. Horizontal outputs keep straight lines, and a route with only horizontal outputs shows no layouts. Select a layout to open the **Vertical layout** window and change the part of the picture for all its outputs at once. Outputs that send at that moment restart for a short time. The output list also names each vertical layout in a line above its outputs, with a **Change** button that opens the same window. A narrower page has no nodes, only these lines. A route with more than 6 outputs shows neither.

  ![A route page with two vertical layouts on the lines between the Monitor and the outputs](../images/user-guide/after-2642/output-layouts-on-lines.jpg)

  ![The Vertical layout window for the outputs of one layout](../images/user-guide/after-2642/output-layout-window.jpg)
- A failed, unstable or disabled output has a word beside its name. A failed output can also show a short reason, such as "connection refused" or "timed out". The page never shows the address or the error text of the worker, because they can hold a stream key.
- The heading and each group show the sum of the measured output bitrates.
- **Add output** is always visible. **Add** in a group opens the same dialog with that platform selected.
- **Enable all outputs** and **Disable all outputs** are in the menu of the Outputs heading.
- Search appears when the route has more than 12 outputs. It finds an output by name, platform, or state.

On a narrow screen the Monitor comes first, then the sources, the outputs and the playlist.

### Layouts of the Classic look

In the Classic look, layout buttons change how the route page is arranged:

- **Split** — panels on the left and the Monitor on the right. This is the default there.
- **Stacked** — all panels in one column.
- **Signal** — the page described above, without **Stop all outputs**.

![The route page in the Split layout of the Classic look](../images/user-guide/route-workspace.jpg)

Split and Stacked show the first 8 outputs of a route with more than 10 and a button to show all. To put outputs in another order by drag and drop, use Split or Stacked.

### Step-by-step: add an output

1. Open the route page and find **Outputs**.

   ![The route page with no outputs yet](../images/user-guide/flows/add-output-1-workspace.jpg)

2. Select **+ Add output** and choose a destination: **YouTube**, **Facebook Live**, **Twitch**, **Kick**, **Instagram**, **TikTok**, **Custom**, **Local recording**, or **Another route**. **Import list or JSON** adds several destinations at once.

   ![The Add output destination dialog with the destination types](../images/user-guide/flows/add-output-2-dialog.jpg)

3. On **Connection**, choose the server and paste the stream key from the platform. For **Custom**, paste the full destination URL. The stream key stays hidden until you select **Show**. Change the output label if needed.

   ![The Connection step with a server, stream key and output label](../images/user-guide/flows/add-output-3-connection.jpg)

4. Select **Add destination**. The output is added and starts disabled. Turn on its switch when you are ready to send.

   ![Outputs after a new destination has been added](../images/user-guide/flows/add-output-4-added.jpg)

The output dialog also supports:

- **Preview URL** — an optional URL associated with that destination.
- **Horizontal** or **Vertical** — the shape of the picture that the output gets, for an RTMP or RTMPS address. This text describes edge builds after 26.4.2; see the note below for 26.4.2.
  - **Horizontal** sends the picture the same as the program.
  - **Vertical** sends a 720×1280 picture for phones. It first sends the centre of the picture full screen, with no bars, and the parts outside the frame are cut. A drawing of the program shows the part that is sent. Tap the drawing to keep the left part, the centre or the right part.
  - **Show the whole picture instead**, a checkbox under the drawing, puts the whole picture into the vertical frame with black bars above and below.

  ![The output form with Vertical chosen and the centre of the picture marked](../images/user-guide/after-2642/output-picture-vertical.jpg)

  New Instagram and TikTok destinations start with **Vertical** and the centre. The **Vertical** mark of the output row shows the choice when you point at it, for example "Vertical, left part · 720×1280".

  Each vertical layout that a route uses (whole picture, left, centre, right) runs its own vertical encoder on the node, so a route can run up to four. Node capacity limits do not count them. Update the media nodes together with the control plane. An older node does not get outputs that cut the picture until it is updated; its other outputs keep running.

  Older names for the same choices: 26.4.2 has the buttons **Original** (Horizontal) and **Portrait Fit** (Vertical with the whole picture), and it cannot cut the picture.
- **Video & audio** — an optional step to change the audio or add mix-ins.

### Editing a route

Select **Edit route** in the header to open the route form with the current values.

![The Edit route form with More settings open](../images/user-guide/route-edit-advanced.jpg)

Admins and operators can change the node, the switching mode, and the switching times here after the route starts. Clearing the backup checkbox turns a saved backup off and keeps its address and key. When you change how the video comes, the form warns that the current encoder address and key stop working after **Save**.

### Playlist

In 26.4.2, the playlist header no longer shows **LIVE**. The active row and playback controls show what’s playing. Check the route header for delivery status. **Running** means the route carries media with no live outputs. **LIVE** means at least one output is live.

Choose the **Playlist** or **Everything** view of the route page to manage file-based playout:

- **Now playing** — current file, codec summary, progress, and transport controls.
- **Queue status** — readiness, local-file count, mismatch warnings, and stream errors.
- **Google Drive import** — load files from a Drive folder or file URL/ID, then start downloads to the assigned media node. Configure the required API key first in [Settings → Artifacts → Google Drive](settings.md#google-drive).
- **File list** — codec metadata plus signal-integrity badges such as **REF**, **DIFF**, or **ERROR**.

### When a playlist is not playing

This section describes edge builds after 26.4.2.

Turning a route off stops its playlist. Turning the route on again does not start the playlist. Start it yourself when you are ready.

The route page shows a notice at the top when the playlist of an enabled route is not playing and you did not stop it:

- **Playlist stopped** — the route was turned off while the playlist was playing. The notice comes back after a server restart, until the playlist is started.

  ![The Playlist stopped notice at the top of the route page](../images/user-guide/after-2642/playlist-stopped-notice.jpg)
- **Playlist failed** — a file did not start or stopped with an error.
- **Scheduled start did not happen** — a scheduled start was skipped, blocked or failed. The notice gives the planned time and the reason. It also appears for a one-time start that is still waiting 60 seconds after its time.

**Start playlist** in the notice opens the playlist and starts it the same way as the Play button, with the same confirmation. Users who cannot change the route do not see the button. A missed start with an empty queue shows no button either; add files first. **Playlist stopped** and **Scheduled start did not happen** can be dismissed for the current page. They return after a reload while the cause remains.

A start that failed is not tried again for that time. Start the playlist yourself. A one-time start needs a new time; a recurring schedule tries again at its next time. With object storage, two cases can still make a start miss in edge builds after 26.4.2:

- The media node restarted a short time before. After a restart the node reads the files that it kept once, before it plays them. This takes about a minute for 10 GB on a common disk, and a start in that time can miss. Do not plan a start for the first minutes after an update or a restart of the node.
- The first video is still being downloaded to the node, or its download ended a short time before. After a download the node reads the file once, which takes about 6 seconds for each GB on a common disk. Add large videos to the playlist well before the planned time, and check that the line above the queue shows them as local.

A stopped playlist and a missed scheduled start are also route issues. The Routes list and [System health](attention.md) show them, so you see them without opening the route. A scheduled start that found the playlist already playing, or the route turned off, raises no alert.

![The Routes list with an alert mark on the route whose playlist stopped](../images/user-guide/after-2642/routes-list-playlist-stopped.jpg)

The missed start alert ends when the playlist starts, when you change, pause or remove the recurring schedule, or when you turn the route off.

### Playlist programming

This video chooses a stinger, sets a weekday schedule, and opens the readiness checklist. It has captions on the picture and background music.

<video controls playsinline preload="metadata" width="100%" poster="../images/user-guide/playlist-programming-poster.jpg">
  <source src="../videos/user-guide/playlist-programming.webm" type="video/webm">
</video>

In 26.4.2, **Planned program** and the schedule control appear above the queue. On earlier builds, open **Playlist settings**. Each row can show its duration and offset. A looping playlist has no finite total. If media is unavailable, the total is unknown.

1. Select **Schedule** to set a start or **Edit** to change one. On phones the form opens inline above the queue.
2. Under **Repeat**, choose **Once**, **Every day** or **Selected weekdays**. Set the date or days as needed, then check the time and time zone. Confirm replacement if you switch between a one-time and a recurring start.
3. Select **Schedule** or **Save changes**. Check the start shown above the queue. In 26.4.2, recurring schedules reopen with their saved repeat setting, days, time and time zone. A one-time start uses the browser’s time zone in both the summary and the reopened form, even if you canceled an edit in another zone. You can pause or resume a recurring schedule here.

In Signal and Classic, the **Playlist actions** menu stays within reach while its button is visible. The menu closes if you scroll the button out of view or behind sticky controls. With the menu open, press **Tab** to reach the first available action or **Escape** to return focus to the visible button.

For a clip between files, expand **Stinger settings** below the queue. It starts collapsed. Select **Choose clip** and **Enable**. The stinger plays between completed files during sequential playback. Manual controls skip it.

In edge builds after 26.4.2, a stinger can be at most 30 seconds long and 100 MB big, because the media node keeps it next to the playing file and the next one. A longer or bigger file is refused when you choose it. A stinger that was set before keeps playing, and the playlist shows a warning with the limit while the stinger is enabled. A settings import does not check the limit.

When playback is confirmed, **Edit playback time** opens the timestamp editor on the progress line. You can also scrub **Playback position**. Until playback is confirmed, the progress line stays idle and the timestamp editor is not available.

**Add** opens the Library picker. **Playback preparation** can prepare the selected videos, and the current queue, for the output format of the route. Check **Prepare selected videos for the output format** in the picker. For the current queue, open **Playlist actions** and choose **Prepare files** in Signal or **Normalize files** in Classic. If the node loses its prepared copies, choose **Prepare again** and wait for readiness before playback. Preparation leaves the original Library files unchanged. When a prepared playlist refuses a new video, the dialog says why and turns preparation on. Select **Add** again.

![The playlist picker with preparation available and left unchecked](../images/user-guide/v264/playlist-prepare.jpg)

Open **Ready to go live?** (**Go-live readiness** in the Classic look) to see the findings for the selected flow. Choose **Playlist**, **Live source**, or **Relay** under **Flow**. Each line shows **Ready**, **Waiting**, or **Context**, and **Open** jumps to the panel that controls it. The checklist previews placement and capacity rules. It does not start streams.

![The route readiness checklist for the playlist flow](../images/user-guide/v264/route-readiness.jpg)

Saved program order lives on the [Rundowns](rundowns.md) page. Apply one saved revision from **Rundowns** in the Playlist panel when the route is idle and has no schedule.

### Monitor

The **Monitor** plays Program for the route in the browser. Choose **WebRTC** or **HLS**, open it full screen, or open the player in a separate page. Before a source arrives it shows **Waiting for stream**.

When the route runs on a [private node](../getting-started/private-nodes.md), the control plane gets the video from the node. While the video plays, the Monitor shows **Via server**. When the video cannot be shown, the Monitor says why:

- the route has no node now, or the node is not connected;
- the node must be updated;
- the node has no picture from this route yet;
- too many previews are open. Close one to see this route;
- this browser cannot play the live preview;
- the server did not answer. The Monitor tries again.

#### If WebRTC video breaks into squares

WebRTC keeps delay low, leaving less time to recover late or missing packets. Blocky video can also come from compression at the source.

- Compare the same scene at the encoder and the actual destination. If available, switch the Monitor to **HLS**. Its buffer can smooth out uneven delivery but usually adds delay. Switching the Monitor leaves your outputs unchanged.
- If only WebRTC looks blocky, try a wired connection and pause competing downloads. In Chrome, open `chrome://webrtc-internals` before starting WebRTC. Check video `inbound-rtp` for rising `packetsLost` or spikes in `jitter` when blocks appear.
- If the encoded source already looks blocky, test off air. Choose a resolution and frame rate that fit the bitrate your upload can sustain.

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

Route, fleet, and storage issues appear in [System health](attention.md). Open it from the top bar.

![The System health panel with one active issue](../images/user-guide/system-health.jpg)

Select **Mark known** to move an issue to the **Known** tab. It then no longer counts as active. When no issue is active, the panel shows **All clear**.

Each route issue links to the affected route.
