# Installation

Installer contracts for full stacks and standalone media nodes.

## Media node video cache

The full stack mounts a private writable volume at the media node video cache path. Thumbnail jobs stage temporary files there. Volume initialization must not copy control-plane originals from the shared parent directory.

## Native MCP deployment

Optional native MCP requires browser OIDC for the same issuer, private generated resource/browser settings, distinct registered clients and explicit frontend path forwarding.

Browser sign-in supplies the verified issuer identity. Users manage personal client/route approvals under Settings → Connected apps, including Viewers. No normal manual-link step remains. Public setup is documented in `docs/src/api/mcp.md`.

The separate issuer uses pinned Keycloak interfaces, production PostgreSQL and verified HTTPS. The bundle and issuer database do not replace local SQLite approval ownership. Codex 0.162.0 requires its MCP 2026 feature; actual web-client acceptance remains separate.

The matching frontend forwards protected-resource metadata independently of the generated MCP path matchers. Outer proxies must preserve both metadata paths and the configured resource paths before OAuth discovery can work.

## One-time node enrollment

Fleet issues a fifteen-minute code for one fresh node. The installer saves its random machine credential before exchanging the code and credential hash over verified HTTPS.

Owner-only `node-secrets/` contains the credential, public CA files, bound identity and enrollment receipt. The directory is mounted read-only into the node. Codes and plaintext credentials never enter `.env` or diagnostic output. Ambiguous responses are confirmed through this boot's outbound Hello/Welcome. Interrupted installs can retry admission with the saved credential without another code. A saved receipt skips redemption on later starts.

The node opens its outbound TLS Hello/Welcome connection after redemption. Private nodes publish no ports. Public ingest/playback and HTTP media relay settings each enable only their own media ports. A full installation bootstraps its colocated node through the same credential authority before the control plane starts.

## External media nodes

The launcher option `--external-nodes on|off` opens the control port 50052 for nodes on other machines. Without it the port listens on localhost only.

The launcher owns this option, because installers of older releases do not know it. For a new install it exports the port binding, and the release installer saves it. For an existing install it does not run an installer. `scripts/external-nodes.py` changes only the saved binding and recreates the control plane from the running image. It refuses a moved image tag, a certificate that does not cover the public host, and active routes. It checks the route state again after the control plane stops. A failed start restores the old binding.

## GPU encoding

The launcher option `--gpu on|off` gives the media node access to NVIDIA GPUs of the host. It works for full and media-node installs and is off by default.

The installer saves the choice in `.env`, adds `docker-compose.gpu.yml` to the Compose includes and adds `gpu_transcode` to the saved capabilities. Later upgrades keep it. Before the new configuration is final, a container without data runs `nvidia-smi`. If this fails, the existing configuration is restored. The launcher refuses the option when the selected release does not support it.

An existing install adds the option to its normal upgrade command, because the media node must be recreated. The node itself decides with a test encode whether it uses the GPU.

## Node forwarding port

`FLUXOMNI_MEDIA_NODE_FORWARDING_PORT` opens one TCP port that receives Routes from other media nodes. It is closed by default for full and media-node installs.

The installer saves the port in `.env`, writes `compose.node-forwarding.yml` with the same host and container port, and opens it in the requested firewall. Later runs keep the choice. `off` or an empty value closes the port and removes the file.

The node needs an address for senders: its public host or `FLUXOMNI_FORWARDING_PRIVATE_IP`. The installer refuses a port without an address. An empty private address removes the saved one. It never sets the private address by itself, because `100.64.0.0/10` can belong to a VPN or to an internet provider.

## Control port check before enrollment

The node installer makes a verified TLS handshake with the control port before it redeems the one-time code. A blocked port or a wrong certificate leaves the code unused.

The control port speaks only gRPC, so a finished handshake is the success signal. A saved enrollment receipt skips the check.

## Control port report

`fluxomnictl doctor` reports whether the control port is open for nodes on other machines or listens on localhost only. This is information, not a failed check.

## Enrollment recovery coverage

Installer tests verify owner-only credential storage, exact retries after response loss, reuse without a new code, bound identity, HTTPS trust and optional public media ports.

The simulated redemption endpoint records only node IDs and credential hashes. Real Docker acceptance uses the current control-plane redemption service and existing outbound admission.

## Media-node file limits

Both Compose templates set soft/hard `nofile` to 65,536. The installer fills missing limits in downloaded assets, including v26.3.2.

The installer saves downloaded YAML as `compose.release.yml` and includes it after `compose.defaults.yml` through `docker-compose.yml`. Compose 2.20+ merges defaults beneath explicit limits, including flow mappings and aliases, without rewriting templates. Keep these files together. Operator overrides still apply; `up -d` recreates changed containers while retaining mounted data.

## Effective limit verification

Before reporting success, the installer verifies at least 1,128 descriptors: 1,000 connections plus 128 reserved by SRS. Insufficient limits, including operator overrides, fail with recovery instructions.

## Compose version requirement

Compose 2.20+ is required for native includes. Older versions fail before deployment files are overwritten or containers are started.

## Installer regression coverage

Pytest runs the installer with local assets, real Compose rendering, and a simulated Docker lifecycle. No Docker daemon or network is required.

Tests cover both modes, block/flow/alias mappings, missing/existing limits, low-limit overrides, manual templates, and reruns preserving templates, bind mounts, settings, and data.

Run `uv run --no-project --with-requirements scripts/requirements-test.txt pytest -q tests`; Installer CI runs the same checks.

## Publisher Port Configuration

Installations expose and advertise independent RTMP, HLS, SRT, WHIP signaling, and RTC media ports in both full-stack and standalone modes.

WHIP defaults to TCP 8003 and RTC media to UDP 8000. The RTC host mapping equals its SRS listener port; changing HLS never changes RTC. ICE candidates default to the public media-node host. The final RTMP address uses the resolved published port. Installer reruns preserve saved values unless explicit environment overrides are supplied, and firewall configuration runs after resolving those values.

## Publisher Port Regression Coverage

Installer tests verify default and customized publish port bindings, advertised ports, ICE candidates, rerun preservation, explicit override precedence, and firewall rules in both install modes.

The tests use local assets and simulated commands with real Compose rendering so no real deployment or firewall mutation is needed.

## Preparation installation configuration

A new install enables preparation when the host Docker Engine can enforce it. Docker Desktop and WSL stay off. Later runs keep the saved flag.

A fresh install enables preparation when the host Docker Engine can enforce it. Docker Desktop and WSL stay off. Empty budgets are about 25% of CPU and memory plus 256 threads. An existing install without a saved flag stays off. `FLUXOMNI_PREPARATION_CGROUP_ENABLED=1` requires all three positive integer budgets. Requests override saved values; absent overrides preserve them. Disabled budgets become comments so `env_file` never injects partial runtime options. Enable/disable requires installer regeneration of the include. Validation/provisioning failures restore only installer-managed files, never operator overrides or runtime data.

## Preparation host prerequisites

Preparation provisioning requires a local rootful Linux cgroup-v2 Docker daemon, systemd, Python 3 and already enabled host controllers.

Docker Desktop, remote contexts, rootless daemons and user namespace remapping fail before configuration changes. The helper never enables host-wide controllers. CPU, memory and pids limits remain exclusively owned by the runtime.

## Local admin tool

[[scripts/fluxomnictl.py#main|fluxomnictl]] finds a full or standalone install and checks it without pulling images or restarting services. Its upgrade command runs a downloaded installer through bash and does not choose a version.

`bash install.sh tools` installs the current tool for a supported install (`v26.4.0` or newer, including `latest` and `edge`). Root gets `/usr/local/bin`. Other users get `~/.local/bin`. [[doctor.sh]] only forwards to `fluxomnictl doctor` for that install folder. [[scripts/fluxomnictl.py#preparation_checks]] lists every preparation host failure. `--enable-controllers` writes a systemd drop-in only after confirmation and never removes it.

## Pinned upgrade command

[[scripts/fluxomnictl.py#upgrade]] runs a downloaded install.sh through bash with the capacity-guide arguments and one explicit version pin. It does not download, choose a version, or replace backup, drain, or external stop.

The operator names `initial`, `drained`, or `node`. `initial` is full-stack only and requires `--confirm-execution-stopped`. `drained` is full-stack only. `node` is media-node only and requires `--confirm-control-plane-ready`. A mode that does not match the selected install is refused. The tool does not read the ledger to pick a mode.

`--version` must be `vMAJOR.MINOR.PATCH`. `latest`, `edge`, and an omitted version are refused. An already set `FLUXOMNI_DIR` or `FLUXOMNI_VERSION` that differs from the selected install or pin is refused. A non-empty `FLUXOMNI_SELFHOST_REF` or `FLUXOMNI_REPO_RAW` is refused, because either one selects installer assets separately from the pin. The child inherits the caller environment, including capability variables the operator exported. [[scripts/fluxomnictl.py#select_install]] chooses the install. The installer path is resolved before the runner, so a bare name cannot select a different file from PATH. [[scripts/fluxomnictl.py#run_installer]] uses bash and returns a signal as the shell status. Tests stub that runner and never exec install.sh. `install.sh tools` installs the tool only for v26.4.0 or newer, so a first move from an older install stays the bash command.

After preflight, the command prints the selected install, target, version, mode, and the Garage and HTTPS choice. Omitted choices stay unchanged. `on` or `off` is full-stack only. A terminal requires an explicit yes. Without a terminal, `--yes` answers only the proceed question and does not replace any maintenance assertion.

## Pinned upgrade command tests

Upgrade refusals happen before the runner starts, and a valid call passes only the documented installer arguments and selected environment.

## Preparation group lifecycle

Each canonical install directory has a hash-named group, root-owned ownership marker, helper and boot unit, supporting safe reruns and reboot recreation.

Preflight requires executable `/usr/bin/python3`, matching the installed boot helper interpreter.

The marker binds schema, canonical directory and exact group path. A host lock serializes operations. Unmarked roots are refused. Busy runtime directory locks permit checking the worker group without enumerating changing attempts. Idle roots accept only UUID attempt leaves. The host applies an outer budget. The node manages the inner limits and attempt groups. The boot unit orders before Docker service/socket; disabling retains the group and saved budgets. Cleanup requires the runtime lock and validates every child before killing any.

## Preparation Compose enforcement

The effective rendered Compose must retain the selected non-root UID and GID, installation slice, host cgroup namespace, complete budgets and one exact writable preparation bind without path creation.

Compose v2 omits false booleans from rendered JSON; an existing bind-options object with an omitted `create_host_path` means false. An absent bind-options object or explicit true is rejected.

Installer overrides that weaken these properties fail before container recreation. After startup, runtime-written CPU/memory/swap/thread limits, a positive enforcement signal from the current start and isolation warnings are checked before reporting success. Retained policy files cannot prove an older image supports isolation. Fleet's enforced state remains the operator confirmation of actual runtime attachment.

## Object storage

Fresh full installs enable Garage by default. Capacity upgrades do not enable it by default. The overlay keeps the local filesystem relay at `/app/fluxomni-data/videos` alongside Garage.

Set `FLUXOMNI_OBJECT_STORAGE_ENABLED=0` to disable Garage. The installer generates `object-storage/` secrets (0700/0600, idempotent) and writes the scoped key into `.env`. Media-node-only installs refuse an explicit enable. The Garage service runs the pinned `dxflrs/garage:v2.5.0` digest with `--single-node`. The S3 and admin ports publish on loopback only; the control plane uses the private `http://garage:3900` endpoint with presigned fetches. `garage-init` provisions a dedicated access key allowed read/write on exactly one bucket (no owner, no create-bucket), sets the bucket quota, and verifies a SHA-256 checksummed round-trip. No bucket alias or website is created, so buckets are never public.

## Object storage Compose enforcement

`object-storage.py verify-compose` rejects rendered Compose that unpins the Garage image, publishes a Garage port off loopback, drops presigned private-endpoint fetches, uses ambient credentials, or enables the default-bucket bootstrap.

The installer runs it after rendering when the overlay is enabled.

## Object storage regression coverage

[[tests/test_object_storage.py]] covers credential generation, idempotent init, Compose contract rejections, the SigV4 signer, provisioning against a fake server, and a live Garage container round-trip.

## Preparation installer regression coverage

Installer tests cover both targets, enable/update/disable/re-enable, persisted budgets, unsupported hosts, bad overrides, failed provisioning and runtime rejection.

The tests use real Compose rendering and simulated host mutation. Invalid budgets and pre-start failures retain the existing configuration and data. [[tests/test_install.py#test_preparation_enable_preserve_update_disable_reenable]] exercises the complete lifecycle.

## Preparation provisioning regression coverage

Provisioning tests verify ownership, root separation, live-owner reruns, reboot recreation, malformed roots and missing controllers without touching real host groups.

[[tests/test_preparation_cgroup.py#test_owned_rerun_and_reboot_recreation_preserve_runtime_limits]] verifies the ownership marker and unit ordering. Real Linux validation additionally exercises the helper on a dedicated disposable subtree and checks the generated unit with systemd tooling.

## Capacity maintenance selection

Existing installations require an explicit initial, drained or standalone-node maintenance mode; fresh installation entry points remain unchanged.

The initial mode is full-stack only and requires an external-execution-stopped assertion. Standalone updates assert that the upgraded control plane has verified the initial boundary, or the node drained before stopping. Raw acknowledgement environment/Compose overrides are rejected. See the public capacity upgrade guide for operator ordering. [[scripts/fluxomnictl.py#upgrade]] passes those same flags to the release launcher and does not select the mode.

A rerun that only sets preparation variables, and omits the maintenance mode, stops before any change. It prints the drained or node command and [[scripts/fluxomnictl.py#preparation_checks|fluxomnictl preparation check]]. It does not name unshipped preparation subcommands.

## Persisted media-node labels

Full-stack maintenance checks saved media-node labels before replacing the control plane. It reads SQLite without editing it and reports the node IDs and invalid label lengths.

[[scripts/capacity-upgrade.py#require_compatible_node_labels]] checks the relational projection when present, including after writers stop. Labels must be 1–70 characters without commas or control characters. A fingerprint belongs in the toolchain field.

## Capacity ledger evidence

The helper reads the actual control-plane bind-mounted SQLite through a WAL-aware read-only transaction and verifies its current assignment marker and persisted route state.

## Capacity container identity

[[scripts/capacity-upgrade.py#Docker#owner]] requires exactly one existing control-plane container, including a stopped one. It reads that container's mounts to find the database and refuses zero or several. It does not create a missing container.

[[scripts/capacity-upgrade.py#read_ledger]] never edits SQLite. Initialized ledgers always reject initial mode. Drained mode requires disabled routes and no capacity reservations. Storage resolution compares candidate Compose and actual owner mounts; custom commands, ambiguous mounts, symlinks and remote Docker fail closed.

When the SQLx execution tables exist, the helper reads initialization from `execution_control` and checks for any row in `capacity_claims`. A partial schema or invalid singleton fails closed. Schema discovery uses `sqlite_master` so older host SQLite builds can read either ledger.

The legacy runtime serializer omits `capacity_reservations` when empty, even with `capacity_initialized: true`. The helper follows that persisted schema: an omitted field means empty; a present malformed value or any retained claim is rejected.

## Capacity upgrade service ordering

Maintenance stops local automatic updates before replacing assets or pulling candidates. Full-stack upgrades verify control-plane initialization before restarting execution.

[[scripts/capacity-upgrade.py#maintenance]] freezes writers and rechecks later drains before stopping nodes. Initial mode starts only the control plane with a private temporary Compose acknowledgement, verifies private deployment readiness, HTTP status and persisted initialization, then recreates and verifies without acknowledgement. Watchtower stays stopped, including containers from an inactive profile. Failure stops the temporary acknowledged control plane and retains data and selected assets; no predecessor rollback occurs after state may have changed. An admission API timeout includes a bounded candidate control-plane log tail.

## HLS cache recovery

During drained maintenance, [[scripts/capacity-upgrade.py#isolate_restored_hls]] preserves an old HLS cache and ownership record together if archive extraction changed the directory identity. Matching directories stay in place.

Only the default shared data layout supports automatic recovery. Backups exclude both generated paths. The installer checks registration from the current node startup before reporting success.

## Private upgrade readiness tests

[[scripts/capacity-upgrade.py#Docker#api_ready]] checks protocol version 1 and the Fleet projection over the control plane’s private socket. It also checks the HTTP sign-in status for both open and protected installations.

The node command builds the Fleet admission projection. A node may be offline or absent before execution restarts. The command does not return the six GraphQL counters. The SQLite ledger remains the source of drain and initialization proof.

## Capacity marker classification tests

Initial upgrades accept legacy missing markers and reject initialized ledgers regardless of demand, without modifying SQLite.

The tests also read uncheckpointed WAL changes and reject malformed ledger evidence.

## Capacity drain proof tests

Later upgrades reject uninitialized state, reserved claims and enabled routes instead of treating desired absence or liveness as shutdown proof.

## Capacity empty ledger serialization tests

Initialized empty snapshots omit the reservation field under the runtime serialization contract; committed WAL evidence still accepts drained mode and rejects initial mode.

## Capacity storage binding tests

Maintenance refuses custom app-root commands, unsupported database knobs, named volumes, shadowed binds and symlinked storage.

## Capacity initialization ordering tests

Initial cutover proves API readiness and durable initialization and removes the active acknowledgement before starting media.

## Capacity initialization failure tests

An unavailable candidate API, wrong candidate storage or missing durable marker never restarts execution or rewinds the database. The temporary acknowledged control plane is stopped before returning.

## Capacity frozen drain tests

Demand arriving before writers stop refuses node shutdown and restores only the old control plane so withdrawal proofs can continue.

## Capacity maintenance selection tests

Existing installer runs and initial cutovers fail before service mutation when maintenance selection or the external shutdown assertion is missing.

## Capacity raw acknowledgement tests

An ambient or persisted runtime acknowledgement cannot bypass the explicit maintenance flow or mutate installation state.

## Capacity real Compose upgrade tests

Real Compose-rendered initial upgrades remove temporary acknowledgement inputs, retain the selected database, keep Watchtower stopped and support later drained restart.


## Incomplete fresh installation retries

An installer-owned version/target marker permits retrying an incomplete bootstrap only with absent project containers and empty rendered runtime storage, without WAL or SHM sidecars.

The one exception is an unchanged control-plane database initialized by offline first-admin setup. The private .admin-pending marker records the resolved path, device, inode, size and change time of SQLite and its sidecars. Recheck eligibility on retry and remove both markers after readiness.

On fresh full installs, [[scripts/capacity-upgrade.py#first_admin]] checks the pulled primary binary’s root and auth command lists before using auth bootstrap-password. Only known recovery-only interfaces qualify for legacy startup. Unknown or incomplete lists stop setup. Save the selected personal mode when committing a new configuration, before a password prompt can fail. Existing maintenance and browser OIDC use their normal paths. A supported local installation must create or confirm a password Admin before Compose starts services. Obtain a secret only on exit 20 and pass it through an owner-only pipe. Core owns validation, locking and storage. Exit 10 preserves the existing Admin. All unexpected statuses stop setup.

[[scripts/capacity-upgrade.py#fresh_preflight]] never treats the marker as shutdown proof or resets state. Runtime evidence requires explicit maintenance or manual recovery. The marker participates in configuration rollback and is removed only after complete readiness, including successful explicit maintenance.

## Incomplete fresh installation retry tests

Failed pulls and startup attempts before resource creation can retry; mismatched markers and runtime or durable-state evidence cannot bypass maintenance.

## Independent HTTP relay selection

An empty HTTP relay host stays empty even when public ingest is configured. The installer preserves that choice in the saved environment and does not publish port 8004 on retries.

Legacy shared-token nodes use fresh enrollment after capacity maintenance; no shared-token import or old control protocol is preserved.

## HTTPS control preflight defaults

The connectivity preflight uses port 443 for HTTPS endpoints without an explicit port, including bracketed IPv6 hosts. Explicit endpoint ports stay unchanged.

## Public release selection

The public launcher selects installer code and Compose assets from one release before changing installation files.

Explicit version values override the saved installation version; otherwise the default is latest. Latest resolves to the generated stable ref while retaining the latest image channel. Historical releases declare their root installer in release metadata. New releases and edge use scripts/install-runtime.sh. Missing files fail without falling back to main. Stable historical code owns its release's admission and update contract; the new runtime adds no legacy protocol adapter.

Current stable v26.4.2 uses the release ref for installer code and assets (`scripts/install-runtime.sh`). v26.3.2 remains on bundle f4a0b3b0c72da80dd889ef4a51f637537dd89406. That release's installer and helper downloads share the SHA and keep the file-limit, media-port, and preparation fixes without the capacity API. The image channel stays latest or the requested version. The manual installation example uses the v26.4.2 asset ref and image pin.

Release sync preserves declared historical installer paths and same-release bundle overrides and assigns the current path to new releases. Custom asset roots require the current runtime installer. Caller working directories never supply executable version maps. Enrollment commands cannot be sent to historical installers.

## Stable release publication gate

Release Sync refuses to open the docs and version-map PR until the public stable tags and declared installer assets are available.

[[scripts/check-release-publication.py]] checks published tags separately from raw asset HTTP status. A declared historical installer path or bundle ref determines which asset to check; it does not exempt the stable tag.

The seven historical Core records (v26.1.0, v26.2.0–v26.2.4 and v26.3.1) have no published Self-Host tag or bundle. Release Sync moves only this exact historical block into `archivedCoreReleases`. These entries preserve upstream metadata as recorded, including historical identifiers that may differ from peeled commits. They define image aliases only. They cannot select an installer or become latest Stable. Missing tags, broken downloads and new releases never trigger archiving. Every entry in `releases` still requires its own published tag and installer.

## Public release selection tests

Launcher tests verify stable and edge selection, saved versions, explicit overrides, argument and exit propagation, missing-bundle safety and generated release paths.

Real release acceptance additionally runs downloaded stable installers with their published Compose bundles using a simulated Docker lifecycle and real Compose rendering. Matching-runtime Docker acceptance verifies the new enrollment protocol separately.

## Versioned public installer URLs

The install proxy serves the release-aware launcher for versioned URLs and passes the URL version explicitly to prevent latest-channel drift.

The launcher then resolves the same corrected stable bundle used by environment pins. Historical alias fallback passes the core image tag as well as the core asset ref to installers that predate public tag normalization. Proxy responses stream the launcher after the version prefix; missing upstream launchers fail without a moving-version fallback.

## Public proxy pin tests

Worker tests execute returned scripts to verify URL pins, corrected-bundle launcher selection, unchanged default dispatch and failure responses.

## Manual release pair tests

The manual Bash example's asset and image assignments must resolve to the stable bundle and core image tag declared by release metadata.

The regression executes those assignments and checks their resolved values. Separate manual command acceptance downloads the actual bundle and renders Compose to verify image tags, file limits and stable services.

## Credential replacement

Fleet rotation and recovery commands use the original installation directory and owner-only candidate files. The installer locks candidate changes and promotes only a confirmed generation commit.

Disable affected routes and wait for zero reserved capacity while the old process can still prove withdrawal. Hold the node in maintenance, stop the old container, then run its Fleet command in the existing directory. Clear maintenance and enable routes only after registration succeeds.

The helper sends the saved current credential only for rotation, over verified HTTPS with existing enrollment trust. Recovery supports a missing credential file. Invalid TLS, changed node/control identity, competing commands and unconfirmed responses leave the old file and candidate intact. Retry the original command after an ambiguous response. A fresh Admin grant can reuse a candidate after expiry or cancellation; it cannot change the node, endpoint or HTTPS URL. Never delete candidates to hide an error.

Revocation may strand execution reservations. Restore the old identity to finish withdrawal where possible; the installer never edits capacity or reporter ledgers. Use matching edge runtime and self-host assets until the feature is released.

## Credential retry coverage

Tests verify saved-before-commit candidates, exact retries after lost responses, secret permissions, original identity binding, recovery without the old file, concurrent exclusion and the public installer rotation path.

## Unified browser sign-in

A configured issuer closes anonymous bootstrap and normal password sessions. Existing verified bindings keep their local owners; new enrollment proves local ownership and explicitly confirms the issuer identity.

Public setup in `docs/src/api/mcp.md` mounts both `mcp.json` and `oidc.json`, registers exact browser callback/logout URIs and keeps local roles authoritative. OIDC can run alone; MCP requires the same browser issuer and origin.

## Browser enrollment and recovery

First-user setup and Admin recovery run against the stopped service's canonical database and deliver an owner-only single-use token before committing authority changes.

The running database lease excludes recovery. Tokens start restricted browser enrollment only. Recovery rotates account authority and retires removed identities' approvals atomically. Local sign-out, provider logout and MCP revocation have separate effects.

## Authentication cutover

Existing deployments update matched images, issuer registrations and both private settings files together after a consistent database/configuration snapshot.

No old account-link callback or fields remain. Public instructions require browser reauthentication and lifecycle checks before reopening access, with matched-snapshot rollback and explicit handling of security changes after that snapshot.

## Connect configuration

Fresh full HTTPS installations discover the public gateway key by default. Manual keys take priority. It keeps the Installation ID across reruns.

The installer prepares the gateway configuration and validates the Compose model before services start. The control-init service supplies private RPC credentials independently. Existing installations need drained maintenance when first enabling Connect. A missing gateway configuration on an enabled installation requires restoration before restart.

Upgrades leave custom Compose overrides and gateway configuration under operator ownership. Connect stays opt-in for installations that lack an installer-managed override.

Before starting, the installer checks that the rendered frontend environment includes the gateway route and the control plane retains the read-only gateway configuration mount after operator overrides are applied.

## Connect discovery

On a fresh full install, use the HTTPS origin saved by automatic HTTPS or the operator. Fetch the first pin only from `https://app.fluxomni.io/.well-known/fluxomni-gateway.json` over verified HTTPS. Disable discovery with FLUXOMNI_CONNECT_ENABLED=0.

Reject redirects, duplicate or unknown fields and malformed keys. Continue without Connect on failure. Existing installs and manual configurations skip discovery. Roll back new configuration on validation failure.

## Connect discovery tests

Installer tests cover automatic and explicit HTTPS, pin retention, invalid discovery data, opt-out and manual configuration.

## Credential volumes and database identity

The database and private credential volumes belong to the same installation. Preserve both when restarting or moving a deployment.

A new Compose project creates new named credential volumes. Reusing an existing database with those fresh volumes causes node credential provisioning to fail. A fresh test installation needs separate empty state; a restart must retain its original volumes.

## Capacity helper source

Maintenance uses the helper shipped beside a directly run runtime script, or downloads it from the resolved installer asset source.

Release selection, aliases and custom asset sources apply to the capacity helper as well as deployment files. The helper must understand the same database contract as the selected installer. Falling back to main can incorrectly refuse an upgrade of a drained SQLx database.

## Guided Connect portal configuration

The standard Docker installer accepts an explicit HTTPS portal origin for browser handoffs while keeping the Installation identity and gateway verification key unchanged.

Fresh installer-managed Connect uses `https://app.fluxomni.io` as its portal. `FLUXOMNI_CONNECT_PORTAL_ORIGIN` overrides that address for staging or another Connect operator. It must be canonical HTTPS and distinct from the Installation. Manual setup requires both gateway verification-key inputs. An omitted portal input preserves existing configuration bytes, including older files without a portal; it does not enable Connect or replace identity.

Moving from the former portal requires an explicit override. Verify the pinned key with the operator before moving. A portal change does not migrate OAuth credentials. A changed issuer requires fresh authorization.

An explicit portal update uses a private temporary file and atomic rename. Installer rollback includes the prior gateway file for this requested update. Malformed retained or requested origins fail before services change. Custom files and non-Connect installations remain operator-owned.

Compare normalized IP literals and effective ports when checking that the portal differs from the Installation. Equivalent IPv6 or short/numeric IPv4 spellings cannot bypass the check. Different ports remain different origins. This comparison does not rewrite saved origin strings or resolve DNS.

Require the supplied text to match canonical serialization before writing it. Reject expanded IPv6, short/numeric IPv4 aliases and invalid numeric hostnames rather than writing configuration that the native gateway parser will reject at startup.

Require host Python3 before comparing configured Connect origins. A missing dependency fails before the gateway file is written. Reject gateway symlinks without transaction ownership, so rollback preserves both dangling and resolved operator links and their targets.

Public instructions use verification links, local identity/client review and automatic signed handoffs. Ownership registration does not approve an AI client. Native MCP works independently of Connect. The guided application build is required; this helper option cannot add browser handlers to an older image.

The approved default-address slice delivers the official default for new gateway files, an advanced explicit override, unchanged retained files and rejection when the portal equals the Installation. Checks are pinned installer tests, Bash syntax, ShellCheck, strict docs lint, `lat check` and `git diff --check`, then this PR's Docs/Installer CI and current-head Codex review. Stop at those passing checks or a preserved concrete failure. Do not change running Installations or verification keys.

## Build and agent qualification

Identify a supported Connect setup by its image digests, matching application contracts and observed agent workflows. Moving tags and version labels alone are not qualification evidence.

Keep the Installation ID, gateway trust, database and generated private RPC volumes together across drained upgrades. A standards-compatible AI agent can use Connect; native MCP remains independently configured. Codex is a qualification example, not an exclusive client requirement.

## External S3

A full installation can use an existing private S3 bucket instead of provisioning Garage. The installer regression checks fresh setup, upgrade, control-plane-only credentials and refusal to continue after credentials disappear.

Use --dir to prepare a new installation with configure-s3. Existing full installations can use the current directory. The tool writes object-storage/external.env with mode 0600. It accepts a region, HTTPS endpoint and bucket. It reads access keys from AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY or hidden input. It does not create remote resources or migrate data.

The Garage overlay passes its bucket byte quota as the S3 headroom value. Artifacts uses this for an estimate and keeps staging space in Technical details.

## Garage disable and backup

The drained installer checks the SQLite file catalog before dropping a configured Garage overlay and again after stopping the control plane. It rejects a missing database or an object reference.

Back up object-storage/ with data/ and .env. Save external buckets separately.

## Installation mode selection

The public launcher asks on a terminal. Without a terminal, root selects server and a regular user selects personal. Set FLUXOMNI_INSTALL_MODE to server or personal to skip the prompt.

The launcher resolves the target directory before reading the release version. A saved .install-mode fixes the mode for reruns. Existing installs keep their path. Drained root upgrades migrate ownership in place. Switching requires a separate migration. Tools and help never provision accounts.

Server setup creates a system account named fluxomni with a private group, no home and a disabled login shell. Root controls Compose and the private configuration. The service account owns only the new data directories. Personal setup uses the current account.

## Installation mode coverage

Launcher tests cover both targets, private environment files, custom directories, existing installations, mode conflicts and refusal to reuse a service account with extra groups.

Installer tests put the CLI in a temporary directory. The preparation fixture creates private host directories even when the runner allows group writes.

## Non-root container setup

The installer uses the numeric UID and GID of the service account on servers or the current user on personal hosts. Host setup and the local Docker daemon still need elevated access.

Compose drops all capabilities and prevents privilege gains. Only Caddy processes get the port binding capability. The optional Watchtower profile stays disabled. The installer checks the rendered services, prepares empty local volumes and refuses to take ownership of populated foreign volumes. Data and control credentials stay persistent. The deployment socket, frontend cache and SRS configuration use private temporary filesystems. The frontend health check requests its HTTP page.

## Preparation delegation

Each install uses its own systemd slice. The live Docker scope and a root-owned preparation budget are siblings. The node has migration rights at their common ancestor and write access to the inner workers group.

Docker init reaps orphaned media-node children after cancellation. Without it, exited tasks can continue to consume the shared task budget. The installer refuses a disabled init process when preparation limits are on.

The host stores the UID and limits in a private file for boot. It sets CPU, memory, zero swap and task caps outside the writable bind. The volume and preparation owner checks require a separate migration for installations that ran as root.

## Preparation delegation tests

The host fixture checks the outer limits, the scope of delegated writes and refusal to switch the saved UID. Installer tests reject a root user or foreign parent slice and check the rendered service identities.

## Runtime bind preparation

The installer reads the rendered control plane, media node and Garage bind sources before Docker creates containers. Tests cover separate absolute and relative paths on full and standalone installs.

Server setup creates missing data directories for the runtime UID without changing existing owners. It drops privileges before creating application files. Caddy uses a named volume with copying disabled so image files cannot seed a new certificate volume with root-owned data. The live Garage test prepares a writable bind and selects the test user's UID and GID.

## Named volume initialization

The full installer validates Compose volume names, labels and the local driver. A temporary helper checks each volume inside Docker so the installer never needs the daemon’s host paths.

The helper uses a pinned Python image, a read-only root filesystem, no network, no Docker socket and only CHOWN. It mounts one volume with copying disabled. It leaves the runtime owner alone, assigns empty root-owned volumes and refuses other ownership changes. Docker removes the container after each run.

The Desktop simulation provides inaccessible daemon paths. The live Docker test checks private permissions, non-root writes, retries, and refusal to change owners on populated data.

## Cold server migration

A root upgrade without a saved runtime UID uses drained full or standalone node maintenance. It keeps the original path and checks the live Compose project, bind paths, volume owners and preparation marker.

After stop, the installer checks reservations again and saves the install tree, credential volumes and boot files in a private sibling directory. It assigns data to the service account and replaces the old preparation unit. A pending marker blocks retry after a partial change.

## SQLite migration checks

The control plane migrates SQLite. Compare the database with its cold copy before ownership changes and again at the drained maintenance stop after the candidate migrates SQLite.

Confirm both the control plane and media node are stopped before and after verification. On refusal before verification completes, stop and inspect each writer independently, keep the recovery marker and never restart the predecessor. If Docker cannot confirm the stop, report the affected services for manual shutdown. Only restart after verification succeeds. Check integrity, foreign keys, migration checksums, accounts, node credentials and durable IDs.

For schema 37 → 38, ownership transfer changes the filesystem change time used in local thumbnail identities. Core can retire a published thumbnail and generate a new ID. The verifier checks both catalogs in order, the retained file documents and deletion intents, tags, normalization outputs and local relay bytes. Include legacy local files without artifact metadata or with publish metadata inferred from location. DVR rows identify node recordings by recording origin and output. Normalized playlist renders identify a node cache entry and its matching normalization record. Check their unchanged catalog evidence only. This check cannot verify bytes on a remote node. Allow time to read both local media copies. Reject changes in SQLite data versions or previously checked paths during the scan. Only a verified thumbnail of an unchanged local source can enter or leave the catalog. A removal needs the cold Ready operation, its matching Deleted receipt, the immutable input, a successful job with the matching task and source index, and matching bytes. Core refreshes delivery URLs on capture, so compare source descriptors without their lookup and location fetch URLs. Keep the job and operation inputs identical. Missing evidence stops migration. Keep the cold backup and pending marker for recovery.

The WAL test advances schema 37 to 38. It rejects missing rows, changed passwords, invalid foreign keys and broken migration history.

## S3 directory selection

The configure-s3 tests check --dir before FLUXOMNI_DIR and then the current folder. Only --dir can prepare a new directory. No default folder search can redirect a credential write. Refuse media nodes and Garage configurations.

## Shell completion

The completion command emits Bash or Zsh functions for commands, options, paths, choices and Hetzner S3 examples. The generated shell functions use local command metadata and never load credentials.

## Shell completion tests

Run the generated functions with shell arguments to check nested commands, flags, targets, region and endpoint choices, including paths with spaces.

## Service health checks

Status and doctor check expected Compose services and health. A daemon error or a stopped required service fails the check. Completed initialization jobs are separate from long-running services.

## Verified Garage migration

Garage keeps a separate staged destination. Migration needs a drained full install, exclusive access to both buckets and an empty destination. It keeps the original Garage files and a private SQLite and configuration backup.

The Hetzner preset builds the regional HTTPS endpoint. The generic provider accepts a private HTTPS endpoint. Storage tests use boto3 and a random disposable object. Stop external writers and automatic updates before migration. Migration rejects COMPOSE_PROFILES in the shell or .env to keep Watchtower stopped.

Before and after stopping services, the CLI refuses recording preservation or slideshow publication history because it can refer to the original storage destination. The CLI checks library references and copies all current objects. It compares both inventories before replacing the Compose include. A pending marker blocks upgrades after an interrupted switch. Verify application reads before allowing traffic.

A fresh server accepts only a private preconfigured external.env in an otherwise empty storage directory. Explicit preparation on a fresh install uses detected limits when no budgets are supplied.

## S3 copy verification

Read back each destination object and compare its SHA-256 and supported metadata. Metadata header names ignore case. Larger objects use multipart transfer. A corrupt destination must fail even when the object size matches.

## Independent CLI releases

The CLI package has its own version and dependency lock. The launcher installs the tool on a fresh host and keeps it during application upgrades. The tools command updates the CLI and doctor wrapper separately from application maintenance.

The command in [[scripts/fluxomnictl.py#main]] uses [[scripts/cli_install.py#install_target]] for discovery and [[scripts/cli_storage.py#storage_command]] for storage. [[scripts/fluxomnictl.py#build_parser]] registers all commands. The tools command reads cli/stable and installs only a verified standalone release. Existing Python installations can roll back to the saved script.

Common tests run once. Native builds and smoke tests run on Linux amd64 and arm64. Manual publication from main uses a protected signing secret and the public key committed in cli_release.py. Promotion selects the default version in cli/stable. Application tags and the application version map do not select a CLI version.

## CLI release verification

Test replacement with a disposable signing key. Invalid signatures, hashes, versions, linked executables and incompatible installations must leave both executables unchanged. Reinstalling the same binary must preserve the rollback copy.

[[scripts/cli_release.py#fetch]] checks the signature and the checksum for the exact version and architecture. [[scripts/cli_release.py#replace]] stages the executable in the destination directory, tests support and replaces it atomically. The previous executable stays beside it. Both completion writes use the same lock as replacement. The CLI generates Zsh autoload code directly. New bin and completion directories use mode 0755 even on servers with a private umask. Existing directory modes and the umask for secrets stay unchanged.

## Installer readiness URL

The full installer reports the saved public Web UI URL at completion. Installs without a public URL use the browser HTTP address derived from the configured host and frontend port.

## Optional storage collector

[[observability/README.md|Private storage metrics]] runs in a separate Compose project.
The launcher accepts `--observability on|off` for full and standalone installs.
A fresh install defaults to off.

The launcher verifies its optional bundle before use. The application installer
and Compose files still follow the release map. After editing the bundle,
update bundle_sha256 in install.sh with the first field of this command in
the observability directory.

```sh
sha256sum run.py collector.py compose.yaml full.yaml media-node.yaml nginx.conf | sha256sum
```

Only the proxy publishes a port, on IPv4 loopback. The scanner has only an
internal network with isolated IPv4 gateway mode. The proxy also has a
regular bridge. Both run with the media runtime IDs. Full installs use the
external cache volume and the control-plane relay. Standalone nodes use videos
as cache and omit relay. Hard links stay in the filesystem residual.

The operator-owned .observability/active.json records the Compose project,
asset revision, Compose digest and mount settings. It lets an interrupted
first activation be stopped. Standalone off uses only the saved launcher,
local Docker and the installed project. It checks ownership, target, project
name and the installed Compose digest. It never runs downloaded or installed
Python helpers. A missing or invalid recorded digest blocks both updates
and removal.
Enable and monitored upgrades reject an unavailable or mismatched main
bundle before running the release installer. Upgrades reuse unchanged
revisions, switch after health checks and attempt to recover the last configuration on failure. Disabling removes
the active record after Compose stops the monitoring project. No app .env,
telemetry, Fleet enrollment or firewall change is needed.

Run the observability unittest suite and the observability_installer cases
in tests/test_install.py. They cover accounting, the cached endpoint, activation,
retention across upgrades, rollback, removal and mismatched assets.
