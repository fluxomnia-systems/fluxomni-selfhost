# first-run

Release reference: v26.4.1

Scope: latest stable launcher; installer default verified locally

[Source hashes and content identity](manifest.json)

## Flow

Source: docs/src/getting-started/quick-start.md

By default, Fluxomni installs to `~/fluxomni` and uses the newest stable release channel (`latest`).
The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

Source: docs/src/getting-started/quick-start.md

```bash
curl -fsSL https://install.fluxomni.io | bash
```
