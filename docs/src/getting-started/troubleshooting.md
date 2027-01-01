# Troubleshooting

## Update the CLI

Use the same account that installed the tool. To upgrade an existing installation, run the following from the installation directory. The command replaces the CLI and doctor wrapper. It leaves containers, credentials, data and preparation settings alone.

```bash
curl -fsSL https://install.fluxomni.io -o install.sh
FLUXOMNI_DIR="$PWD" bash install.sh tools
fluxomnictl doctor
```

The installer puts completions under the installation prefix in `share/bash-completion/completions` and `share/zsh/site-functions`. For personal Zsh installs add `fpath=("$HOME/.local/share/zsh/site-functions" $fpath)` before `compinit` if needed.

Run the tools command once to replace the earlier Python CLI and enable `--version` and `self-update`. The standalone release bundles Python and boto3 for Linux amd64 and arm64. It needs curl, OpenSSL 3 and a temporary directory that allows execution. A regular application upgrade keeps the installed CLI.

With a standalone release installed, choose one of the following commands. Run it from the install folder or pass `--dir` before the command for a custom location.

```bash
fluxomnictl self-update
fluxomnictl self-update --version v0.1.0
fluxomnictl self-update --rollback
```

The updater checks the signed checksum, CLI version and application compatibility before replacing the executable. It saves the previous executable as `fluxomnictl.previous`. A rollback to a Python script may require the original Python dependencies.

## Installation Health Check (Doctor)

For tab completion, add `source <(fluxomnictl completion bash)` to `~/.bashrc` in Bash 4 or later. In Zsh, add `source <(fluxomnictl completion zsh)` to `~/.zshrc` after `compinit`. Run the same command in the current shell to enable completion immediately. Type `fluxomnictl configure-s3 --endpoint`, then press Space and Tab for Hetzner examples.

If you have issues during or after installation, run the admin tool. It finds the install folder, so you can run it from any directory:

```bash
fluxomnictl doctor
```

If that command is missing, download the current launcher and install the tool. This does not pull images or restart services. A `curl | bash` install does not leave `install.sh` on disk, so use this form:

```bash
curl -fsSL https://install.fluxomni.io -o install.sh
bash install.sh tools
```

`tools` looks in `~/fluxomni` and `~/fluxomni-media-node`. For another folder, set `FLUXOMNI_DIR`. It refuses an install older than v26.4.0. Keep using `./doctor.sh` on those older installs.

Root installs the tool to `/usr/local/bin`. Other users get `~/.local/bin`. Add that folder to `PATH` if the shell cannot find the command. `sudo` does not search `~/.local/bin`, so a non-root install needs the full path when a later step needs root.

A full install and a standalone media node can both exist. Pick one with `--dir` or `--target`:

```bash
fluxomnictl --dir ~/fluxomni-media-node doctor
fluxomnictl --target media-node doctor
```

`./doctor.sh` in the install folder does the same check after `tools` has updated it. Until then, an older `./doctor.sh` is a separate script and does not call `fluxomnictl`.

The check covers:

- Docker and Docker Compose installation
- Environment configuration (`.env`)
- Port availability (checks for conflicts with other services)
- Container running status
- Disk space and data directory integrity

For preparation limits, run `fluxomnictl preparation check`. It lists every failed host check, with a fix for each one.

## Container Does Not Start

Navigate to your Fluxomni install directory and check the logs:

```bash
# Default: ~/fluxomni
cd ~/fluxomni
docker compose logs -f frontend control-plane media-node
```

For standalone remote media-node installs:

```bash
# Default: ~/fluxomni-media-node
cd ~/fluxomni-media-node
docker compose logs -f media-node
```

Common causes:

- Docker daemon is not running.
- The selected image tag does not exist.
- A manual control-plane install has missing TLS or initial credential-hash files.
- The configured frontend HTTP port, 1935, 8000/tcp, 8003/tcp, 8000/udp, 8081/tcp (loopback), 10080/udp, or 50052/tcp is already in use.
- For standalone media-node installs, the control-plane RPC endpoint in `.env` is unreachable from the media server.
- The control hostname does not match its TLS certificate, or the private CA was not supplied.

## Media Node Does Not Appear in Fleet

If the Control Surface loads but a standalone node does not appear under `/fleet`, check the media-node logs:

```bash
cd ~/fluxomni-media-node
docker compose logs -f media-node
```

Look for a successful `Registered media node with control plane` message.
If it never appears, verify:

- `FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT` uses HTTPS and is reachable from the node.
- Its hostname matches the server certificate and its CA is trusted.
- `node-secrets/credential` and the identity metadata remain present and readable by the node.
- Fleet shows the expected node ID and a consumed enrollment code.
- No inbound node control port is required. Public media settings do not affect admission.

### The join code is used, but no node is connected

The node reached the HTTPS address and used its code, but it cannot open the control connection. The usual cause is the control port, which listens on localhost by default.

1. On the control-plane host, [open the control port](quick-start.md#open-the-control-port) and allow it in the firewall.
2. On the node, run the reachability check from the same section.
3. Run the same join command again on the node. You do not need a new code, because the installer saved the credential of the node.

### Other enrollment problems

If an enrollment response was lost, rerun the original command. If its first redemption expired or was cancelled, generate a new code for the same node and retain the saved credential. An already committed code can only confirm that same hash.

For a running installation, use the [standalone maintenance mode](capacity-upgrades.md) before recreating containers. A changed node ID or control endpoint cannot reuse another saved identity directory.

If the machine credential is permanently lost or damaged, stop the node and follow [Rotate or recover a node credential](quick-start.md#rotate-or-recover-a-node-credential). Revocation and recovery do not release reserved capacity or clear uncertain execution ownership.

## An Output to Another Route Does Not Start

An output of the type **Another route** starts only when the sending node can reach the receiving node on a private address. Two routes on the same node always work.

- Pin both routes to the same node, or
- replace the output with a **Custom** output that uses the RTMP publish address of the receiving route. The receiving route must be on a node with public ingest.

In v26.4.1 the output only shows **Idle**. From 26.4.2, it shows the reason. See [Private Media Nodes](private-nodes.md#send-processed-media-to-other-routes).

## SRS Reports Too Few Open Files

`1128 exceed max open files=1024` means the container's file limit is below SRS's startup requirement.

Rerun the latest installer with your existing directory and explicit [capacity maintenance mode](capacity-upgrades.md). It supplies limits of 65,536, including for v26.3.2 assets. Container recreation interrupts active streams but retains mounted data.

For manual installs, add this under `media-node` and check for conflicting overrides:

```yaml
    ulimits:
      nofile:
        soft: 65536
        hard: 65536
```

Apply the change through [Capacity Ledger Upgrades](capacity-upgrades.md), then verify:

```bash
docker compose exec media-node sh -c 'ulimit -Sn; ulimit -Hn'
```

Both values should be `65536`. Applying the change requires container recreation, not a restart.

## Generated URLs Use the Wrong Hostname or IP

If the UI shows RTMP, HLS, SRT, or WebRTC URLs with a private IP, Docker hostname, or old domain, update these values in `.env` and restart the stack:

- `FLUXOMNI_PUBLIC_HOST` for control-plane links
- `FLUXOMNI_MEDIA_NODE_PUBLIC_HOST` for media ingest and playback links

On current releases, `/routes` is the main operator page and `/fleet` shows attached media nodes. Both pages use the configured public hosts in the endpoints you can copy.

## Check Running State

From your install directory:

```bash
docker compose ps
```

## Clean Restart

Use [Capacity Ledger Upgrades](capacity-upgrades.md) for a planned restart. Disable and drain routes while the old reporters are alive; restarting containers does not clear old reservations.

## Playlist File Errors

Files in a route playlist show a signal integrity badge:

- **REF** — the file matches the reference stream parameters. Also check queue readiness and file availability on the assigned node.
- **DIFF** — the file has different codec, resolution, or frame rate than the reference. This may cause brief glitches or quality changes during playback transitions.
- **ERROR** — the file could not be probed. It may be corrupt, still downloading, or in an unsupported format.

Inspect the route baseline and the file metadata before choosing a repair.
For DIFF warnings, use the route's [Playback preparation](../user-guide/routes.md#playlist-programming)
to prepare files for that baseline, or re-encode them to match its codec,
resolution, frame rate and audio channels.

For ERROR, check whether the file is still downloading and whether it is
available on the assigned media node. Review its probe error before replacing
the file. Open **Fleet** to inspect artifact distribution and node contact.

After preparation or download completes, refresh the route readiness checklist
for **Playlist**. Review the remaining findings before starting playback.
Readiness checks preview placement and capacity rules. They do not start a stream.

## A Stored Video Does Not Play in an External Player

> This applies to builds after 26.4.2 that read stored files straight from an external bucket. See [Direct browser access to an external bucket](object-storage.md#direct-browser-access-to-an-external-bucket).

The web interface and OBS Desk go back to reading through the server by themselves when the computer cannot reach the bucket. A player that opens a playback link on its own, on a computer that cannot reach the bucket address, has no such way back.

Turn direct access off for the whole install: add `,browser_endpoint_url=off` to the end of the `FLUXOMNI_STORAGE_BACKEND` line in `object-storage/external.env` and run `docker compose up -d control-plane`. Uploads and playback then go through the server as in 26.4.2. Remove the addition before you go back to 26.4.2, which does not start with it.

## Disk Space

Videos are kept in the Library and, for playback, as copies on the media node. [Where Your Videos Are Stored](video-storage.md) explains which action fills which place.

If the control-plane or media-node containers exit unexpectedly, check available disk space:

```bash
df -h ~/fluxomni/data
```

Playlist file downloads and DVR recordings can fill the disk. A full disk can also refuse a new upload or a playlist file download. For a refused upload, System health shows a storage issue.

In edge builds after 26.4.2 the media node frees its cache by itself in two cases:

- A cached copy of a deleted Library file is removed within about a minute once the copy is 10 minutes old. In 26.4.2 this could take up to 25 hours.
- When a file that a route needs does not fit, the node removes cached files that none of its routes use, oldest first, until the new file fits with a 512 MiB reserve. It removes only files that the Library keeps in object storage, so a removed file is downloaded again when a route needs it. Files that a route plays, has in its queue or uses as a file source stay, and so do prepared copies. When even all unused files would not make enough room, nothing is removed and the download is refused.

If the disk is still too full, free space by:

- Deleting Library files that you no longer need, and clearing unused files from route playlists.
- Removing old DVR segments from `data/dvr/`.
- Moving the data directory to a larger volume and updating `FLUXOMNI_CONTROL_PLANE_DATA_DIR` and `FLUXOMNI_MEDIA_NODE_DATA_DIR` in `.env`.

## Port Already in Use

If Docker fails with an error like:

```text
failed to bind port 0.0.0.0:80/tcp: Error starting userland proxy: listen tcp4 0.0.0.0:80: bind: address already in use
```

Another service on the host is already listening on that port. This is common on NAS devices (Synology, QNAP, Unraid) where the built-in web UI occupies port 80. Port 8000 (HLS TCP / RTC UDP) is another frequent conflict: Synology DSM uses it as an alternative HTTP port, and media apps like Plex or Jellyfin may also bind to it.

**Fix:** override the conflicting host ports in `.env` without editing `docker-compose.yml`:

```bash
# Change the Control Surface port from 80 to 8080
echo 'FLUXOMNI_FRONTEND_HTTP_PORT=8080' >> .env

# Change HLS TCP port from 8000 to 8800 (if 8000 is also taken)
echo 'FLUXOMNI_MEDIA_NODE_HLS_PORT=8800' >> .env

# Change WebRTC media UDP and WHIP signaling TCP independently
echo 'FLUXOMNI_SRS_RTC_PORT=8800' >> .env
echo 'FLUXOMNI_MEDIA_NODE_WHIP_PORT=8803' >> .env
```

Apply the changes using [Capacity Ledger Upgrades](capacity-upgrades.md). For an already running installation, drain routes before recreating containers.

Access the Control Surface at `http://<HOST-IP>:8080`. If you also set `FLUXOMNI_PUBLIC_URL`, include the new port, for example `http://nas.local:8080`.

## Multi-Subnet and NAT Environments

The browser times out when `FLUXOMNI_PUBLIC_HOST` is not the address the browser uses. This shows up with more than one network, NAT, or a loopback public host. `fluxomnictl doctor` warns when that host is `127.0.0.1` or `localhost`.

1. Run `fluxomnictl doctor` and use one of the addresses it prints.
2. Set `FLUXOMNI_PUBLIC_HOST` in `.env` to the IP or hostname the browser uses to reach the server.
3. Publish the UI with `FLUXOMNI_FRONTEND_HTTP_PORT`. The default is `80`. `FLUXOMNI_CONTROL_PLANE_HTTP_BIND` is not a Compose setting and does not change the bind. To keep the UI on localhost, set `FLUXOMNI_FRONTEND_HTTP_PORT=127.0.0.1:8080`. See [Private Access](private-access.md).
4. From inside the same LAN, opening the public IP requires NAT reflection (hairpin NAT) on the router.

If you are using a reverse proxy (Nginx, Traefik, Caddy), set `FLUXOMNI_PUBLIC_URL` to the full proxy URL:

```bash
FLUXOMNI_PUBLIC_URL=https://fluxomni.example.com
```

All port mappings in `docker-compose.yml` support the same pattern. Override the host port with the matching `FLUXOMNI_*` variable in `.env`:

| Variable | Default | Service |
| -------- | ------- | ------- |
| `FLUXOMNI_FRONTEND_HTTP_PORT` | 80 | Control Surface (HTTP) |
| `FLUXOMNI_CONTROL_PLANE_RPC_PORT` | 127.0.0.1:50052 | Control-plane gRPC |
| `FLUXOMNI_MEDIA_NODE_RTMP_PORT` | 1935 | RTMP ingest |
| `FLUXOMNI_MEDIA_NODE_HLS_PORT` | 8000 | HLS TCP |
| `FLUXOMNI_MEDIA_NODE_WHIP_PORT` | 8003 | WHIP signaling TCP |
| `FLUXOMNI_SRS_RTC_PORT` | 8000 | WebRTC media UDP |
| `FLUXOMNI_MEDIA_NODE_SRT_PORT` | 10080 | SRT ingest |

## Firewall and Port Issues

Fluxomni uses both TCP and UDP ports. A common mistake is only opening TCP:

| Port | Protocol | Service |
| ---- | -------- | ------- |
| 80 | TCP | Control Surface (HTTP) |
| 1935 | TCP | RTMP ingest |
| 8000 | TCP | HLS playback |
| 8003 | TCP | WHIP signaling |
| 8000 | UDP | WebRTC media |
| 8081 | TCP (localhost) | SRS callback (internal) |
| 10080 | UDP | SRT ingest |
| 50052 | TCP | Control-plane gRPC (localhost by default, see [Open the control port](quick-start.md#open-the-control-port)) |

SRT (port 10080) is **UDP only**. If SRT publishers cannot connect, verify that UDP traffic is allowed through your firewall or cloud security group.

WHIP needs **both signaling TCP and media UDP**: by default TCP 8003 and UDP 8000. HLS uses TCP 8000 separately. If you override ports, open the matching firewall/cloud rules; changing the HLS port does not change the RTC UDP listener.

## Stream Quality Issues

If the output stream has artifacts, stuttering, or audio sync problems:

- Check the **Signal Integrity** panel on the routes list for mismatch or fetch warnings.
- Open the route workspace and verify the input codec info matches what your encoder is sending.
- Ensure your encoder bitrate does not exceed the server's upload bandwidth.
- For playlist playback, verify all files use the same codec, resolution, and frame rate as the primary source.

## Cannot Sign In

If you are locked out of the Control Surface:

- Verify the username and password. Passwords are case-sensitive.
- If you forgot the admin password, current installs store user accounts in `data/state.db`, not `data/state.json`. Stop the stack first, back up `data/`, and use `sqlite3 data/state.db` only as a last resort if you need to inspect or repair the `users` table before restarting.
- If no user accounts exist, Fluxomni uses the open admin shell. After emergency recovery, use Settings to create a new admin account before re-enabling named-user sign-in.

## Upgrade Requires One Control-Plane Container

`Exactly one existing control-plane container is required` means Compose does not see one `control-plane` container in the install directory. The upgrade reads that container to find the database. A stopped container counts. A removed container does not. The installer does not create it, and it does not restore execution.

```bash
cd ~/fluxomni
docker compose --profile auto-update ps --all --quiet control-plane
```

That command must print one container ID. If it prints nothing, keep `data/` and start the existing service again with `docker compose up -d --no-deps control-plane`. If it prints more than one ID, leave one container and do not delete volumes. Then rerun the same upgrade command. See [The existing control-plane container](capacity-upgrades.md#the-existing-control-plane-container) for the command choice and the restore rule.

## Rollback to a Previous Version

Retain the database and diagnose the candidate using [Capacity Ledger Upgrades](capacity-upgrades.md#failure-and-retry). A predecessor image may not understand migrated state or durable capacity ownership; changing the image tag and recreating containers is not a verified rollback.

Restoring an older database and matching images requires a separately reviewed recovery procedure, backups and proof that all predecessor execution is stopped. Never erase the ledger or reuse the initialization acknowledgement to release exposed ownership. Available image tags are listed on [GitHub Releases](https://github.com/fluxomnia-systems/fluxomni/releases).
