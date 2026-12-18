# first-run

Release reference: v26.4.1

Scope: latest stable launcher; installer default verified locally

[Source hashes and content identity](manifest.json)

## Flow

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
