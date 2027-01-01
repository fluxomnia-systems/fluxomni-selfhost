{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "latest stable launcher; installer default verified locally",
  "sources": {
    "docs/src/getting-started/first-stream.md": "f815b895adb1c2200f139ee0e3e9c7944d667b63a48f9eb5f512ed8c79f028f2",
    "docs/src/getting-started/quick-start.md": "1c94db65c965cec4f2dec9b4193a021fd76eb3f96a5f3322d965d0cc7d39d1ea",
    "docs/src/release-manifest.json": "3b9c49c6b66ef831e93fa3dc516ee33f426fd8c2d8781f489fbc44e60dd194d3",
    "install.sh": "9186f276eb858e008d9d6dd9f6753910b61f18347b64154059ec3bfe3f911606",
    "scripts/generated-version-map.sh": "03ec8709adccee4c439d16cb88064b41976483a24bac22afda368876afbea543"
  },
  "topic": {
    "guide": {
      "Actions": "Use the launcher for a fresh full install. If the image supports offline setup and you use local sign-in, set the Admin password in the installer before services start. With browser OIDC, omit password options and use the issuer. On v26.4.1 and older local installs, follow the private first-login steps below.",
      "Inspect": "Check the installed version and whether the server already has an account or browser OIDC. Keep the UI and API private.",
      "Prerequisites": "Docker Compose 2.20 or newer and curl.",
      "Purpose": "Install a single-host stack",
      "Recovery": "Keep the database and pending markers. For missing or invalid password input, correct it and retry with the same installer and storage. For an existing installation, use the upgrade guide and keep existing credentials.",
      "Verify": "Open /routes in a private browser window and check that sign-in is required. If the installer created the account, sign in as `admin` with the password you supplied."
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
        "anchor": "On a new full install the current installer checks",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "anchor": "When supported, the installer asks twice",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "anchor": "For unattended setup on a supported build",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "anchor": "The installer refuses explicit password input",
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
    "version": "v26.4.2"
  },
  "version": "v26.4.2"
}

- **Purpose** — Install a single-host stack
- **Prerequisites** — Docker Compose 2.20 or newer and curl.
- **Inspect** — Check the installed version and whether the server already has an account or browser OIDC. Keep the UI and API private.
- **Actions** — Use the launcher for a fresh full install. If the image supports offline setup and you use local sign-in, set the Admin password in the installer before services start. With browser OIDC, omit password options and use the issuer. On v26.4.1 and older local installs, follow the private first-login steps below.
- **Verify** — Open /routes in a private browser window and check that sign-in is required. If the installer created the account, sign in as `admin` with the password you supplied.
- **Recovery** — Keep the database and pending markers. For missing or invalid password input, correct it and retry with the same installer and storage. For an existing installation, use the upgrade guide and keep existing credentials.

Source: docs/src/getting-started/quick-start.md

## Prerequisites

- **OS:** Linux or macOS with Docker. Windows works through WSL2 with Ubuntu.
- **Architecture:** x86_64 (x64) or ARM64 (AArch64).
- `curl`
- `root` or `sudo` access on Debian/Ubuntu if Docker is not already installed

If Docker is already installed, the installer uses it. Installer deployments require Docker Compose 2.20 or newer; manual installs need Docker Engine with Compose v2.

Source: docs/src/getting-started/quick-start.md

## One-line Install

Before installing, restrict access to the web UI and API to your own device. Use a private network or restrict the published ports at your cloud firewall. Keep public access blocked until you create the first Admin and verify sign-in.

```bash
curl -fsSL https://install.fluxomni.io | bash
```

For a new install, the launcher asks for a mode on a terminal. To skip the prompt, set `FLUXOMNI_INSTALL_MODE=server` or `FLUXOMNI_INSTALL_MODE=personal` on the Bash side of the pipe.

- **Server** — Run as root on Linux. Unattended root installs, including cloud-init, use this mode. The launcher creates a `fluxomni` system account without a login shell or home directory. It owns the new data directories under `/opt/fluxomni`. Root owns the Compose files and private configuration. The installer gives the account no sudo or Docker group access.
- **Personal** — Run as your regular user. Unattended installs by a regular user use this mode. Setup uses `~/fluxomni` and creates no account.

The v26.4.2 installer runs all Compose services under the selected account’s numeric user and group. Docker and host setup still need elevated access. The optional Watchtower profile has access to the Docker socket and is off by default. The default release channel is `latest`.

For a full install, Docker runs a temporary root helper for each project volume. It has no network or Docker socket and mounts only that volume. It assigns empty root-owned volumes to the runtime user and refuses to take over populated volumes owned by another user. Docker removes the helper when it exits. Docker Desktop can prepare volumes inside its VM, but preparation limits require a supported Linux host.

For an existing v26.4.1 installation, [follow the 26.4.2 upgrade guide](../getting-started/upgrade-26.4.2.md). Before switching to Edge or updating Edge, [take a cold backup](../getting-started/quick-start.md#edge-builds-change-the-database). For a root-owned v26.4.1 server, follow the [cold migration procedure](../getting-started/capacity-upgrades.md#cold-migration-from-a-root-owned-v2641-server).

The launcher saves the mode in `.install-mode`. Repeat the command as the same user. Existing installations without a marker keep their path and ownership. If you have multiple installations or use a custom path, set `FLUXOMNI_DIR`. Changing modes requires a separate migration.

The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

Source: docs/src/getting-started/quick-start.md

Version 26.4.1 and older builds use the [private first-login procedure](../getting-started/first-stream.md#create-the-first-operator-account). Keep access restricted. On a new full install the current installer checks the pulled control-plane image for offline password setup. If the installer cannot recognize the command list, it stops before startup.

Source: docs/src/getting-started/quick-start.md

When supported, the installer asks twice for a hidden password before starting services. Save it in your password manager and sign in as `admin`. Use a strong password of at least six characters and at most 4096 UTF-8 bytes. Control characters and all-whitespace passwords are invalid. A single final LF or CRLF in the input is optional.

Source: docs/src/getting-started/quick-start.md

For unattended setup on a supported build, download the launcher first. Supply a regular file owned by the installing user with mode `0600` outside the installation directory. Use an absolute path. Alternatively, run the secret manager and installer as the same user. Pipe the secret manager's output through a private pipe to the downloaded script with `--admin-password-stdin`. Never put the password in arguments, environment variables, logs or `.env`.

Source: docs/src/getting-started/quick-start.md

The installer refuses explicit password input on unsupported builds. If input is missing or invalid on a supported build, services stay stopped. Correct the input and rerun the same installer with the same storage. Keep the pending markers and database intact. If existing users or legacy credentials block setup, preserve the data and follow the [upgrade procedure](../getting-started/capacity-upgrades.md). An existing password Admin keeps its password. A repeat run does not verify a supplied password. For browser OIDC, keep the issuer configuration and omit password options. Core validates the configuration on startup.

Source: docs/src/getting-started/first-stream.md

## Create the first operator account

If the [installer created the first Admin](../getting-started/quick-start.md#first-admin-on-supported-builds), sign in as `admin` with the password you supplied. Verify that a private browser window requires sign-in before opening access over HTTPS. For browser OIDC, use your configured issuer.

On v26.4.1 and older builds with local sign-in, an **Open shell** gives anyone who can reach the UI Admin access. Keep the UI and API private. If you already see a sign-in screen, use your existing account. Otherwise:

1. Open **Settings → Users**. On a narrow screen, tap **Menu**, open **Settings**, then tap the current section title (**Switch section**) and choose **Users**.
2. Enter a username, optional display name, and a strong password.
3. Select **Create user**.

The first saved user becomes an Admin and enables named-user sign-in. Save the credentials in your password manager. In a private browser window, check that opening `/routes` requires sign-in and that you can sign in as Admin. Only then allow other devices to connect over HTTPS. For details about accounts and roles, see [Settings](../user-guide/settings.md#users).
