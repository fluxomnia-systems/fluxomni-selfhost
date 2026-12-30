{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "6979d8eb1f3a8c907393d0815b8312418f63b3d58655a058afafd0bc81b854c8",
    "docs/src/api/workflows.md": "6f5f61ed0cff1b64db33ae6d8b99dfa26aad90030baa113f1759fdc549b25c67",
    "docs/src/getting-started/backup.md": "6d7bbc27236003b0c795fdaf8d1ec0466c99da9ffa3dd16359714599e0cc519c",
    "docs/src/getting-started/capacity-upgrades.md": "4802fd3426ea314012fa1669d6a3d85f7a43308e994c2c196b2f095c9104bf9f",
    "docs/src/release-manifest.json": "3995ae88395b27f2e2c94933d80e75f3a6a50f88f9f78eefe8d3d2b57517129e",
    "docs/src/user-guide/fleet.md": "9526bbd84ba52db52a6dbd1c0b903d6cfe7527515d7b8a209cc2c2bfcbd2a293",
    "scripts/generated-version-map.sh": "4aafa11e49d5e32405b7e452d8a78e571d23a008ab140fb2fe64dd4a79f623da"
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
    "version": "v26.4.2"
  },
  "version": "v26.4.2"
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

Keep `data/state.db`, `.env`, the full `object-storage/` directory and any local originals in `data/videos/`. Garage uses `data/garage/` by default. Include both Garage data and configuration. The node playback cache can be rebuilt. Include configured external data binds. SQLite may also create `state.db-wal` and `state.db-shm`; retain them beside the database for live filesystem snapshots.

Also save standalone `node-secrets/` and the full installation's `control-secrets` and `local-node-secrets` Docker volumes. The data archive below does not include Docker volumes; back them up separately before restart.

DVR recordings in `data/dvr/` are optional backup data. The node regenerates `data/srs-http/` and `data/hls-ownership.json` together. The ownership record identifies the original directory by device and inode. Exclude both from archive backups.

Source: docs/src/getting-started/backup.md

## Restore from backup

For [Edge upgrades](../getting-started/quick-start.md#edge-builds-change-the-database), choose the backup by the build that wrote it. To recover v26.4.1, use a cold backup made on v26.4.1 before v26.4.2 or Edge first started. To recover a previous Edge build, use its own cold backup and saved image digests. The moving `edge` tag and schema number alone cannot identify that build. Rehearse recovery in isolation before relying on it.

Restore matching database, files, configuration and images through a separately reviewed recovery procedure. Stop all predecessor execution and deployment automation before restoring. Preserve the original backup and current runtime data until recovery is verified.

Do not delete the capacity ledger, reset initialized state, or use the initial acknowledgement to discard reservations from a restored initialized database. Missing shutdown proof can keep ownership reserved and requires separate recovery work. The installer does not automate data rollback.
