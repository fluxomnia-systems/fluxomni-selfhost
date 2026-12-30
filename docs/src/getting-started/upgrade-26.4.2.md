# Upgrade to 26.4.2

**Upgrading from v26.4.1?** Rehearse the upgrade and cold restore on an isolated copy of your installation before scheduling downtime. Use the matching v26.4.2 installer assets and all three versioned images. Do not substitute `edge` or `latest` for the version pin.

**Plan downtime.** The new control plane upgrades SQLite from schema 37 to 38 on startup. This is a one-way change. Before the first start, take a cold backup and retain the original images. Never run an older binary against a database the new control plane has opened, even after a failed start.

## Check your starting point

Use this procedure for an installer-managed v26.4.1 stack with an initialized capacity ledger. Upgrade the control plane, frontend, local media node and every standalone media node in one maintenance window.

- Use Bash, curl, Python 3, local Docker Engine and Docker Compose 2.20 or newer. Run as the original installer user on each host. Keep the original project name, installation directory, settings and credentials.
- Confirm the existing Compose project uses the default bundle and a single local SQLite bind. From the full installation directory, `docker compose --profile auto-update ps --all --quiet control-plane` must return exactly one ID. Keep the containers, including stopped ones. Do not run `docker compose down`.
- For older versions or a missing ledger, stop here. Follow the [26.4.1 guide](upgrade-26.4.1.md) and [capacity maintenance rules](capacity-upgrades.md#choose-the-command) for your starting release. Never use `initial` to bypass a failed drain.
- Manual deployments, remote Docker, custom entrypoints, changed or overlapping data mounts, SQLite in a named volume, shared volumes, symlinked paths and unknown owners need a separate migration plan. Resolve pending migrations or missing credentials before proceeding. See [storage and automation limits](capacity-upgrades.md#supported-storage-and-automation).

### Review changes before the maintenance window

- Check the [release notes](../changelog.md#v2642---29-december-2026) for API changes. Regenerate GraphQL clients against the matching schema and test forwarding destinations, playlist loop modes and timestamp parsing.
- Record backup priorities and preferred sources. If multiple live backups are enabled, startup keeps the enabled preferred backup or the first enabled one by priority and disables the rest. Check the new ten-second primary recovery hold on routes without a saved value.
- Keep each media node’s data directory. On the first restart after upgrading, a node cannot yet prove its earlier processes stopped. Verify shutdown and reservations before restoring traffic.
- If moving originals to S3, block public access to the bucket and check authenticated reads through the media relay. Keep storage changes separate from the version upgrade.

### Existing accounts and fresh installs

Verify a password Admin or working browser OIDC before maintenance. The new control plane refuses to start a non-loopback HTTP listener without one of these. If the server still allows anonymous administration, restrict UI and API access and [secure it on the old build](first-stream.md#create-the-first-operator-account) first. An upgrade does not create a replacement Admin or reset a password. Omit password options on upgrades and standalone nodes.

Only a fresh full installation using local sign-in on a supported build uses [offline first Admin setup](quick-start.md#first-admin-on-supported-builds). Keep it private, enter the password at the hidden prompts or use a protected file or private pipe, then verify sign-in as `admin`. Keep browser OIDC configuration intact and omit password options for OIDC.

## Drain and save a recovery point

1. Pause deployments and automatic updates on every host. Stop Watchtower if running and keep it off. Disconnect publishers and block other operators and automation from making changes.
2. Record enabled route IDs, owners, source assignments and playlist order. For each output, record its ID, destination, enabled state, audio selection and mix-in levels. Keep secrets out of the record. Disable **all routes** while the old control plane and nodes are running. Keep output configurations intact.
3. Wait for Fleet to show zero committed, starting and retiring reservations for both routes and outputs on every node. **Drain node** only prevents new placement. An offline node or a pending retirement means you must wait or recover the old reporter.
4. Record image IDs and digests on each host. Save the actual v26.4.1 images, installer assets, Compose files, overrides and private settings. In each installation directory run `docker compose --profile auto-update stop --timeout 30` and check `docker compose ps --all`. Confirm all writers and execution processes have stopped.
5. Take a [cold backup](backup.md#create-a-backup) of the entire installation on every host, including hidden files and ownership information. Include SQLite and sidecars, media and DVR files, `.env`, object storage configuration, local Garage data, node secrets and Docker volumes including control and local node credentials. Copy external buckets separately at the same point. Protect the backups as credentials. The example data archive alone is incomplete.
6. Rehearse restoring the original version in isolation. Keep the original snapshot separate from later backups. Leave standalone nodes stopped until the upgraded control plane is ready.

### Historical root-owned servers

For a root-owned v26.4.1 installation without a runtime UID, also take a **full stopped server snapshot including Docker storage** before restarting anything. Allow space for another copy of the installation and local volumes. Restart the original full stack with its original images, without updaters, and verify health and zero reservations again. Keep other clients disconnected.

Run the commands below as root on each affected Linux host. Use the existing directory even if it predates `/opt/fluxomni`. Leave installation mode and configuration overrides unset. The installer stops services, saves a private local copy, transfers runtime data to the service account and replaces the preparation unit where configured. Record the printed backup path. Allow extra maintenance time for the installer to read and compare local media in both the backup and the live directory while services are stopped. This copy cannot replace the server snapshot.

See [cold migration from a root-owned server](capacity-upgrades.md#cold-migration-from-a-root-owned-v2641-server) for the ownership and recovery checks. Use the version pin below for this upgrade. If Garage is enabled, verify its configuration, credentials and object reads before migration. Resolve any failure on the old build first.

## Run the upgrade

On each host, use a private working directory outside the installation. Download the launcher there and inspect it before use. Stop on any error. Leave `COMPOSE_FILE`, `COMPOSE_PROFILES`, `FLUXOMNI_INSTALL_MODE`, `FLUXOMNI_SELFHOST_REF` and `FLUXOMNI_REPO_RAW` unset. Replace the example paths with the absolute paths of the **existing** installations. Confirm each contains the expected `.env` and `docker-compose.yml`.

```bash
curl -fsSL https://install.fluxomni.io -o install.sh
```

On the full-stack host only, run the drained upgrade. The installer checks the ledger and starts the new control plane before local execution. Keep routes disabled.

```bash
FLUXOMNI_DIR=/opt/fluxomni FLUXOMNI_VERSION=v26.4.2 \
  bash install.sh full --capacity-upgrade drained
```

Wait for installer success, successful sign-in with the existing account and a healthy control plane. Check startup logs for migration errors. On a historical root migration, look for `SQLite verified: schema 37 -> 38`. If any check fails, keep external nodes stopped.

On each **standalone node host**, use its own downloaded launcher and existing node directory. Confirm that this node drained before it stopped and the new control plane is ready. Then run the node upgrade.

```bash
FLUXOMNI_DIR=/opt/fluxomni-media-node FLUXOMNI_VERSION=v26.4.2 \
  bash install.sh media-node --capacity-upgrade node --confirm-control-plane-ready
```

## Check service before reopening access

1. In each installation directory check `docker compose images` and `docker compose ps`. Match every Fluxomni service to v26.4.2. In Fleet, verify each node's identity, registration, capabilities and preparation limits. Check service ownership and preparation after reboot on migrated servers.
2. Compare route IDs, owners, sources and output settings with your record. Outputs without a saved framing choice should keep **Original** (unchanged Program video). The **Portrait Fit** default for new Instagram and TikTok destinations does not apply retroactively. See [Routes](../user-guide/routes.md). An enabled output on a disabled route does not prove delivery. Check Library and DVR playback and read an existing object without relying on a warm cache.
   If a prepared playlist’s node has lost its cached copies, open [Playlist actions](../user-guide/routes.md#playlist-programming) and choose **Prepare again**. Wait for the playlist to be ready before resuming playback. As in 26.4.1, preparation recreates the cached copies and leaves the original Library files unchanged.

3. If you had active routes, get publisher and destination approval and re-enable one previously enabled route for a controlled test. Verify ingest, preview, reconnect and picture, framing and audio at each intended receiver. Confirm disabled outputs stay idle and Fleet counts match demand.
4. Re-enable only the remaining routes that were previously enabled. The installer does not restore their enabled state. Check receivers and logs before reconnecting clients. Keep automatic updates off.

## If an upgrade fails

Stop the rollout. Keep traffic blocked, stop candidate services and updaters on every host, and preserve logs, pending markers, the backup path and failed state separately. Do not clear reservations, delete volumes or remove `.migration-pending` to force a retry. See [failure and retry](capacity-upgrades.md#failure-and-retry).

To return to v26.4.1, [restore the cold backup](backup.md#restore-from-backup) in isolation with the original v26.4.1 images, settings, credentials, volumes and matching external storage. After ownership changes, restore the whole pre-upgrade server snapshot including the original preparation unit. Keep the failed cluster offline to avoid duplicate execution. A newer schema 38 backup cannot restore schema 37. Changes after the snapshot will be lost.

Check restored files and volume ownership against the snapshot before starting the original services. Verify schema 37, Admin login, node identities and media before reconnecting. The snapshot was taken after draining, so use your route record and repeat the receiver checks before restoring traffic.
