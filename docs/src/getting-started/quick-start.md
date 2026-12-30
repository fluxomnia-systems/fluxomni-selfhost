# Quick Start

Install Fluxomni on your server, then create a route and send a stream to your destinations. This guide covers installation. Continue with [First Stream](first-stream.md) to publish and check playback.

## Prerequisites

- **OS:** Linux or macOS with Docker. Windows works through WSL2 with Ubuntu.
- **Architecture:** x86_64 (x64) or ARM64 (AArch64).
- `curl`
- `root` or `sudo` access on Debian/Ubuntu if Docker is not already installed

If Docker is already installed, the installer uses it. Installer deployments require Docker Compose 2.20 or newer; manual installs need Docker Engine with Compose v2.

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

Before switching to Edge or updating Edge, [take a cold backup](#edge-builds-change-the-database). For a root-owned v26.4.1 server, follow the [cold migration procedure](capacity-upgrades.md#cold-migration-from-a-root-owned-v2641-server).

The launcher saves the mode in `.install-mode`. Repeat the command as the same user. Existing installations without a marker keep their path and ownership. If you have multiple installations or use a custom path, set `FLUXOMNI_DIR`. Changing modes requires a separate migration.

The installer creates one Docker Compose stack and stores data in `./data`.
The web UI is included in the default install. The public launcher selects the stable release's matching installer and Compose assets, including its file-limit repair. Existing installs keep their saved version unless you set `FLUXOMNI_VERSION` explicitly. A saved `latest` continues following stable.

## First Admin on supported builds

Stable v26.4.1 and older builds use the [private first-login procedure](first-stream.md#create-the-first-operator-account). Keep access restricted. Edge changes over time. On a new full install the current installer checks the pulled control-plane image for offline password setup. If the installer cannot recognize the command list, it stops before startup.

When supported, the installer asks twice for a hidden password before starting services. Save it in your password manager and sign in as `admin`. Use a strong password of at least six characters and at most 4096 UTF-8 bytes. Control characters and all-whitespace passwords are invalid. A single final LF or CRLF in the input is optional.

For unattended setup on a supported build, download the launcher first. Supply a regular file owned by the installing user with mode `0600` outside the installation directory. Use an absolute path. Alternatively, run the secret manager and installer as the same user. Pipe the secret manager's output through a private pipe to the downloaded script with `--admin-password-stdin`. Never put the password in arguments, environment variables, logs or `.env`.

```bash
curl -fsSL https://install.fluxomni.io -o install.sh
FLUXOMNI_VERSION=edge bash install.sh full --admin-password-file /run/secrets/fluxomni-admin
```

The installer refuses explicit password input on unsupported builds. If input is missing or invalid on a supported build, services stay stopped. Correct the input and rerun the same installer with the same storage. Keep the pending markers and database intact. If existing users or legacy credentials block setup, preserve the data and follow the [upgrade procedure](capacity-upgrades.md). An existing password Admin keeps its password. A repeat run does not verify a supplied password. For browser OIDC, keep the issuer configuration and omit password options. Core validates the configuration on startup.

## Install with Custom Values

Run this command as root for the newest main-branch build in `/opt/fluxomni`. A custom server path must be empty on first install. Use a root-owned path without symlinks or group or public write access.

```bash
curl -fsSL https://install.fluxomni.io | \
FLUXOMNI_INSTALL_MODE=server \
FLUXOMNI_VERSION=edge \
  bash
```

To pin a stable release, set `FLUXOMNI_VERSION=v26.4.1` or another public `vYY.Q.N` tag. The versioned URL `https://install.fluxomni.io/v26.4.1` also pins that release. The historical Core versions v26.1.0, v26.2.0–v26.2.4 and v26.3.1 have no published Self-Host installers. To recover those installations, use the original saved images and matching cold backup. The `v26.3.2` pin still selects that release's corrected installer bundle.

Use `FLUXOMNI_SELFHOST_REF` only when the config files must come from a different ref.

## Attach Another Media Node

Use the procedure for the same release as your control plane. The `media-node` install target remains supported by the public command.

### Stable v26.4.1

Fleet enrollment is the current way to add a media node. Use `v26.4.1` for the control plane and every node, and select `v26.4.1` in the Fleet join command. Existing v26.3.2 shared-token credentials are not imported. Use the [replacement procedure](capacity-upgrades.md) when moving an existing node.

The launcher selects the stable installer and assets together. For a pin, set `FLUXOMNI_VERSION=v26.4.1` on the `bash` side of the pipe, matching the control plane. Repeating that command uses the saved release and the same release's update behavior. `v26.3.2` remains a historical pin with HTTP control, a shared token, and its corrected installer bundle.

### Open the control port

A new node opens a TLS connection to the control plane on TCP port 50052. By default this port listens on localhost only, so nodes on other machines cannot connect. Open it before you create a join command.

On the control-plane host, stop all routes and run:

```bash
curl -fsSL https://install.fluxomni.io | bash -s -- full --external-nodes on
```

- For a new install, the same option opens the port from the start. Set `FLUXOMNI_PUBLIC_HOST` to the address the nodes will use, because the installer creates the control certificate for that address.
- An existing install keeps its version and data. The command restarts only the control plane. It refuses to continue while routes are active.
- The command also stops when the control certificate does not cover `FLUXOMNI_PUBLIC_HOST`. See [Changing the control certificate host](quick-start.md#changing-the-control-certificate-host).
- `--external-nodes off` closes the port again. Remote nodes then lose their connection.

Allow TCP port 50052 in the host firewall and in the cloud firewall. Allow only the addresses of your nodes when you know them. Docker can bypass `ufw` rules for published ports, so prefer the cloud firewall.

Check the port from the machine that will run the node:

```bash
openssl s_client -connect control.example.com:50052 </dev/null 2>/dev/null | grep -c 'BEGIN CERTIFICATE'
```

`1` means the port answers with a certificate. `0` means a firewall or the localhost setting blocks it. On the control-plane host, `fluxomnictl doctor` from the CLI release after v0.1.0 also shows whether the port is open for other machines.

To keep the port off the public internet, use [private access](private-access.md) instead of this option.

### Fleet enrollment

Open Fleet → Add Node as an Admin and choose the node ID and name. You can open
Fleet over HTTP, but the remote installer needs HTTPS to redeem the join code.
If the form prefills an HTTP address, **Generate join command** stays disabled.
In **Enrollment URL**, enter the control plane's trusted HTTPS address with
`/api/node-enrollment/redeem`, for example
`https://control.example.com/api/node-enrollment/redeem`. Use an address the new
node can reach.

The control-plane RPC address is separate. The node uses it for its TLS
connection after enrollment. Select **Generate join command**, then copy the
command and run it on the remote node host.

The command contains a fifteen-minute, single-use enrollment code. The installer creates and saves a machine credential before redeeming the code over verified HTTPS. The control plane stores its hash; the machine secret never passes through the browser.

The enrollment HTTPS origin and outbound control endpoint must be reachable from the node. Their certificates must match their hostnames. Fleet includes the control listener certificate as a pin. Advanced settings can use a stable issuing CA instead. Update the saved trust file when a pinned certificate is renewed. Use the separate enrollment HTTPS CA field for a private HTTPS origin.

From 26.4.2, the node installer checks the control port before it uses the code. If the port is blocked, open it and run the same command again within the fifteen minutes.

A VPN, public node address and inbound node control port are optional. Leave the public host and HTTP relay host empty for a private node with no published ports. Configure media hosts only when publishers, viewers or HTTP relays need them. See [Private Media Nodes](private-nodes.md) for what works without them.

Fleet distinguishes a consumed code from a connected node. After redemption, the existing outbound TLS handshake completes registration. Codes can be cancelled in Add Node, and expired codes can be replaced before successful enrollment.

The installer keeps credentials in owner-only `node-secrets/` under `~/fluxomni-media-node` (personal) or `/opt/fluxomni-media-node` (server). Repeating an interrupted installation reuses the saved secret. For a node that already started, follow [Capacity Ledger Upgrades](capacity-upgrades.md) before recreating it; maintenance reruns do not repeat enrollment.

If redemption loses its response, the installer keeps the same credential and confirms it through the outbound control connection. Rerun the original command after an interrupted install. Never delete `node-secrets/` to retry.

## Access the Operator UI

After Fluxomni starts, open the UI locally or over a private connection. [Create and verify the first Admin](first-stream.md#create-the-first-operator-account) before allowing network access.
Current releases use these main pages:

- `/routes` for the route list
- `/routes/:id` for an individual route workspace
- `/fleet` for server health

## Manual Install

**The command block below is for a fresh v26.4.1 installation only.** Keep the UI and API private. Do not run it in an existing directory or change its pins to try a newer build. For a fresh installation on a build with offline Admin setup, use the [installer](#one-line-install) and follow [First Admin on supported builds](#first-admin-on-supported-builds). For an upgrade, follow [Capacity Ledger Upgrades](capacity-upgrades.md).

Before starting a newer Compose bundle manually, verify all of the following in isolation:

- Match the installer assets, control plane, frontend and every media node. Use the same non-root runtime UID and GID for setup and services. Check that the mounted data directory, SQLite database and media directories are writable by that identity. Protect the configuration and secrets.
- Prepare the project's private volumes, including `control-secrets` and `local-node-secrets`, for the runtime identity before initializing credentials. Stop if storage is shared, populated with an unexpected owner or points at a different installation. Never delete volumes or recursively change ownership to force startup.
- Before a non-loopback HTTP listener starts, use a password Admin or configured browser OIDC. For fresh local sign-in, bootstrap offline against the same database with all writers stopped. Supply the password through a private pipe or protected file. Keep it out of chat, command arguments, environment variables and logs. With browser OIDC, omit password options and verify issuer sign-in. A public host setting or loopback RPC port does not restrict the HTTP listener.

These are prerequisites. Until you have rehearsed the complete procedure for the selected build, use the installer.

```bash
ASSET_REF=v26.4.1 # v26.4.1 self-host assets.
mkdir -p ~/fluxomni
cd ~/fluxomni
curl -fsSL "https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost/${ASSET_REF}/docker-compose.yml" -o docker-compose.yml
curl -fsSL "https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost/${ASSET_REF}/.env.example" -o .env.example
AUTH_TOKEN="$(openssl rand -hex 24)"
IMAGE_TAG=v26.4.1
if [ "${IMAGE_TAG}" = "main" ]; then
  IMAGE_TAG="edge"
elif [[ "${IMAGE_TAG#v}" =~ ^[0-9]{2}\.[1-4]\.[0-9]+$ ]]; then
  VERSION_MAP="$(mktemp)"
  curl -fsSL "https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost/${ASSET_REF}/scripts/generated-version-map.sh" -o "${VERSION_MAP}"
  . "${VERSION_MAP}"
  RESOLVED_IMAGE_TAG="$(generated_public_release_alias "${IMAGE_TAG}" 2>/dev/null || true)"
  rm -f "${VERSION_MAP}"
  if [ -n "${RESOLVED_IMAGE_TAG}" ]; then
    IMAGE_TAG="${RESOLVED_IMAGE_TAG}"
  fi
fi
cat > .env <<ENVVARS
FLUXOMNI_VERSION=${IMAGE_TAG}
FLUXOMNI_PUBLIC_HOST=127.0.0.1
FLUXOMNI_MEDIA_NODE_PUBLIC_HOST=127.0.0.1
FLUXOMNI_FRONTEND_IMAGE=ghcr.io/fluxomnia-systems/fluxomni-frontend
FLUXOMNI_CONTROL_PLANE_IMAGE=ghcr.io/fluxomnia-systems/fluxomni-control-plane
FLUXOMNI_MEDIA_NODE_IMAGE=ghcr.io/fluxomnia-systems/fluxomni-media-node
FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=${AUTH_TOKEN}
FLUXOMNI_FRONTEND_HTTP_PORT=80
FLUXOMNI_CONTROL_PLANE_RPC_PORT=127.0.0.1:50052
FLUXOMNI_MEDIA_NODE_RTMP_PORT=1935
FLUXOMNI_MEDIA_NODE_HLS_PORT=8000
FLUXOMNI_MEDIA_NODE_SRT_PORT=10080
FLUXOMNI_CONTROL_PLANE_DATA_DIR=./data
FLUXOMNI_MEDIA_NODE_DATA_DIR=./data
ENVVARS
mkdir -p data/videos data/dvr data/srs-http
touch data/state.db
docker compose up -d
```

For this v26.4.1 example, open `/routes` over a private connection and [create and verify the first Admin](first-stream.md#create-the-first-operator-account) before allowing access over HTTPS.

## Auto-Updates

Keep automatic updates disabled for capacity-ledger builds. Watchtower cannot coordinate the cluster drain and shutdown proofs required before container recreation. For existing installations, use [Capacity Ledger Upgrades](capacity-upgrades.md).

To stop an updater enabled by an earlier deployment:

```bash
docker compose --profile auto-update stop watchtower
```

## Edge builds change the database

On first startup, the Edge control plane migrates the v26.4.1 database from schema 37 to 38. This is a **one-way upgrade**. Edge can also update earlier schema 38 databases. Never point an older build at migrated data, even if the schema number matches.

1. Before switching to Edge or updating Edge, stop automatic updates. Record enabled routes, disable them and wait for zero reservations in Fleet while the old nodes are running.
2. Record the current image digests and keep the matching images and installer assets. Stop the stack and take a [cold backup](backup.md#create-a-backup), including credentials, volumes and external storage. Keep your original v26.4.1 backup separate.
3. Follow [Capacity Ledger Upgrades](capacity-upgrades.md) for your installation. A root-owned v26.4.1 server needs the [full server snapshot and restart checks](capacity-upgrades.md#cold-migration-from-a-root-owned-v2641-server).

To return to v26.4.1, [restore a backup taken while still on v26.4.1](backup.md#restore-from-backup) with its matching images. A backup from an earlier Edge build is for that build only. Restoring loses changes made after the backup.

## Legacy shared-token nodes

Legacy shared-token nodes require replacement enrollment; the installer does not import shared tokens or retain the old HTTP control protocol.

Drain legacy routes and prove predecessor execution stopped through [Capacity Ledger Upgrades](capacity-upgrades.md). Preserve the existing data, ownership ledger and configuration. With the current control plane running, create a fresh node ID in Fleet and run its join command with `FLUXOMNI_DIR` set to a new installation directory. Verify the new node before enabling routes. The in-place node upgrade command applies to installations that already have `node-secrets/`.

## Changing the control certificate host

An existing certificate must cover the advertised control host. Bootstrap rejects a missing name while preserving the existing certificate and key.

Through the capacity maintenance procedure, stop execution, preserve the old certificate and key, install the replacement covering the control host and update every node trust file. Restart and verify Fleet before enabling routes. A stable issuing CA avoids replacing the trust anchor at each certificate renewal.

Bootstrap also requires an explicit trust transition for expiring or incomplete certificate/key pairs. It preserves existing files and node trust instead of silently creating a new pin.

## Rotate or recover a node credential

Open the node in Fleet and expand **Machine credentials**. Disable its routes, wait for zero reserved capacity, enter maintenance and stop its container. Authorize rotation when the old credential is available, or recovery when it is lost. Run the copied command from the existing installation directory.

The installer saves a replacement candidate before contacting the control plane. If the response is lost, keep the files and retry the same command. Successful registration keeps the same node ID and archive ownership. Clear maintenance before enabling routes again.

**Revoke credential** immediately rejects authentication and closes the connection. It does not prove FFmpeg stopped or release reserved capacity. A live boot or unreleased old execution blocks recovery; restore the old identity and finish verified withdrawal where possible. There is no force-release option in this workflow.

Credential rotation, recovery, and revocation are included in `v26.4.1`. Use that release's runtime and installer assets.

## Next Steps

- Follow [First Stream](first-stream.md) to verify sign-in, publish a stream, add an output and check playback.
- In the 26.4.2 preview, [encoder details](first-stream.md#create-an-rtmp-route) still open by default after you create a push route. To skip the dialog, turn off **Settings → General → This browser → Show encoder details after creating a route**. The change applies immediately in this browser only. See also [playlist scheduling](../user-guide/routes.md#playlist-programming).
- Configure [authentication and settings](../user-guide/settings.md)
- Set per-node playlist normalization budgets in [Offline Preparation Resource Limits](configuration.md#offline-preparation-resource-limits)
- Use [private access and tunnels](private-access.md) for Tailscale or Cloudflare Tunnel deployments
- Review [cloud deployment guides](../deployment/)
- Use [troubleshooting](troubleshooting.md) if startup fails. `fluxomnictl doctor` checks the install from any directory
