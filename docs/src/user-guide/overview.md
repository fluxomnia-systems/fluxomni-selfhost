# User Guide

Use the **Control Surface** in your browser to operate Fluxomni. Check route health, see which source is on air, and manage outputs, playlists, media nodes, and local users.

This guide covers daily use of the Control Surface after you install Fluxomni. For installation and deployment, see the [Quick Start](../getting-started/quick-start.md) section.

This guide describes Fluxomni 26.4.2. Until that release is out, the `edge` build has this interface.

A short tour of the new design, System health, Signal and color themes:

<video controls muted playsinline width="100%">
  <source src="../videos/user-guide/v2642-overview.webm" type="video/webm">
</video>

## Key Concepts

**Route** — a named streaming configuration that connects sources to destinations. Open its workspace to manage sources, outputs, playlists, and playback. The active source can be live media, a playlist, or a file fallback.

**Input** — the endpoint that receives your source stream. Fluxomni generates a unique URL for each route depending on the chosen protocol (RTMP, SRT, or WebRTC). Point your encoder (OBS, FFmpeg, hardware encoder) at this URL.

**Output** — a destination where Fluxomni sends the incoming stream. Outputs are typically RTMP URLs for platforms like YouTube, Twitch, Facebook Live, or custom CDN endpoints.

**Media Node** — a server that processes media (transcoding, relaying, file playback). A single-host install runs one media node automatically. Larger deployments can attach multiple media nodes across different servers.

**Fleet** — the view of all attached media nodes, their health, capacity, and cached files.

**Playlist** — a queue of pre-recorded video files that a route can play out through its outputs, useful for scheduled programming or fallback content.

**Artifact** — a reusable source file or generated media asset tracked in the shared library. Artifacts can be uploaded once, tagged, monitored for storage usage, and reused from playlists or file-backup sources.

## Control Surface Layout

![Routes list with the navigation menu visible](../images/user-guide/routes-list.jpg)

The Control Surface has a sidebar on the left and the current page on the right. The sidebar opens with icons only. Expand it to see the labels, the Fluxomni name, and the version. The browser remembers your choice.

### Operate

- **Routes** — the main page for streams. It includes search, three views, route status, and output actions.
- **Artifacts** — the shared source-file library. Upload files, import from Drive, add tags, check storage limits, and reuse files in playlists.
- **Rundowns** — saved program order. Edit and duplicate a rundown, then apply one revision to an idle route.

### Fleet

- **Fleet** — a list of all media nodes. Check node health, assignments, heartbeat age, reachability, capabilities, and cached files.

### Bottom of the sidebar

- **Theme** — switches between light and dark mode. The label shows the mode it switches to.
- **Color themes** — opens a list of four ready color themes. Your choice stays in this browser, and other people keep their own. An administrator can also make a theme from two colors and save it for everyone. A failed output stays red and a backup source stays amber in every theme.
- **Settings** — settings available to your role. Manage general defaults, artifact imports, media profiles, session security, users, and **Export / Import** of route configurations.
- **System health** — shows **System healthy**, or the state and the number of issues. Select it to review active and known issues and, for administrators, **Updates**.

Select the name in a page heading to switch to another route, Fleet node, saved rundown, or Settings section.

### On a phone

A bar at the bottom opens **Routes**, **Artifacts**, **Rundowns**, and **Health**. **More** opens Fleet, Settings, the theme, and sign out.

### Signal look

The side menu has a **Signal look** switch. On a desktop it replaces the side menu with a bar at the top and removes the boxes around the page. The current look stays the default, and the browser remembers the choice. The pictures in this guide show the default look.

With the Signal look on, the Routes list and every route page open in Signal. The **View** switch of the list and the layout switch of the route page are hidden. Expanded cards and the Split and Stacked layouts are not available in the look. Turn the look off to get the saved view of each page back.

![The Routes page in the Signal look](../images/user-guide/signal-look.jpg)

![A route page in the Signal look](../images/user-guide/signal-look-route.jpg)

## Next Steps

- [System health](attention.md) — review route, fleet, and storage issues
- [Rundowns](rundowns.md) — save, duplicate, and apply program order
- [Routes](routes.md) — learn how to create and operate routes
- [OBS Desk](obs-desk.md) — prepare Library media and monitor a Route from OBS
- [Artifacts](artifacts.md) — upload and reuse source files across routes
- [Fleet](fleet.md) — understand media node management
- [Settings](settings.md) — configure your Fluxomni instance
- [Export / Import](export-import.md) — move or restore route definitions
