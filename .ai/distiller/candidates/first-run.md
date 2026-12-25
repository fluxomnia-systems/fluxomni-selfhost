{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "latest stable launcher; installer default verified locally",
  "sources": {
    "docs/src/getting-started/first-stream.md": "17a2ce739368f8bd3844dad3bcde3dd6fc910e7fe386a378b6f2fdcb55ef9e9a",
    "docs/src/getting-started/quick-start.md": "3cc01673dd788c68ce1b4a32ad83f7dd3acedd68cda1b0099e807750448b52ea",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "install.sh": "36149030e0356917d98146df12311e12770b846bbb14c7e2d0bcf203ac0405e1",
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

For a root-owned v26.4.1 server, follow the cold migration steps in Capacity Ledger Upgrades. Take a server snapshot before starting.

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
