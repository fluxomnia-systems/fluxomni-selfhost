{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "9bcf0577d1754ed412cd168b9a8c9c67f0559266517dc661b4efc4aa6a7bcff1",
    "docs/src/api/workflows.md": "5425f2f79d52f287f15de53aae5b39786991d927ba536b7978e08a0b5677371b",
    "docs/src/release-manifest.json": "9cbcbfe95b81b440ec9f104961f1861eed400ddf87bced939973bb87fd655bce",
    "docs/src/user-guide/artifacts.md": "c6145a2b7032b273d1b62bcc3b78edafdb7b4155512ba4a4cf8d2be897b29e39",
    "docs/src/user-guide/routes.md": "d54dcfdc1f32ac3ef1a21d5d1a596f5bed7924ebc54cb9c1a58c476723e422de",
    "docs/src/user-guide/rundowns.md": "b8b072222316bb273e59ca3f12adb8bafdb1734383e27f2d904b2ac4c6e0cba3",
    "scripts/generated-version-map.sh": "65c89d8839030d5471ec3669bab08cb2f468bc18864688cb143d332192754c7d"
  },
  "topic": {
    "contractFields": [
      "setPlaylist",
      "setPlaylistSequential",
      "startSequentialPlayback",
      "stopSequentialPlayback"
    ],
    "guide": {
      "Actions": "Prepare mismatched files. Apply a saved rundown only on an idle, unscheduled route.",
      "Inspect": "Check queue order, file availability, baseline and active schedule.",
      "Prerequisites": "Library media and access to the target route.",
      "Purpose": "Prepare a playlist for playout",
      "Recovery": "For DIFF or ERROR, follow [playlist diagnostics](diagnostics.md#playlist-file-errors).",
      "Verify": "Refresh Playlist readiness and verify the next start and time zone."
    },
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
      },
      {
        "heading": "## Create and save",
        "source": "docs/src/user-guide/rundowns.md"
      },
      {
        "heading": "## Check playlist readiness",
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

- **Purpose** — Prepare a playlist for playout
- **Prerequisites** — Library media and access to the target route.
- **Inspect** — Check queue order, file availability, baseline and active schedule.
- **Actions** — Prepare mismatched files. Apply a saved rundown only on an idle, unscheduled route.
- **Verify** — Refresh Playlist readiness and verify the next start and time zone.
- **Recovery** — For DIFF or ERROR, follow [playlist diagnostics](diagnostics.md#playlist-file-errors).

Source: docs/src/user-guide/routes.md

### Playlist

In the 26.4.2 preview, the playlist header no longer shows **LIVE**. The active row and playback controls show what’s playing. Check the route header for delivery status. **Running** means the route carries media with no live outputs. **LIVE** means at least one output is live.

Choose the **Playlist** or **Everything** view of the route page to manage file-based playout:

- **Now playing** — current file, codec summary, progress, and transport controls.
- **Queue status** — readiness, local-file count, mismatch warnings, and stream errors.
- **Google Drive import** — load files from a Drive folder or file URL/ID, then start downloads to the assigned media node. Configure the required API key first in [Settings → Artifacts → Google Drive](../user-guide/settings.md#google-drive).
- **File list** — codec metadata plus signal-integrity badges such as **REF**, **DIFF**, or **ERROR**.

Source: docs/src/user-guide/routes.md

### Playlist programming

In the 26.4.2 preview, **Planned program** and the schedule control appear above the queue. On earlier builds, open **Playlist settings**. Each row can show its duration and offset. A looping playlist has no finite total. If media is unavailable, the total is unknown.

1. Select **Schedule** to set a start or **Edit** to change one. On phones the form opens inline above the queue.
2. Under **Repeat**, choose **Once**, **Every day** or **Selected weekdays**. Set the date or days as needed, then check the time and time zone. Confirm replacement if you switch between a one-time and a recurring start.
3. Select **Schedule** or **Save changes**. Check the start shown above the queue. In the preview, recurring schedules reopen with their saved repeat setting, days, time and time zone. A one-time start uses the browser’s time zone in both the summary and the reopened form, even if you canceled an edit in another zone. You can pause or resume a recurring schedule here.

In Signal and Classic, the **Playlist actions** menu stays within reach while its button is visible. The menu closes if you scroll the button out of view or behind sticky controls. With the menu open, press **Tab** to reach the first available action or **Escape** to return focus to the visible button.

For a clip between files, expand **Stinger settings** below the queue. It starts collapsed. Select **Choose clip** and **Enable**. The stinger plays between completed files during sequential playback. Manual controls skip it.

When playback is confirmed, **Edit playback time** opens the timestamp editor on the progress line. You can also scrub **Playback position**. Until playback is confirmed, the progress line stays idle and the timestamp editor is not available.

**Add** opens the Library picker. **Playback preparation** can prepare the selected videos, and the current queue, for the output format of the route. Check **Prepare selected videos for the output format** in the picker. For the current queue, open **Playlist actions** and choose **Prepare files** in Signal or **Normalize files** in Classic. If the node loses its prepared copies, choose **Prepare again** and wait for readiness before playback. Preparation leaves the original Library files unchanged. When a prepared playlist refuses a new video, the dialog says why and turns preparation on. Select **Add** again.

Open **Ready to go live?** (**Go-live readiness** in the Classic look) to see the findings for the selected flow. Choose **Playlist**, **Live source**, or **Relay** under **Flow**. Each line shows **Ready**, **Waiting**, or **Context**, and **Open** jumps to the panel that controls it. The checklist previews placement and capacity rules. It does not start streams.

Saved program order lives on the [Rundowns](../user-guide/rundowns.md) page. Apply one saved revision from **Rundowns** in the Playlist panel when the route is idle and has no schedule.

Source: docs/src/user-guide/rundowns.md

## Apply to an idle route

Apply from the route, not from the rundown editor. Open an idle route that has no playlist schedule, and choose the **Playlist** view. In the Playlist panel, open **Rundowns**, choose the saved rundown and click **Apply rundown**.

The route must be idle, and its playlist must not have a schedule. Apply copies that exact saved revision into the route playlist.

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

Source: docs/src/user-guide/rundowns.md

## Create and save

1. Click **New rundown**.
2. Enter a **Rundown name**.
3. Open **Add Library media** and select files. The same clip can be placed more than once.
4. Review **Program order** and the **Planned total**.
5. Click **Save rundown**.

The editor shows **Unsaved** while the draft differs from the saved revision. **Reload saved** restores the last saved revision. Saving does not change a route that already applied an older copy.

Library files used by a saved rundown stay protected from ordinary deletion until that use is removed.

Source: docs/src/api/workflows.md

## Check playlist readiness

Use a visible route ID from `routes.allRoutes`. Run this read-only query
with the installation's authorized GraphQL client.

```graphql
query InspectPlaylist($id: RouteId!) {
  routes {
    readiness(id: $id, input: {intent: PLAYLIST}) {
      evaluatedAt
      validUntil
      readyToAttempt
      findings { code status message preventsAttempt }
    }
  }
}
```

Check `evaluatedAt` and refresh expired evidence after `validUntil`.
If `readyToAttempt` is false, inspect findings with `preventsAttempt` set
to true. Read each finding’s `message` before proposing a fix. Multiple findings
can block the same attempt. If placement is waiting for retirement or withdrawal,
find the matching route ID under `fleet.mediaNodes.assignedRoutes`. Compare
`desiredState.assignmentEpoch`, `appliedEpoch` and `manifestDeliveryState`.
Even matching epochs and `APPLIED` only confirm the current manifest.
An earlier node process may still hold a reservation if its shutdown was
never confirmed. Report the route ID, epochs and readiness message for
[ownership recovery](../getting-started/capacity-upgrades.md). Preserve
the ledger. Before planned restarts, disable routes and wait for reservations
to clear while the node is still connected.

On Edge builds that expose execution holds, add these fields inside
`readiness` after checking the running schema. Older releases can use the
query above.

```graphql
pendingWithdrawals { epoch wholeRoute }
retiringReservations { epoch wholeRoute }
```

A pending withdrawal lacks a committed shutdown receipt. A retiring reservation
retains capacity pending shutdown proof. Compare their decimal epochs with
the current assignment. A whole-route hold at an older epoch confirms
unresolved prior ownership even when the new manifest is applied. Output-only
holds have `wholeRoute: false`. Do not count both lists as separate incidents.
Null means the snapshot was unavailable. Refresh before drawing conclusions.
Empty lists do not rule out other placement constraints.

For a blocking `MEDIA` finding, check for an empty queue, missing
files or incomplete preparation. A healthy node alone cannot establish
playlist readiness. Recheck after resolving blockers. Confirm actual playback
and destination receipt separately.
