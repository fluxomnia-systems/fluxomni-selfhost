{
  "generator": "e14b4fa1d3c442a307e8aa855f4b07984e5d665a61d82869ee2f630637355895",
  "scope": "latest stable launcher; installer default verified locally",
  "sources": {
    "docs/src/getting-started/quick-start.md": "ce510d66e450b5255aa109bf7df1fb29e5767b269c7ba132e66e2ef71c254d8e",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "install.sh": "edebafac5462de0f0809b8012c1a9c58048ca353352986bd72e7ec5f38092ce7",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "extracts": [
      "By default,",
      "curl -fsSL https://install.fluxomni.io | bash"
    ],
    "scope": "latest stable launcher; installer default verified locally",
    "sources": [
      "docs/src/getting-started/quick-start.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh",
      "install.sh"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

Source: docs/src/getting-started/quick-start.md

By default, Fluxomni installs to `~/fluxomni` and uses the newest stable release channel (`latest`).
The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

Source: docs/src/getting-started/quick-start.md

```bash
curl -fsSL https://install.fluxomni.io | bash
```
