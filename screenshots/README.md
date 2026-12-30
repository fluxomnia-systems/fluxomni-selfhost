# Selfhost Docs Screenshots

Playwright-based screenshot automation for the Fluxomni selfhost user guide. The capture suite connects to a running Fluxomni instance, signs in as an admin when required, seeds realistic route data through GraphQL, and writes the resulting screenshots directly into the mdBook image tree.

## Quick Start

```bash
cd screenshots
npm install
npx playwright install chromium

# Capture against a local instance (default http://localhost)
npm run capture

# Capture against a specific instance
FLUXOMNI_URL=http://192.168.1.100 npm run capture

# Capture against an auth-enabled instance
FLUXOMNI_URL=http://192.168.1.100 FLUXOMNI_ADMIN_PASSWORD=secret npm run capture

# Capture only the short landing/product overview video
FLUXOMNI_URL=http://192.168.1.100 FLUXOMNI_ADMIN_PASSWORD=secret npm run capture:overview

# Capture v26.4.0 operator surfaces (rundowns, playlist, library, fleet)
FLUXOMNI_URL=http://192.168.1.100 FLUXOMNI_ADMIN_PASSWORD=secret npm run capture:v264

# Run headed to watch the browser
npm run capture:headed
npm run capture:v264:headed
```

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `FLUXOMNI_URL` | `http://localhost` | Base URL of the Fluxomni instance |
| `FLUXOMNI_ADMIN_USER` | `admin` | Admin username for login |
| `FLUXOMNI_ADMIN_PASSWORD` | _(empty)_ | Admin password, required when auth is enabled |
| `FLUXOMNI_VIDEO_OUTPUT_DIR` | suite default | Optional directory for guided and v26.4.0 WebMs |
| `FLUXOMNI_CAPTURE_MEDIA_NODE_CONTAINER` | _(empty)_ | Name of the local media node container. When set, the Signal outputs go live |
| `FLUXOMNI_CAPTURE_OBS_PASSWORD` | _(empty)_ | Password of the OBS WebSocket server. Required for `obs-desk.png` |
| `FLUXOMNI_CAPTURE_OBS_PORT` | `4455` | Port of the OBS WebSocket server on this machine |

Regenerating images and videos requires a reachable Fluxomni instance. v26.4.0 stills and WebMs require a **v26.4.0** or newer instance. The current stills and `flow-overview.webm`, `rundowns.webm` and `playlist-programming.webm` show the published **26.4.2** release in the Signal look, which is the default, with the Plum colors that a new browser starts with. `routes-list.jpg` and `route-workspace.jpg` show the Classic look; their captures set it in the browser storage. `login.jpg` is captured in a new browser context without a session, and only when the instance asks for sign-in. Passwords, enrollment codes, stream keys, and Tailscale-only hosts stay in the environment or on the live page; they are not written into this repository. When `FLUXOMNI_URL` is unset, the suite tries `http://localhost`. If that instance is down or returns an error, the capture run skips instead of failing, so docs CI does not need a live stack.

### Check the end of the run

A skipped or failed capture leaves the old picture in the docs. At the end of each run the suite prints the list **Not captured. The docs keep the old file, if there is one**, with the reason for each image. Read this list before you commit. An image on it can still show an old release.

Some images need more than a running stack:

- `login.jpg` needs an instance with named-user sign-in.
- `v264/artifacts-slideshow.jpg` needs object storage. A default server install has it.
- `v264/fleet-preparation.jpg` needs a media node with hard preparation limits. The host must use cgroup v2. See [Preparation limits](#preparation-limits).
- `obs-desk.png` needs a running OBS. See [OBS Desk](#obs-desk).

## Signal scenario with live outputs

`helpers/signal-scenario.ts` creates three routes. The main route has nine outputs to YouTube, Twitch, Facebook, TikTok, Instagram and two custom servers. One Twitch output does not send, so the pictures also show a problem.

Without extra setup the outputs stay off, and the Signal pictures show no bitrate. Set `FLUXOMNI_CAPTURE_MEDIA_NODE_CONTAINER` when the media node runs in Docker on the same machine as the capture run:

```bash
FLUXOMNI_CAPTURE_MEDIA_NODE_CONTAINER=fluxomni-media-node FLUXOMNI_URL=http://control.example.com npm run capture
```

The helper then adds the platform host names to `/etc/hosts` inside that container. They point at the Docker host. A local FFmpeg receiver takes every output. No stream leaves the machine when the named container is the node that runs the routes. The helper needs `docker` and `ffmpeg` on the capture machine. Use it only with a test stack: the container cannot reach the real platforms until it is created again.

## OBS Desk

`captures/obs-desk.spec.ts` opens the dock page at the size of an OBS dock and connects to a real OBS on the same machine:

```bash
FLUXOMNI_URL=http://localhost FLUXOMNI_ADMIN_PASSWORD=secret FLUXOMNI_CAPTURE_OBS_PASSWORD=obs-secret \
  npx playwright test obs-desk
```

- Turn on the WebSocket server in OBS. The current image was made with OBS 32.1. OBS 30.0 is too old for the dock.
- Open Fluxomni through HTTPS or `localhost`. The dock does not connect to OBS from another plain HTTP address.
- Use a test profile in OBS. The capture changes its stream service. It does not start a stream or a recording.

## Preparation limits

The Fleet page shows preparation figures only when the media node enforces hard limits. Set them up as in [Offline Preparation Resource Limits](../docs/src/getting-started/configuration.md#offline-preparation-resource-limits) on a Linux host with cgroup v2, then run:

```bash
npx playwright test v264-fleet --grep preparation
```

On an instance without these limits the capture is skipped and the old picture stays.

## Callouts

All captures draw callouts with `addCallout` from `helpers/pacing.ts`. A thin frame marks the target. The label stands outside the target, in the place that covers the least other content, and the arrow stops at the frame, so a callout does not cover a small block. Inside an open dialog the callout is drawn in the dialog.

## What the suite captures

### Page screenshots

These replace the top-level images referenced from the user-guide pages in `docs/src/images/user-guide/`:

- `routes-list.jpg`
- `create-route.jpg`
- `route-workspace.jpg`
- `routes-signal.jpg`
- `route-signal.jpg`
- `signal-look.jpg`
- `route-edit-advanced.jpg`
- `artifacts.jpg`
- `artifacts-add-files.jpg`
- `artifacts-storage.jpg`
- `system-health.jpg`
- `fleet.jpg`
- `settings.jpg`
- `settings-artifacts.jpg`
- `settings-media-profiles.jpg`
- `settings-security.jpg`
- `settings-users.jpg`
- `export-import.jpg`
- `export-import-preview.jpg` (previews an import with one renamed route and does not apply it)
- `login.jpg`
- `obs-desk.png` (from `captures/obs-desk.spec.ts`)

### Guided flows

These step-by-step walkthrough images are written to `docs/src/images/user-guide/flows/`:

- `create-route-1-open.jpg`
- `create-route-2-dialog.jpg`
- `create-route-3-identity.jpg`
- `create-route-4-connection.jpg` (only on builds with the Route created dialog)
- `create-route-5-created.jpg`
- `add-output-1-workspace.jpg`
- `add-output-2-dialog.jpg`
- `add-output-3-connection.jpg`
- `add-output-4-added.jpg`

The guided-flow suite also records short interaction videos in `screenshots/recordings/user-guide/` by default.
Set `FLUXOMNI_VIDEO_OUTPUT_DIR` to place the recordings somewhere else:

- `create-route.webm`
- `add-output.webm`
- `flow-overview.webm`

The videos start from the loaded Routes page, then use mouse movement, short pauses, and delayed typing for readable pacing. Each flow asserts the important intermediate UI state is visible, then returns to the Routes page before ending.

`docs/src/videos/user-guide/v2642-overview.webm` is edited by hand from screen recordings, with section cards, captions and music. No capture script writes it.

`flow-overview.webm` is the landing-oriented overview. It creates an RTMP route through the UI, reads the generated publish URL, starts an FFmpeg publisher, waits for the route to become live, opens the HLS preview, adds a YouTube-style output, and saves the recorded browser interaction. The wait between the start of the publisher and the first picture is cut from the video.

### v26.4.0 operator surfaces

`npm run capture:v264` drives the Fluxomni web app surfaces added in v26.4.0. It seeds only routes, library files, and rundowns whose names include `docs-v264`, then deletes those objects. It does not change Fleet admission limits, start playlist playback, submit preparation or slideshow render jobs, or issue an enrollment code.

Stills are written to `docs/src/images/user-guide/v264/` when the UI can be driven:

- `rundowns.jpg` — Rundowns editor with planned total and library order
- `rundown-duplicate.jpg` — duplicated saved revision
- `rundown-apply.jpg` — apply that revision to a suite-owned idle route with no schedule
- `playlist-timing.jpg` — planned item timing and program total
- `playlist-stinger.jpg` — stinger clip selected from the library
- `playlist-schedule.jpg` — weekday schedule, IANA zone, and next occurrence
- `playlist-cue.jpg` — timestamp editor when cueing is enabled, otherwise the idle progress line
- `playlist-prepare.jpg` — unchecked "Prepare selected videos for the output format" option in the playlist picker; the suite does not choose it or run **Normalize files**
- `route-readiness.jpg` — readiness checklist for the playlist flow
- `artifacts-slideshow.jpg` — photo order and five-second timing, before render
- `artifacts-thumbnails.jpg` — thumbnail state for an uploaded video
- `artifacts-recording.jpg` — recording preview and preserve state, only when a recording already exists
- `fleet-control.jpg` — control connection shown separately from media access
- `fleet-capacity.jpg` — route and output ceilings and reserved demand
- `fleet-preparation.jpg` — preparation CPU, memory, task, and queue figures
- `fleet-enroll.jpg` — Add Node enrollment form, with secrets masked

Short WebMs use the same callout pacing as the guided flows. Before the recording, the suite waits until the Library thumbnails are ready. This can take more than a minute. By default they are written where the user guide embeds them, `docs/src/videos/user-guide/`:

- `rundowns.webm` — create, save, and duplicate a rundown
- `playlist-programming.webm` — timing, stinger, weekday schedule, and readiness

Stills from this command are already under `docs/src/images/user-guide/v264/`. Leave `FLUXOMNI_VIDEO_OUTPUT_DIR` unset so the two WebMs land in `docs/src/videos/user-guide/` next to `flow-overview.webm`. If you set `FLUXOMNI_VIDEO_OUTPUT_DIR`, copy `rundowns.webm` and `playlist-programming.webm` into `docs/src/videos/user-guide/` before you commit. The user-guide pages embed those paths. Until the files exist, docs link check warns and continues; other missing images still fail the check.

#### Not captured automatically

These stay out of the suite because the UI action is unsafe, depends on lab state the suite must not invent, or the control stays disabled until real playback:

- Timestamp cue and scrub while media is playing. The editor is captured only when **Edit playback time** is already enabled. The suite does not start playout to force it.
- Slideshow render. Composition stops before **Create video**, which publishes an MP4 to object storage.
- Recording preserve, FLV preview, and retention. Those shots run only when a `RECORDING` file is already in the Library. The suite does not create one.
- Enrollment issuance. The Add Node form is opened and **Generate join command** is not clicked. Commands, one-time codes, private keys, and Tailscale hosts are masked before the still.
- Capacity ceiling edits. The **Edit node** dialog is shown and **Save** is not clicked.
- Preparation jobs. The prepare control and Fleet preparation panel are shown. No preparation job is submitted.
- Apply rundown against an existing lab route. Apply runs only on the idle `docs-v264` route created for the capture, and only when that route has no schedule.

## From the repo root

```bash
make screenshots
```

Use the root-level wrapper when you want the same install and capture behavior that the main README documents.
