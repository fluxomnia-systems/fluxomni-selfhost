# Capacity Ledger Upgrades

Use a maintenance window when moving to builds with durable route/output admission or restarting their media nodes.

These builds preserve capacity until the previous execution has proved it stopped. A container restart or a new heartbeat does not clear old ownership. Fleet **Drain node** prevents new placement but keeps existing execution; it does not release reservations.

`v26.4.2` is the stable release with the capacity ledger and Fleet enrollment. Upgrade the control plane, frontend, and every media node together, and use matching installer assets. The installer rejects older candidates, including `v26.3.2`, that cannot provide the admission API and initialization proof. Keep backups and record the enabled route IDs before maintenance.

## Choose the command

Use one mode. Do not run a plain `bash install.sh` on an existing install.

- First move from an older release, including v26.3.x: `bash install.sh full --capacity-upgrade initial --confirm-execution-stopped`
- A later upgrade, after this release has initialized the ledger, routes are disabled, and Fleet shows zero reservations: `bash install.sh full --capacity-upgrade drained`
- A standalone media node, only after the control-plane step succeeds: `bash install.sh media-node --capacity-upgrade node --confirm-control-plane-ready`

`initial` creates the ledger. It refuses a ledger that already exists. `drained` refuses a ledger that is missing, and it refuses enabled routes or remaining reservations. `--confirm-execution-stopped` means you stopped the old execution containers and updaters on other hosts. The installer cannot see those hosts.

Set `FLUXOMNI_DIR` when the install is not `~/fluxomni` or `~/fluxomni-media-node`. Set `FLUXOMNI_VERSION=v26.4.2` so the installer and images come from the same release.

`fluxomnictl upgrade` runs that downloaded installer through bash with the same arguments as the bash commands above. It does not replace backup, route drain, external execution stop, or this guide. Download `install.sh` yourself and pass that regular file with `--installer`. A missing path, a directory, or a symlink is refused. Name the version with `--version`, for example `v26.4.2`. Name the same mode and confirmation flag. `install.sh tools` installs fluxomnictl only for v26.4.0 or newer, so the first move from an older release stays the bash command. Once the tool is installed, the later calls are:

- `fluxomnictl upgrade --installer ./install.sh --version v26.4.2 --capacity-upgrade drained`
- `fluxomnictl upgrade --installer ./install.sh --version v26.4.2 --capacity-upgrade node --confirm-control-plane-ready`

Use `--dir` when the install is not `~/fluxomni` or `~/fluxomni-media-node`. Do not export a different `FLUXOMNI_DIR` or `FLUXOMNI_VERSION`. Do not give `FLUXOMNI_SELFHOST_REF` or `FLUXOMNI_REPO_RAW` a value. A value in either one selects installer assets separately from the version pin, so the command stops and does not run the installer. Export capability variables yourself when a node needs them. The command does not set those values.

After checking the inputs, `fluxomnictl upgrade` prints the plan and asks `Proceed with this upgrade?` on a terminal. Answer `y` or `yes` to proceed. Without a terminal, pass `--yes` to approve the plan. This does not supply the version, mode, or any required maintenance confirmation.

## Persisted media-node labels

Before replacing the control plane, the installer checks saved media-node labels without editing SQLite. If it reports a node ID and invalid label lengths, stop and correct the labels through a supported operator workflow on the old release. v26.4.2 cannot load those rows. A fingerprint belongs in the toolchain field, not in labels. Do not rewrite the database with the installer.

In 26.4.2, the control plane checks Fleet readiness through a private Unix socket inside its container. The installer also checks the HTTP sign-in status. Both open and password-protected installations use the same checks. No operator password is needed. Use matching installer assets and control-plane images that support `deployment-check`.

If the candidate does not become ready, the installer reports the candidate control-plane log tail. Do not restart the old image on state the candidate has already opened. Keep the saved backup and follow the recovery guidance below.

## The existing control-plane container

The upgrade reads the existing control-plane container. It uses that container's mounts to find the database and to prove this is the install being upgraded. It does not guess from the data folder alone, and it does not create a missing container.

The container may be stopped. It must still exist. In the install directory, this command must print one container ID:

```bash
cd ~/fluxomni
docker compose --profile auto-update ps --all --quiet control-plane
```

`docker compose ps --all` shows the same container with its state. One `control-plane` row is required.

If the command prints nothing, the container was removed. Do not delete `data/` or its volumes. This run has not replaced `docker-compose.yml`. Start the existing service again, then rerun the same upgrade command:

```bash
cd ~/fluxomni
docker compose up -d --no-deps control-plane
```

If that file was already replaced, restore the saved Compose file first. Do not start a new image on the old database by hand.

If the command prints more than one ID, do not delete volumes. Leave one `control-plane` container and remove only the extra stopped container. Then rerun the upgrade.

If the service is not named `control-plane`, this automated upgrade does not apply. Keep the data and use a separately reviewed manual recovery.

## First Capacity Upgrade

Stop every external execution container before initializing the control-plane ledger.

1. On every standalone node host, stop its updater and node, and verify they have stopped:

   ```bash
   cd ~/fluxomni-media-node
   docker compose stop --timeout 30 watchtower media-node
   docker compose ps --all
   ```

   Include custom execution containers and other installations on those hosts. Pause deployment automation. Keep them stopped until the upgraded control plane has passed verification.

2. On the full-stack host, download the current installer and select the tested build:

   ```bash
   curl -fsSL https://install.fluxomni.io -o install.sh
   FLUXOMNI_VERSION=v26.4.2 \
     bash install.sh full --capacity-upgrade initial --confirm-execution-stopped
   ```

   `--confirm-execution-stopped` asserts that every external predecessor execution container and updater is stopped. The installer controls its local node; it cannot inspect other hosts. For a custom directory, also provide `FLUXOMNI_DIR`.

3. The installer stops the local updater before downloading deployment assets or pulling images. It then stops local execution and controllers, starts the upgraded control plane alone with a temporary acknowledgement, checks its private deployment interface and HTTP sign-in status, stops it and verifies persisted ledger initialization. It recreates the control plane without that acknowledgement and verifies again before starting local media and the frontend. Watchtower stays stopped.

4. Update each already stopped standalone node only after the full-stack step succeeds:

   ```bash
   FLUXOMNI_VERSION=v26.4.2 \
     bash install.sh media-node --capacity-upgrade node --confirm-control-plane-ready
   ```

   Here `--confirm-control-plane-ready` asserts that the global initial shutdown boundary and control-plane verification succeeded. New starting reservations are expected; they have no predecessor execution. Check Fleet registration, source/playback health and **Preparation enforced** when isolation is configured.

Never place `FLUXOMNI_CAPACITY_UPGRADE_STOPPED` in `.env` or pass it as an installer environment variable. The installer owns its temporary Compose-only use. Initial mode refuses a ledger that is already initialized, even if empty.

## Later Planned Upgrades

Release existing reservations while the old reporters are still alive.

1. Record enabled route IDs. Disable affected routes in the route workspace. For a full-stack upgrade, disable all routes in the cluster.
2. Wait for every affected node's Fleet capacity counts to reach zero: committed, starting and retiring routes and outputs. Keep old nodes and the control plane running until shutdown proofs arrive. An offline node or pending retiring count is not a completed drain.
3. Upgrade the full-stack installation:

   ```bash
   FLUXOMNI_VERSION=v26.4.2 \
     bash install.sh full --capacity-upgrade drained
   ```

   The installer checks the persisted ledger, stops writers, checks disabled routes and zero reservations again, then stops execution. It uses no initialization acknowledgement. If demand appears before writers stop, it refuses to stop media and restarts only the old control plane so draining can continue.

4. Update standalone nodes using `--capacity-upgrade node --confirm-control-plane-ready`. For this path, the assertion means the remote control plane is ready and the affected node drained to zero reservations before it stopped.
5. Restore the recorded enabled routes and verify playback, outputs, Fleet counts and preparation enforcement. The installer does not automatically disable or restore routes.

Established installations require an explicit maintenance mode on installer reruns, including budget/configuration changes that recreate nodes. Fresh installs retain `bash install.sh full` or `media-node`.

## Incomplete First Installation

A failed first image pull or startup attempt before resource creation can be retried with the ordinary fresh command.

The installer retains a version/target-bound `.install-pending` marker until complete readiness. Retry requires local default Compose, no project containers and absent or empty rendered runtime databases without WAL/SHM sidecars. The helper preserves every file. The marker alone never authorizes an ownership reset.

If any container was created or runtime data exists, use explicit maintenance where the ledger is available, or a separately reviewed manual recovery for a startup failure before ledger creation. Never erase data or remove containers to force classification as fresh. Successful explicit maintenance also clears the marker.

## Failure and Retry

Keep runtime data and diagnose the candidate before restarting execution.

Before initialization is verified, failure leaves media and automatic updates stopped and stops the temporary acknowledged control plane. If Docker cannot confirm that stop, stop it manually before retry. The installer retains the selected configuration and database; it does not restore predecessor state after a candidate may have written SQLite. Read candidate logs locally and correct image/configuration problems.

If the persisted ledger is still uninitialized, repeat initial mode after verifying external containers remain stopped. If initialization completed, use the initialized procedure instead: recreate only the selected control plane without the acknowledgement, keeping media and automatic updates stopped:

```bash
cd ~/fluxomni
docker compose up -d --no-deps --force-recreate control-plane
```

Verify its admission API, disable routes and wait for reservations to clear. Never erase the ledger or reuse the acknowledgement to release exposed ownership. Missing shutdown proof can retain reservations indefinitely and needs separate recovery work.

Failure during the final node/readiness checks may leave verified candidate services running. Inspect them and continue the drain/diagnostic procedure; do not automatically roll back their database or start predecessor images.

## Supported Storage and Automation

The automated full-stack flow requires local Docker, Python 3, one identifiable local SQLite bind, and the default Compose bundle with optional `docker-compose.override.yml` customization.

The helper reads SQLite with WAL participation and checks rendered storage against the actual control-plane container. Changed storage roots, custom commands/entrypoints, overlapping mounts, named volumes, symlink paths, remote Docker and active Compose profiles require a separately reviewed manual procedure. The helper never modifies SQLite directly.

Keep the `auto-update` profile disabled for capacity-ledger builds. Uncoordinated Watchtower updates cannot perform the required drain and cluster shutdown sequence. Manual/custom rollouts must implement the same boundaries and verify the active control plane has no acknowledgement before starting nodes.

## Cold migration from a root-owned v26.4.1 server

Use a maintenance window. Keep users and publishers disconnected until verification finishes. Disable routes, drain execution, check for zero reservations and stop external updaters. Take a full server snapshot with the stack stopped, including Docker storage. Keep an independent backup of external storage. Start the old stack again and confirm it is healthy and still drained.

**Before starting v26.4.2**, keep the stopped v26.4.1 snapshot and matching images. The control plane [migrates schema 37 to 38 one way](quick-start.md#edge-builds-change-the-database). The installer’s local migration copy alone cannot replace the full snapshot. A later v26.4.2 backup cannot restore v26.4.1.

Use the new launcher and matching v26.4.2 assets. As root, keep the same directory and saved settings. For the default full install run:

```bash
FLUXOMNI_VERSION=v26.4.2 bash install.sh full --capacity-upgrade drained
```

For a standalone node use the node command above after upgrading the control plane. Leave mode and configuration overrides unset. Custom storage paths, shared volumes and unknown owners need manual migration.

Allow space for a second copy of the install and local volumes. The installer stops the stack and prints a private backup path beside the installation. Keep this directory private. It contains credentials. The complete marker records the original path. The installer keeps this path, moves data ownership to the service account and replaces the preparation boot unit.

The control plane upgrades SQLite at startup. Check the reported schema versions, sign in with the old password, verify routes, media, object access and preparation limits, then reconnect clients.

If migration stops, keep the error and the backup path from .migration-pending. Before ownership changes, check the old configuration and restart the old stack if needed. After changes, stop the stack and restore the whole pre-upgrade server snapshot in isolation. Verify the old database, credentials, Docker volumes and preparation unit together before reconnecting. Never start the older image against an upgraded database or delete volumes. Keep the failed state separately for recovery of any newer writes.
