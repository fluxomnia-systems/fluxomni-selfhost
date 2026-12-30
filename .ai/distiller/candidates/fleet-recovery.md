{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/api/schema.graphql": "9bcf0577d1754ed412cd168b9a8c9c67f0559266517dc661b4efc4aa6a7bcff1",
    "docs/src/api/workflows.md": "5425f2f79d52f287f15de53aae5b39786991d927ba536b7978e08a0b5677371b",
    "docs/src/getting-started/backup.md": "2c7ac28ac5b0848d60142a903f0c646cfa300b595deb0b0c8fb9df9ee04cb442",
    "docs/src/getting-started/capacity-upgrades.md": "fc89d4e0c7a0aff5af965f2c435e2748634189c5172cd81754b1786e473bdbc0",
    "docs/src/release-manifest.json": "9cbcbfe95b81b440ec9f104961f1861eed400ddf87bced939973bb87fd655bce",
    "docs/src/user-guide/fleet.md": "9526bbd84ba52db52a6dbd1c0b903d6cfe7527515d7b8a209cc2c2bfcbd2a293",
    "scripts/generated-version-map.sh": "65c89d8839030d5471ec3669bab08cb2f468bc18864688cb143d332192754c7d"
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

Keep `data/state.db`, `.env`, the full `object-storage/` directory and any local originals in `data/videos/`. Garage uses `data/garage/` by default. Include both Garage data and configuration. The node playback cache can be rebuilt. Include configured external data binds. SQLite may also create `state.db-wal` and `state.db-shm`; retain them beside the database for live filesystem snapshots.

Also save standalone `node-secrets/` and the full installation's `control-secrets` and `local-node-secrets` Docker volumes. The data archive below does not include Docker volumes; back them up separately before restart.

DVR recordings in `data/dvr/` are optional backup data. The node regenerates `data/srs-http/` and `data/hls-ownership.json` together. The ownership record identifies the original directory by device and inode. Exclude both from archive backups.

Source: docs/src/getting-started/backup.md

## Restore from backup

For [Edge upgrades](../getting-started/quick-start.md#edge-builds-change-the-database), choose the backup by the build that wrote it. To recover v26.4.1, use a cold backup made on v26.4.1 before Edge first started. To recover a previous Edge build, use its own cold backup and saved image digests. The moving `edge` tag and schema number alone cannot identify that build. Rehearse recovery in isolation before relying on it.

Restore matching database, files, configuration and images through a separately reviewed recovery procedure. Stop all predecessor execution and deployment automation before restoring. Preserve the original backup and current runtime data until recovery is verified.

Do not delete the capacity ledger, reset initialized state, or use the initial acknowledgement to discard reservations from a restored initialized database. Missing shutdown proof can keep ownership reserved and requires separate recovery work. The installer does not automate data rollback.
