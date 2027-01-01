# System health

Use **System health** to review active route, fleet, and storage issues in one place before they interrupt your work. It replaces the separate Attention page of earlier releases.

Open it from the **System health** button in the top bar, also on a phone. The button shows **System healthy** when nothing needs action. In the Classic look the button is at the bottom of the side menu, and a phone has **Health** in the bottom bar.

![The System health panel with one active issue](../images/user-guide/system-health.jpg)

## Review active alerts

The **Active** tab lists the issues that need action:

- **Route issues** name the affected route and link to it, so you can check its sources, outputs, and state. In edge builds after 26.4.2 they also include a playlist that was playing when its route was turned off and a scheduled playlist start that did not happen. See [When a playlist is not playing](routes.md#when-a-playlist-is-not-playing).

  ![System health with the route issue for a stopped playlist](../images/user-guide/after-2642/system-health-playlist-stopped.jpg)
- **Fleet issues** name media-node conditions that can stop routes from running. Users with Fleet access also see a warning when a media node stays under CPU or memory pressure. Short spikes do not raise a warning.
- **Storage issues** name artifact storage limits that can block uploads and imports. They link to the artifact library.

Start with the critical issues, then open the linked route, node, or artifact library to investigate.

Failed background artifact jobs are listed as information. They do not raise the count on the button.

In edge builds after 26.4.2 the panel also shows:

- A warning for a Google Drive folder whose last check failed, with the folder name and the error. Its link opens the Drive folders view of Artifacts. The warning ends when a new check passes or the folder is removed. Another browser sees this after its next reload.
- A warning for a video made from photos whose render failed, or that was rendered but could not be saved to the Library, with the video name and the error. Its link opens **Video jobs**. The warning ends when the job is retried or canceled, or when the composition is saved again.
- The route issue for a playlist file whose preparation failed also while the route is off. The failed file blocks the next playlist start.

When no active issue exists, the panel shows **All clear**.

## Mark an alert as known

Use **Mark known** when an issue is understood and is being handled elsewhere. The issue moves to the **Known** tab and no longer counts as active.

Marking an issue as known does not repair the cause. Use **Restore** on the **Known** tab to return it to the active issues when it needs action again.

## Updates

Administrators see an **Updates** tab. It checks for stable releases and links to the upgrade guides. It does not install anything. To upgrade, follow the guide for the target release.

## Next steps

- [Routes](routes.md) — inspect route inputs, outputs, runtime state, and playback
- [Fleet](fleet.md) — inspect media-node health and artifact distribution
- [Artifacts](artifacts.md) — resolve storage limit and import issues
- [Monitoring](../getting-started/monitoring.md) — set up health and telemetry monitoring
