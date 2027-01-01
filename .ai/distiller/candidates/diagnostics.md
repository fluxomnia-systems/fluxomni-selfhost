{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/getting-started/monitoring.md": "8f595a0dfcf9d3326cca3fb9de2936bfb67f820e973b8160eaa39accce206bf4",
    "docs/src/getting-started/troubleshooting.md": "d4c839f1ab02301fa3373615985a0087a920cd3ace39d813ff3ed3d732184508",
    "docs/src/release-manifest.json": "3b9c49c6b66ef831e93fa3dc516ee33f426fd8c2d8781f489fbc44e60dd194d3",
    "docs/src/user-guide/attention.md": "48be893aa9450b18843bac4c2a88c28576ebe187b6f22b78ae8b47222ccd9b6c",
    "scripts/generated-version-map.sh": "03ec8709adccee4c439d16cb88064b41976483a24bac22afda368876afbea543"
  },
  "topic": {
    "guide": {
      "Actions": "Check service state, node contact and file readiness for the affected route.",
      "Inspect": "Identify the target and review Critical alerts first.",
      "Prerequisites": "Access to System health or the affected host.",
      "Purpose": "Find the cause of an alert",
      "Recovery": "If the issue persists, report the failed check and affected resource. Marking it Known only acknowledges it.",
      "Verify": "Open Go-live readiness and check whether the original alert persists."
    },
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "## Installation Health Check (Doctor)",
        "source": "docs/src/getting-started/troubleshooting.md"
      },
      {
        "heading": "## Playlist File Errors",
        "source": "docs/src/getting-started/troubleshooting.md"
      },
      {
        "heading": "## Check Running State",
        "source": "docs/src/getting-started/troubleshooting.md"
      },
      {
        "heading": "## Review active alerts",
        "source": "docs/src/user-guide/attention.md"
      },
      {
        "heading": "## Next steps",
        "source": "docs/src/user-guide/attention.md"
      },
      {
        "heading": "## Fleet telemetry",
        "source": "docs/src/getting-started/monitoring.md"
      },
      {
        "heading": "## Mark an alert as known",
        "source": "docs/src/user-guide/attention.md"
      }
    ],
    "sources": [
      "docs/src/getting-started/troubleshooting.md",
      "docs/src/getting-started/monitoring.md",
      "docs/src/user-guide/attention.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.2"
  },
  "version": "v26.4.2"
}

- **Purpose** — Find the cause of an alert
- **Prerequisites** — Access to System health or the affected host.
- **Inspect** — Identify the target and review Critical alerts first.
- **Actions** — Check service state, node contact and file readiness for the affected route.
- **Verify** — Open Go-live readiness and check whether the original alert persists.
- **Recovery** — If the issue persists, report the failed check and affected resource. Marking it Known only acknowledges it.

Source: docs/src/getting-started/troubleshooting.md

## Installation Health Check (Doctor)

For tab completion, add `source <(fluxomnictl completion bash)` to `~/.bashrc` in Bash 4 or later. In Zsh, add `source <(fluxomnictl completion zsh)` to `~/.zshrc` after `compinit`. Run the same command in the current shell to enable completion immediately. Type `fluxomnictl configure-s3 --endpoint`, then press Space and Tab for Hetzner examples.

If you have issues during or after installation, run the admin tool. It finds the install folder, so you can run it from any directory:

```bash
fluxomnictl doctor
```

If that command is missing, download the current launcher and install the tool. This does not pull images or restart services. A `curl | bash` install does not leave `install.sh` on disk, so use this form:

```bash
curl -fsSL https://install.fluxomni.io -o install.sh
bash install.sh tools
```

`tools` looks in `~/fluxomni` and `~/fluxomni-media-node`. For another folder, set `FLUXOMNI_DIR`. It refuses an install older than v26.4.0. Keep using `./doctor.sh` on those older installs.

Root installs the tool to `/usr/local/bin`. Other users get `~/.local/bin`. Add that folder to `PATH` if the shell cannot find the command. `sudo` does not search `~/.local/bin`, so a non-root install needs the full path when a later step needs root.

A full install and a standalone media node can both exist. Pick one with `--dir` or `--target`:

```bash
fluxomnictl --dir ~/fluxomni-media-node doctor
fluxomnictl --target media-node doctor
```

`./doctor.sh` in the install folder does the same check after `tools` has updated it. Until then, an older `./doctor.sh` is a separate script and does not call `fluxomnictl`.

The check covers:

- Docker and Docker Compose installation
- Environment configuration (`.env`)
- Port availability (checks for conflicts with other services)
- Container running status
- Disk space and data directory integrity

For preparation limits, run `fluxomnictl preparation check`. It lists every failed host check, with a fix for each one.

Source: docs/src/getting-started/troubleshooting.md

## Playlist File Errors

Files in a route playlist show a signal integrity badge:

- **REF** — the file matches the reference stream parameters. Also check queue readiness and file availability on the assigned node.
- **DIFF** — the file has different codec, resolution, or frame rate than the reference. This may cause brief glitches or quality changes during playback transitions.
- **ERROR** — the file could not be probed. It may be corrupt, still downloading, or in an unsupported format.

Inspect the route baseline and the file metadata before choosing a repair.
For DIFF warnings, use the route's [Playback preparation](../user-guide/routes.md#playlist-programming)
to prepare files for that baseline, or re-encode them to match its codec,
resolution, frame rate and audio channels.

For ERROR, check whether the file is still downloading and whether it is
available on the assigned media node. Review its probe error before replacing
the file. Open **Fleet** to inspect artifact distribution and node contact.

After preparation or download completes, refresh the route readiness checklist
for **Playlist**. Review the remaining findings before starting playback.
Readiness checks preview placement and capacity rules. They do not start a stream.

Source: docs/src/getting-started/troubleshooting.md

## Check Running State

From your install directory:

```bash
docker compose ps
```

Source: docs/src/user-guide/attention.md

## Review active alerts

The **Active** tab lists the issues that need action:

- **Route issues** name the affected route and link to it, so you can check its sources, outputs, and state. In edge builds after 26.4.2 they also include a playlist that was playing when its route was turned off and a scheduled playlist start that did not happen. See [When a playlist is not playing](../user-guide/routes.md#when-a-playlist-is-not-playing).

- **Fleet issues** name media-node conditions that can stop routes from running. Users with Fleet access also see a warning when a media node stays under CPU or memory pressure. Short spikes do not raise a warning.
- **Storage issues** name artifact storage limits that can block uploads and imports. They link to the artifact library.

Start with the critical issues, then open the linked route, node, or artifact library to investigate.

Failed background artifact jobs are listed as information. They do not raise the count on the button.

In edge builds after 26.4.2 the panel also shows:

- A warning for a Google Drive folder whose last check failed, with the folder name and the error. Its link opens the Drive folders view of Artifacts. The warning ends when a new check passes or the folder is removed. Another browser sees this after its next reload.
- A warning for a video made from photos whose render failed, or that was rendered but could not be saved to the Library, with the video name and the error. Its link opens **Video jobs**. The warning ends when the job is retried or canceled, or when the composition is saved again.
- The route issue for a playlist file whose preparation failed also while the route is off. The failed file blocks the next playlist start.

When no active issue exists, the panel shows **All clear**.

Source: docs/src/user-guide/attention.md

## Next steps

- [Routes](../user-guide/routes.md) — inspect route inputs, outputs, runtime state, and playback
- [Fleet](../user-guide/fleet.md) — inspect media-node health and artifact distribution
- [Artifacts](../user-guide/artifacts.md) — resolve storage limit and import issues
- [Monitoring](../getting-started/monitoring.md) — set up health and telemetry monitoring

Source: docs/src/getting-started/monitoring.md

## Fleet telemetry

The [Fleet](../user-guide/fleet.md) page shows per-node telemetry:

- **Heartbeat** — time since the last heartbeat from each media node.
  A heartbeat that stops advancing means Fleet has lost contact with that node.
- **Worker** — active worker process count.
- **Assignments** — number of routes placed on the node.
- **Cache** — number of cached playlist files.
- **Reachability** — whether the node is publicly reachable.
- **Scheduling** — whether the node accepts new work.

Source: docs/src/user-guide/attention.md

## Mark an alert as known

Use **Mark known** when an issue is understood and is being handled elsewhere. The issue moves to the **Known** tab and no longer counts as active.

Marking an issue as known does not repair the cause. Use **Restore** on the **Known** tab to return it to the active issues when it needs action again.
