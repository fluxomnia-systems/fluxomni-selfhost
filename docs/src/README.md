# Fluxomni

<p align="center">
  <img src="images/logo.webp" alt="Fluxomni Logo" width="10%">
</p>

Fluxomni runs live streams and file-based channels on your own servers. Send one feed to several destinations using RTMP, SRT, or Icecast. Use the Fluxomni web app to manage routes, playlists, outputs, and media nodes.

## Start with AI

Copy this prompt into your agent and add your goal. For example, ask it to
help you install Fluxomni on Ubuntu or investigate a route with no video.
[Choose how to connect your agent](ai/overview.md).

```text
{{#include ai/prompt.txt}}
```

## Install in one command

Before installing, restrict access to the web UI and API to your own device. Use a private network or restrict the published ports at your cloud firewall. Keep public access blocked until you create the first Admin and verify sign-in. See [First Stream](getting-started/first-stream.md#create-the-first-operator-account).

```bash
curl -fsSL https://install.fluxomni.io | bash
```

By default, the installer uses the newest stable release and installs Fluxomni on one server.

Use `FLUXOMNI_VERSION=edge` only when you want the newest main-branch build. Use a canonical public tag like `v26.4.1` when you need a pinned stable release. Retained image tags require a separately reviewed recovery procedure when state has migrated.

To add a remote media server, open Fleet → Add Node on the control plane, generate a join command, and run that command on the remote host. See [Attach Another Media Node](getting-started/quick-start.md#attach-another-media-node).

After installation, open `/routes` locally or over a private connection and follow [First Stream](getting-started/first-stream.md). If the installer created the Admin, sign in as `admin` with the password you supplied. For browser OIDC, use your issuer. On a new v26.4.1 installation with local sign-in, create the first Admin in **Settings → Users**. Verify sign-in before opening access.

Choose a guide for your task:

- **Run one stream on one server** — [Quick Start](getting-started/quick-start.md), then [First Stream](getting-started/first-stream.md)
- **Deploy on a cloud provider** — [Deployment](deployment/overview.md)
- **Secure a browser-accessible deployment** — [Reverse Proxy & TLS](getting-started/reverse-proxy.md) or [Private Access & Tunnels](getting-started/private-access.md)
- **Operate routes and media nodes** — [User Guide](user-guide/overview.md)
- **Use an AI agent** — [Review, set up and resolve issues](ai/overview.md)
- **Automate an installation** — [API Automation](api/overview.md)

## Coming in 26.4.2

**Preview only.** Stable remains v26.4.1. Read the [draft release notes](changelog.md#2642-preview-unreleased) for changes to Signal, route forwarding, OBS Desk, AI access, playlist playback and Library storage.

Moving from v26.4.1 changes the database one way. Use the [upgrade preview](getting-started/upgrade-26.4.2.md) to plan downtime and a cold restore. Wait for the release announcement before running the upgrade.

The walkthrough below shows an earlier layout. The 26.4.2 preview includes these changes.

- a new design named **Signal**, the default look: a menu at the top, **System health**, color themes, and routes drawn as lines from the sources to every output. The **Signal look** switch brings the Classic look with the side menu back;
- a short form for a new route with a backup checkbox and **Pull from URL**, and a route page with one **Sources** list;
- the page stays open with its last data when the connection drops, and turns gray until the server answers again;
- a proposed option to turn off automatic [encoder details](getting-started/first-stream.md#create-an-rtmp-route) after route creation and a new **Add output** dialog;
- a proposed [playlist layout](user-guide/routes.md#playlist-programming) with timing and scheduling above the queue and an inline form on phones;
- live Monitor video, output preview and recordings for routes on private nodes;
- the **Private node** choice in Add Node, the node forwarding port and GPU encoding. See [Private Media Nodes](getting-started/private-nodes.md).

<video controls muted playsinline width="100%">
  <source src="videos/user-guide/v2642-overview.webm" type="video/webm">
</video>

## New in 26.4.1

Read the [release notes](changelog.md) and [upgrade guide](getting-started/upgrade-26.4.1.md) before updating an existing installation or custom API clients. 26.4.1 changes how a media node declares its capabilities and reachability, so upgrade the control plane and every node together. Pin `@fluxomni/api-client@26.4.1` when you automate this release. The [sizing guide](getting-started/sizing.md) uses measurements to explain the different costs of empty routes, live inputs, and multiple outputs.

## Documentation Sections

- [Quick Start](getting-started/quick-start.md) — install Fluxomni
- [First Stream](getting-started/first-stream.md) — create your first route, publish a stream, check playback, and back up your setup
- [Deployment](deployment/overview.md) — cloud provider guides and server setup
- [User Guide](user-guide/overview.md) — operate the Control Surface, including Routes, System health, Fleet, and settings
- [Configuration](getting-started/configuration.md) — configure access, networking, and runtime variables
- [Monitoring](getting-started/monitoring.md), [Backup & Restore](getting-started/backup.md), and [Troubleshooting](getting-started/troubleshooting.md) — maintain an installation
- [Scenarios](scenarios/README.md) — choose a guided deployment pattern
- [API Automation](api/overview.md) — session authentication, raw GraphQL, the TypeScript client, subscriptions, errors, and workflow examples
- [Changelog](changelog.md) and [Roadmap](roadmap.md) — product updates and direction

## Release Channels

- `latest`: newest stable release
- `vYY.Q.N`: canonical public stable release tag
- `vX.Y.Z`: core image tag, accepted for direct image pinning
- `edge`: latest successful publish from `main`. It upgrades the database one way; see [Edge builds change the database](getting-started/quick-start.md#edge-builds-change-the-database).

## Support

- Report issues in the [self-host repository issue tracker](https://github.com/fluxomnia-systems/fluxomni-selfhost/issues)
