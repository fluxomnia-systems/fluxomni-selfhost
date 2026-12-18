# fleet-recovery

Release reference: v26.4.1

Scope: checkout docs; verify running installation version before applying changes; public schema pinned to release where listed

[Source hashes and content identity](manifest.json)

## Flow

- **Purpose** — Review node maintenance and recovery
- **Prerequisites** — Authorized operator access and a matching backup for restore.
- **Inspect** — Check node identity, assigned routes and whether it accepts new work.
- **Actions** — Use the applicable Fleet command after checking its preconditions.
- **Verify** — Query the same node again and compare its state with the intended change.
- **Recovery** — Recheck state before retrying. Preserve the capacity ledger and original backup.

Source: docs/src/api/workflows.md

## Fleet Commands

Fleet command mutations are special operator actions. Check the current node state before using them.

Public commands:

- `fleet.drainMediaNode(nodeId)`
- `fleet.enterMediaNodeMaintenance(nodeId)`
- `fleet.exitMediaNodeMaintenance(nodeId)`
- `fleet.removeMediaNode(nodeId)`

Always query `fleet.mediaNodes` before issuing a command. Check the target node, `state`, `operatorStateOverride`, `acceptsNewWork`, `assignedRouteCount`, and assigned route manifest delivery state.

After a command, query `fleet.mediaNodes` again and check the result:

- draining or maintenance nodes should stop accepting new work
- exiting maintenance should clear `operatorStateOverride`
- removing a node should remove it from `fleet.mediaNodes`

Do not repeat Fleet commands rapidly. Read Fleet state again and check that it still meets the command's preconditions before retrying.

Source: docs/src/getting-started/backup.md

## What to back up

Keep `data/state.db`, `.env` and cached playlist files in `data/videos/`. Include configured external data binds. SQLite may also create `state.db-wal` and `state.db-shm`; retain them beside the database for live filesystem snapshots.

Also save standalone `node-secrets/` and the full installation's `control-secrets` and `local-node-secrets` Docker volumes. The data archive below does not include Docker volumes; back them up separately before restart.

DVR recordings in `data/dvr/` are optional backup data. Generated `data/srs-http/` media can be recreated.

Source: docs/src/getting-started/backup.md

## Restore from backup

Restore matching database, files, configuration and images through a separately reviewed recovery procedure. Stop all predecessor execution and deployment automation before restoring. Preserve the original backup and current runtime data until recovery is verified.

Do not delete the capacity ledger, reset initialized state, or use the initial acknowledgement to discard reservations from a restored initialized database. Missing shutdown proof can keep ownership reserved and requires separate recovery work. The installer does not automate data rollback.
