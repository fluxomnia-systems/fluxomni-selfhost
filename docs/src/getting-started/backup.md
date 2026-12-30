# Backup & Restore

Back up runtime data and configuration, and preserve capacity ownership when stopping or moving an installation.

## What to back up

Keep `data/state.db`, `.env`, the full `object-storage/` directory and any local originals in `data/videos/`. Garage uses `data/garage/` by default. Include both Garage data and configuration. The node playback cache can be rebuilt. Include configured external data binds. SQLite may also create `state.db-wal` and `state.db-shm`; retain them beside the database for live filesystem snapshots.

Also save standalone `node-secrets/` and the full installation's `control-secrets` and `local-node-secrets` Docker volumes. The data archive below does not include Docker volumes; back them up separately before restart.

DVR recordings in `data/dvr/` are optional backup data. The node regenerates `data/srs-http/` and `data/hls-ownership.json` together. The ownership record identifies the original directory by device and inode. Exclude both from archive backups.

## Create a backup

For capacity-ledger builds, record enabled route IDs, disable all routes and wait for every node's committed, starting and retiring counts to reach zero while old reporters are alive. Follow [Capacity Ledger Upgrades](capacity-upgrades.md) before stopping execution.

Then stop the full-stack installation, retaining its containers for storage verification:

```bash
cd ~/fluxomni
docker compose --profile auto-update stop --timeout 30
umask 077
files=(data/ .env)
if [[ -d object-storage ]]; then files+=(object-storage/); fi
sudo tar --exclude=data/srs-http --exclude=data/hls-ownership.json --exclude='data/.restored-hls-*' -czf - "${files[@]}" > ~/fluxomni-backup-$(date +%Y%m%d-%H%M%S).tar.gz
```

Keep this archive private. It contains credentials. Back up any custom Garage data path separately while stopped. For external S3, snapshot or copy the private bucket separately at the same stopped boundary. The archive contains only its connection settings and keys in `object-storage/external.env`.

Restore files into an empty data directory with all services stopped. Keep the existing stopped Compose containers for the storage checks. Preserve file ownership and private permissions. Restore the matching bucket and keys. For older archives, exclude `data/srs-http` and `data/hls-ownership.json` during extraction. Never edit the ownership record to make it match a different directory.

If you already extracted both paths, the drained installer checks the default shared data directory after stopping execution. When the identity differs, it moves the cache and record to a private `data/.restored-hls-*` directory. Keep that copy until you verify playback. Custom mounts need manual review.

Restart the same tested build with the drained installer mode from the upgrade guide. Verify Fleet registration and a video range read with an empty node cache. Restore the recorded enabled routes and verify playback. Keep automatic updates stopped.

For a live SQLite backup, use SQLite's backup command instead of copying only `state.db`:

```bash
cd ~/fluxomni
sqlite3 data/state.db ".backup '$HOME/fluxomni-state-backup.db'"
cp .env ~/fluxomni-env-backup
```

A live backup can contain exposed reservations. It is evidence and backup data; restoring it does not release ownership or prove predecessor execution stopped.

## Restore from backup

For [Edge upgrades](quick-start.md#edge-builds-change-the-database), choose the backup by the build that wrote it. To recover v26.4.1, use a cold backup made on v26.4.1 before v26.4.2 or Edge first started. To recover a previous Edge build, use its own cold backup and saved image digests. The moving `edge` tag and schema number alone cannot identify that build. Rehearse recovery in isolation before relying on it.

Restore matching database, files, configuration and images through a separately reviewed recovery procedure. Stop all predecessor execution and deployment automation before restoring. Preserve the original backup and current runtime data until recovery is verified.

Do not delete the capacity ledger, reset initialized state, or use the initial acknowledgement to discard reservations from a restored initialized database. Missing shutdown proof can keep ownership reserved and requires separate recovery work. The installer does not automate data rollback.

## Migrate between hosts

Drain the source cluster while reporters are alive, take a stopped backup, and keep source execution stopped throughout migration. Transfer the matching data and configuration, preserve node identities deliberately, and update public hostnames and data directory paths before startup.

Changed storage roots or a different host require a separately reviewed manual procedure. Verify the initialized ledger, acknowledgement absence and Fleet registration before enabling the recorded routes. Never run source and destination against copied ownership concurrently.

## Preserve machine identities

Back up the full installation's `control-secrets` and `local-node-secrets` Docker volumes along with its database, files and configuration. Standalone nodes keep their credential, identity and trust files under `node-secrets/`. Protect these backups as secrets.

Restore the matching node credential and control-plane hash authority together. Enrollment cannot replace an existing node's credential. Do not delete identity files to force new enrollment or bypass reserved execution ownership.

## Rotate internal HTTP artifact access

`FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN` is separate from machine admission. A full installation creates it for internal HTTP artifact access; standalone enrollment does not copy it into the node's `.env`.

Coordinate changes through the capacity maintenance procedure and verify artifact access after current control sessions reconnect. Machine credential rotation and recovery after permanent credential loss require a separate reviewed procedure.
