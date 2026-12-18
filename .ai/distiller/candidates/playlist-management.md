{
  "generator": "7048344ba627598a67edafca9a18bd4684b65aba78539f21b68e398546621ac0",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "9bcf0577d1754ed412cd168b9a8c9c67f0559266517dc661b4efc4aa6a7bcff1",
    "docs/src/api/workflows.md": "a41358efab33a60e0e010c9ca01378c3fc9182c6a10fb970083342226720c71b",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "docs/src/user-guide/artifacts.md": "1c42f93e227bd83ff761c3c98679c9cff0096e03773fb8bb3a08974d395417ce",
    "docs/src/user-guide/routes.md": "50e7ca4c4197c16a35acb36d2b62ea6d0fca5cdd24fa2f166e1fa1fd69419130",
    "docs/src/user-guide/rundowns.md": "b147f13d57d163099133626ff9be2aa1e09ad5e5903e3059e96a954a155a77ea",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "contractFields": [
      "setPlaylist",
      "setPlaylistSequential",
      "startSequentialPlayback",
      "stopSequentialPlayback"
    ],
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "### Playlist",
        "source": "docs/src/user-guide/routes.md"
      },
      {
        "heading": "### Playlist programming",
        "source": "docs/src/user-guide/routes.md"
      },
      {
        "heading": "## Apply to an idle route",
        "source": "docs/src/user-guide/rundowns.md"
      },
      {
        "heading": "## Playlists, Artifacts, And Settings",
        "source": "docs/src/api/workflows.md"
      }
    ],
    "sources": [
      "docs/src/user-guide/routes.md",
      "docs/src/user-guide/rundowns.md",
      "docs/src/user-guide/artifacts.md",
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

### Playlist

Switch the route workspace to **Playlist Playout** to manage file-based playout:

- **Now playing** — current file, codec summary, progress, and transport controls.
- **Queue status** — readiness, local-file count, mismatch warnings, and stream errors.
- **Google Drive import** — load files from a Drive folder or file URL/ID, then start downloads to the assigned media node. Configure the required API key first in [Settings → Artifacts → Google Drive](../user-guide/settings.md#google-drive).
- **File list** — codec metadata plus signal-integrity badges such as **REF**, **DIFF**, or **ERROR**.


Source: docs/src/user-guide/routes.md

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

The **Route readiness checklist** lists findings for the selected flow. Choose **Playlist**, **Live source**, or **Relay**, then use **Refresh readiness**. The checklist previews placement and capacity rules. It does not start streams.

![The route readiness checklist for the playlist flow](../images/user-guide/v264/route-readiness.jpg)

Saved program order lives on the [Rundowns](../user-guide/rundowns.md) page. Apply one saved revision from **Reusable rundown** in these playlist settings when the route is idle and has no schedule.


Source: docs/src/user-guide/rundowns.md

## Apply to an idle route

Apply from the route, not from the rundown editor. Open an idle route that has no playlist schedule, switch to **Playlist Playout**, and open **Playlist settings**. Under **Reusable rundown**, choose the saved rundown and click **Apply rundown**.

The route must be idle, and its playlist must not have a schedule. Apply copies that exact saved revision into the route playlist.

![Apply rundown on an idle route with no schedule](../images/user-guide/v264/rundown-apply.jpg)

Later edits to the saved rundown do not change the route until you apply again. See [Playlist programming](../user-guide/routes.md#playlist-programming) for timing, stingers, and schedules on the route itself.

Source: docs/src/api/workflows.md

## Playlists, Artifacts, And Settings

Public automation can:

- set playlist queue order
- enable sequential playback
- tag reusable library artifacts
- export settings
- import a controlled route spec

Use `LibraryFile` rows as durable artifact catalog records. Runtime file-state rows are for observation and troubleshooting.

The `manage-playlist-artifacts-settings-fleet.ts` example covers these flows.

