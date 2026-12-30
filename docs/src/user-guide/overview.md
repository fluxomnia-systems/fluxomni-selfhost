# User Guide

Use the **Control Surface** in your browser to operate Fluxomni. Check route health, see which source is on air, and manage outputs, playlists, media nodes, and local users.

This guide covers daily use of the Control Surface after you install Fluxomni. For installation and deployment, see the [Quick Start](../getting-started/quick-start.md) section.

This guide describes Fluxomni 26.4.2.

A short tour of routes, output audio, Portrait Fit, the experimental Smooth switching, System health and color themes. It has captions on the picture and background music:

<video controls playsinline preload="metadata" width="100%" poster="../images/user-guide/v2642-overview-poster.jpg">
  <source src="../videos/user-guide/v2642-overview.webm" type="video/webm">
</video>

## Key Concepts

**Route** — a named streaming configuration that connects sources to destinations. Open its page to manage sources, outputs, playlists, and playback. The active source can be live media, a playlist, or a file fallback.

**Input** — the endpoint that receives your source stream. Fluxomni generates a unique URL for each route depending on the chosen protocol (RTMP, SRT, or WebRTC). Point your encoder (OBS, FFmpeg, hardware encoder) at this URL.

**Output** — a destination where Fluxomni sends the incoming stream. Outputs are typically RTMP URLs for platforms like YouTube, Twitch, Facebook Live, or custom CDN endpoints.

**Media Node** — a server that processes media (transcoding, relaying, file playback). A single-host install runs one media node automatically. Larger deployments can attach multiple media nodes across different servers.

**Fleet** — the view of all attached media nodes, their health, capacity, and cached files.

**Playlist** — a queue of pre-recorded video files that a route can play out through its outputs, useful for scheduled programming or fallback content.

**Artifact** — a reusable source file or generated media asset tracked in the shared library. Artifacts can be uploaded once, tagged, monitored for storage usage, and reused from playlists or file-backup sources.

## Control Surface Layout

![The Routes page with the menu at the top](../images/user-guide/signal-look.jpg)

The Control Surface has a bar at the top and the current page below it. This look is named **Signal**. It is the default from 26.4.2.

### The top bar

- **Routes** — the main page for streams. It shows what is on air and where delivery stops.
- **Artifacts** — the shared source-file library. Upload files, import from Drive, add tags, check storage limits, and reuse files in playlists.
- **Rundowns** — saved program order. Edit and duplicate a rundown, then apply one revision to an idle route.
- **Fleet** — all media nodes. Check node health, assignments, heartbeat age, reachability, capabilities, and cached files.
- **Settings** — settings available to your role. Manage general defaults, artifact imports, media profiles, session security, users, and **Export / Import** of route configurations.
- **System health** — shows **System healthy**, or the state and the number of issues. Select it to review active and known issues and, for administrators, **Updates**.
- The sun or moon button switches between light and dark mode. It does not throw your color theme away: the switch back returns it.
- **Color themes** — opens a list of ready color themes. Your choice stays in this browser, and other people keep their own. An administrator can also make a theme from two colors and save it for everyone. A failed output stays red in every theme.
- **Signal look** — switches to the Classic look. See [Classic look](#classic-look).
- **Sign out** — shown when sign-in is on.

Point at the Fluxomni logo to see the version.

Select the name in a page heading to switch to another route, Fleet node, saved rundown, or Settings section.

### On a phone

A phone and a tablet have the same bar in two rows. The first row has the logo, **System health** and the tools. The second row has the pages. There is no bar at the bottom and no **More** menu.

### When the connection drops

The page stays open with its last data when the browser loses the server. Most breaks end in a moment, so nothing changes for the first 5 seconds.

- After 5 seconds the page turns gray and a banner says **Not current**. The data on the page is old. Do not read it as the state on air.
- After 30 seconds the banner says **Connection lost** and has a **Reload** button.
- The page gets its color back by itself when the server answers again.

Buttons still take clicks while the page is gray, but an action needs the server to take effect. A full **Connection lost** page shows only when the browser cannot reach the server at the first load.

### Classic look

The Classic look has a menu on the left side, boxes around the parts of a page, and more than one view of each page. Turn off the **Signal look** switch in the top bar to get it. The same switch in the side menu brings Signal back. The browser remembers the choice. A browser where you chose Classic stays in Classic until you switch.

In Classic:

- The side menu opens with icons only. Expand it to see the labels and the version. **Theme** in it switches between light and dark mode.
- On a phone, a bar at the bottom opens **Routes**, **Artifacts**, **Rundowns**, and **Health**. **More** opens Fleet, Settings, the theme, and sign out.
- The Routes list has the **Compact**, **Expanded** and **Signal** views. The route page has the **Split**, **Stacked** and **Signal** layouts.
- New route and Edit route show all settings in sections.

![The Routes page in the Classic look](../images/user-guide/routes-list.jpg)

Both looks have the same functions. This guide describes Signal and says where Classic is different.

## Next Steps

- [System health](attention.md) — review route, fleet, and storage issues
- [Rundowns](rundowns.md) — save, duplicate, and apply program order
- [Routes](routes.md) — learn how to create and operate routes
- [OBS Desk](obs-desk.md) — prepare Library media and monitor a Route from OBS
- [Artifacts](artifacts.md) — upload and reuse source files across routes
- [Fleet](fleet.md) — understand media node management
- [Settings](settings.md) — configure your Fluxomni instance
- [Export / Import](export-import.md) — move or restore route definitions
