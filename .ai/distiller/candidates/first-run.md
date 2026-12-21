{
  "generator": "0a6d42e8bb1ecf30191f11aa954e2035a8d8093ca3344ae21182e349ef897b51",
  "scope": "latest stable launcher; installer default verified locally",
  "sources": {
    "docs/src/getting-started/first-stream.md": "0e59d3b7e850f3d60ce4a26fd0fd1a6c3a8336c089a2b7135ddc2c88cccbefa6",
    "docs/src/getting-started/quick-start.md": "e6337e36b5fb38053ffcb546946e74cc937082a35d623c1ad326660994fddd8b",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "install.sh": "bc9bfdadb1691371751e7eba12f44d5d84a814f4e6609f4cf5f2f5c20d648766",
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

For a new install, the launcher asks for a mode on a terminal. To skip the prompt, set `FLUXOMNI_INSTALL_MODE=server` or `FLUXOMNI_INSTALL_MODE=personal` on the Bash side of the pipe.

- **Server** — Run as root on Linux. Unattended root installs, including cloud-init, use this mode. The launcher creates a `fluxomni` system account without a login shell or home directory. It owns the new data directories under `/opt/fluxomni`. Root owns the Compose files and private configuration. The installer gives the account no sudo or Docker group access.
- **Personal** — Run as your regular user. Unattended installs by a regular user use this mode. Setup uses `~/fluxomni` and creates no account.

The edge installer runs all Compose services under the selected account’s numeric user and group. Docker and host setup still need elevated access. The optional Watchtower profile has access to the Docker socket and is off by default. The default release channel is `latest`.

For a full install, Docker runs a temporary root helper for each project volume. It has no network or Docker socket and mounts only that volume. It assigns empty root-owned volumes to the runtime user and refuses to take over populated volumes owned by another user. Docker removes the helper when it exits. Docker Desktop can prepare volumes inside its VM, but preparation limits require a supported Linux host.

Keep existing root-owned installations on their current version until their data, credentials and preparation settings have been migrated.

The launcher saves the mode in `.install-mode`. Repeat the command as the same user. Existing installations without a marker keep their path and ownership. If you have multiple installations or use a custom path, set `FLUXOMNI_DIR`. Changing modes requires a separate migration.

The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

Source: docs/src/getting-started/first-stream.md

## Create the first operator account

A new installation can initially open as an **Open shell**. Create a named account before using the instance for production:

1. In the sidebar, open **Settings**, then **Users**.
2. Enter a username, optional display name, and a strong password.
3. Select **Create user**.

The first saved user becomes an Admin and enables named-user sign-in. Keep the credentials in your password manager. For details about accounts and roles, see [Settings](../user-guide/settings.md#users).
