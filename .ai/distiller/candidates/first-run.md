{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "latest stable launcher; installer default verified locally",
  "sources": {
    "docs/src/getting-started/first-stream.md": "4c2ce6852a65e0eceb729ac580db4d17b9fbdffca34f7aecb538dcec0b465be4",
    "docs/src/getting-started/quick-start.md": "47607cb28808c6d22c670271e9f8f440d0d87a363d3eba23cd214452c2463e87",
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "install.sh": "9186f276eb858e008d9d6dd9f6753910b61f18347b64154059ec3bfe3f911606",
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

Before installing, restrict access to the web UI and API to your own device. Use a private network or restrict the published ports at your cloud firewall. Keep public access blocked until you create the first Admin and verify sign-in.

```bash
curl -fsSL https://install.fluxomni.io | bash
```

For a new install, the launcher asks for a mode on a terminal. To skip the prompt, set `FLUXOMNI_INSTALL_MODE=server` or `FLUXOMNI_INSTALL_MODE=personal` on the Bash side of the pipe.

- **Server** — Run as root on Linux. Unattended root installs, including cloud-init, use this mode. The launcher creates a `fluxomni` system account without a login shell or home directory. It owns the new data directories under `/opt/fluxomni`. Root owns the Compose files and private configuration. The installer gives the account no sudo or Docker group access.
- **Personal** — Run as your regular user. Unattended installs by a regular user use this mode. Setup uses `~/fluxomni` and creates no account.

The edge installer runs all Compose services under the selected account’s numeric user and group. Docker and host setup still need elevated access. The optional Watchtower profile has access to the Docker socket and is off by default. The default release channel is `latest`.

For a full install, Docker runs a temporary root helper for each project volume. It has no network or Docker socket and mounts only that volume. It assigns empty root-owned volumes to the runtime user and refuses to take over populated volumes owned by another user. Docker removes the helper when it exits. Docker Desktop can prepare volumes inside its VM, but preparation limits require a supported Linux host.

Before switching to Edge or updating Edge, [take a cold backup](../getting-started/quick-start.md#edge-builds-change-the-database). For a root-owned v26.4.1 server, follow the [cold migration procedure](../getting-started/capacity-upgrades.md#cold-migration-from-a-root-owned-v2641-server).

The launcher saves the mode in `.install-mode`. Repeat the command as the same user. Existing installations without a marker keep their path and ownership. If you have multiple installations or use a custom path, set `FLUXOMNI_DIR`. Changing modes requires a separate migration.

The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

Source: docs/src/getting-started/first-stream.md

## Create the first operator account

If the [installer created the first Admin](../getting-started/quick-start.md#first-admin-on-supported-builds), sign in as `admin` with the password you supplied. Verify that a private browser window requires sign-in before opening access over HTTPS. For browser OIDC, use your configured issuer.

On Stable v26.4.1 and older builds with local sign-in, an **Open shell** gives anyone who can reach the UI Admin access. Keep the UI and API private. If you already see a sign-in screen, use your existing account. Otherwise:

1. Open **Settings → Users**. On a narrow Edge screen, tap **Menu**, open **Settings**, then tap the current section title (**Switch section**) and choose **Users**.
2. Enter a username, optional display name, and a strong password.
3. Select **Create user**.

The first saved user becomes an Admin and enables named-user sign-in. Save the credentials in your password manager. In a private browser window, check that opening `/routes` requires sign-in and that you can sign in as Admin. Only then allow other devices to connect over HTTPS. For details about accounts and roles, see [Settings](../user-guide/settings.md#users).
