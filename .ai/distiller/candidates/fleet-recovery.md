{
  "generator": "0a6d42e8bb1ecf30191f11aa954e2035a8d8093ca3344ae21182e349ef897b51",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "9bcf0577d1754ed412cd168b9a8c9c67f0559266517dc661b4efc4aa6a7bcff1",
    "docs/src/api/workflows.md": "240f93812be36c42b8e2f9fdee18d33af146c60f85315ae452ce6c5de6a70f2e",
    "docs/src/getting-started/backup.md": "298b8ea9778deb5cc9dd3d3420792b401fddd36cae827ce28e0bd19112cf398b",
    "docs/src/getting-started/capacity-upgrades.md": "66524d10a30e539659fe7f218204336e9f2c1e3c00382f596adfb27371a0c347",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "docs/src/user-guide/fleet.md": "986950def614f7f1cbe36d51b8813bf2e7bb1f291e792019a2663f5a77d04f2b",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "contractFields": [
      "drainMediaNode",
      "enterMediaNodeMaintenance",
      "exitMediaNodeMaintenance",
      "removeMediaNode"
    ],
    "guide": {
      "Actions": "Use the applicable Fleet command after checking its preconditions.",
      "Inspect": "Check node identity, assigned routes and whether it accepts new work.",
      "Prerequisites": "Authorized operator access and a matching backup for restore.",
      "Purpose": "Review node maintenance and recovery",
      "Recovery": "Recheck state before retrying. Preserve the capacity ledger and original backup.",
      "Verify": "Query the same node again and compare its state with the intended change."
    },
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "## Fleet Commands",
        "source": "docs/src/api/workflows.md"
      },
      {
        "heading": "## What to back up",
        "source": "docs/src/getting-started/backup.md"
      },
      {
        "heading": "## Restore from backup",
        "source": "docs/src/getting-started/backup.md"
      }
    ],
    "sources": [
      "docs/src/user-guide/fleet.md",
      "docs/src/getting-started/capacity-upgrades.md",
      "docs/src/getting-started/backup.md",
      "docs/src/api/workflows.md",
      "docs/src/api/schema.graphql",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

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
