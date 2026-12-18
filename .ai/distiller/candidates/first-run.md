{
  "generator": "0a6d42e8bb1ecf30191f11aa954e2035a8d8093ca3344ae21182e349ef897b51",
  "scope": "latest stable launcher; installer default verified locally",
  "sources": {
    "docs/src/getting-started/first-stream.md": "0e59d3b7e850f3d60ce4a26fd0fd1a6c3a8336c089a2b7135ddc2c88cccbefa6",
    "docs/src/getting-started/quick-start.md": "ce510d66e450b5255aa109bf7df1fb29e5767b269c7ba132e66e2ef71c254d8e",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "install.sh": "edebafac5462de0f0809b8012c1a9c58048ca353352986bd72e7ec5f38092ce7",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "guide": {
      "Actions": "Use the launcher for a new install. Create the first named user in Settings.",
      "Inspect": "Check the host and whether an installation already exists.",
      "Prerequisites": "Docker Compose 2.20 or newer and curl.",
      "Purpose": "Install a single-host stack",
      "Recovery": "If startup fails, use Diagnostics before rerunning the installer.",
      "Verify": "Sign in as the first Admin and open Routes."
    },
    "scope": "latest stable launcher; installer default verified locally",
    "sections": [
      {
        "heading": "## Prerequisites",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "heading": "## One-line Install",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "heading": "## Create the first operator account",
        "source": "docs/src/getting-started/first-stream.md"
      }
    ],
    "sources": [
      "docs/src/getting-started/quick-start.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh",
      "install.sh",
      "docs/src/getting-started/first-stream.md"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

- **Purpose** — Install a single-host stack
- **Prerequisites** — Docker Compose 2.20 or newer and curl.
- **Inspect** — Check the host and whether an installation already exists.
- **Actions** — Use the launcher for a new install. Create the first named user in Settings.
- **Verify** — Sign in as the first Admin and open Routes.
- **Recovery** — If startup fails, use Diagnostics before rerunning the installer.

Source: docs/src/getting-started/quick-start.md

## Prerequisites

- **OS:** Linux or macOS with Docker. Windows works through WSL2 with Ubuntu.
- **Architecture:** x86_64 (x64) or ARM64 (AArch64).
- `curl`
- `root` or `sudo` access on Debian/Ubuntu if Docker is not already installed

If Docker is already installed, the installer uses it. Installer deployments require Docker Compose 2.20 or newer; manual installs need Docker Engine with Compose v2.

Source: docs/src/getting-started/quick-start.md

## One-line Install

```bash
curl -fsSL https://install.fluxomni.io | bash
```

By default, Fluxomni installs to `~/fluxomni` and uses the newest stable release channel (`latest`).
The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

Source: docs/src/getting-started/first-stream.md

## Create the first operator account

A new installation can initially open as an **Open shell**. Create a named account before using the instance for production:

1. In the sidebar, open **Settings**, then **Users**.
2. Enter a username, optional display name, and a strong password.
3. Select **Create user**.

The first saved user becomes an Admin and enables named-user sign-in. Keep the credentials in your password manager. For details about accounts and roles, see [Settings](../user-guide/settings.md#users).
