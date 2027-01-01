# Private storage metrics

Monitoring is off by default. Add `--observability on` to a normal full or
standalone media-node installation. The same option works on an existing
installation without upgrading or restarting the application. Use the same
account and installation directory as before.

## Enable or disable

Choose the command for your target. For a new media node keep the enrollment
settings from Fleet. These examples use the standard v26.4.2 Linux layout.

```sh
curl -fsSL https://install.fluxomni.io | bash -s -- full --observability on
curl -fsSL https://install.fluxomni.io | bash -s -- media-node --observability on
```

Check the endpoint from the host.

```sh
curl --fail http://127.0.0.1:9817/metrics
```

Use `--observability off` with the same target to remove the monitoring
services. The application, cache and media stay in place. Only one instance
can use port 9817 per host. Disable it before moving the installation or
changing the project name.

Save a trusted copy of the launcher for offline use. For example, run
`bash install.sh full --observability off` or
`bash install.sh media-node --observability off`. This standalone operation
needs local Docker, Python 3, the installed application Compose configuration
and private monitoring state. It verifies the project and installed Compose
files before stopping monitoring. A failed stop retains the record for retry.
Fetching the launcher with curl or upgrading the application still needs network access.

Repeat `on` to reconcile the project. Enable and monitored upgrades fetch
the optional bundle from main by default and verify its digest against the
launcher. If the bundle changes or is unavailable, these operations stop
before changing the installation. Retry with a matching launcher and assets.
Regular upgrades keep the setting and refresh changed monitoring assets
after the application upgrade succeeds.
If the update fails, the launcher tries the previous monitoring configuration.
Check the scrape after recovery. A monitoring failure after a fresh application
install leaves the application installed. Retry `on` after fixing the problem.

## Access and limits

Use a local Docker daemon and a current Docker release (28 or later).
Keep this unauthenticated endpoint on a trusted host. The proxy accepts
only GET /metrics without a query. It has no media mounts. The collector
uses an internal bridge with isolated IPv4 gateway mode and no published
ports. It has no default route. It can still talk to the proxy on that
bridge. The proxy has a normal Docker network for loopback publication.
Docker and the host remain trusted. This does not restrict connections
from the host or guarantee isolation from a privileged network peer.
The scanner uses the same non-root IDs as the media service. It can
read the mounted media, though its code
only reads directory and file metadata. Avoid custom, nested or overlapping
mounts. Use `python3 "$tool/run.py" config` from the installed project to
check the rendered settings, where `tool` points to this reviewed directory.

Scrape every 60 seconds from a local agent. For remote Prometheus, put an
operator-managed HTTPS proxy on a private interface. Require a dedicated
client CA, restrict access to the scraper, verify the server certificate
and allow only GET /metrics. Keep TLS keys outside all media directories.
Never route metrics through the public frontend. The installer does not
open firewall ports, issue certificates or register with any monitoring service.

The collector requests 0.25 CPU and 64 MiB. The proxy requests 0.25 CPU
and 32 MiB. Both have a 16-process limit. Check host cgroup enforcement.
Disk space updates every minute. One worker scans two directory levels at
startup and waits 15 minutes after each scan. It checks a 500,000-entry
budget and a 120-second deadline between entries. Slow filesystem calls
can still block. Scrapes read a cached snapshot.

## Interpret the results

- `fluxomni_storage_allocated_bytes` estimates local allocated blocks by category.
  `relay` and `cache` cover top-level file IDs, including protected files.
  A standalone node reports cache and omits relay.
  `hls` covers SRS playlists and TS segments. `dvr` covers common recording
  extensions. `staging` covers recognized partial uploads, downloads, transfers,
  repairs and temporary processing files. No category means safe to delete.
- `fluxomni_storage_available_bytes` counts space available to the runtime user.
  Each filesystem appears once under its first mount in relay, cache, HLS, DVR order.
- `fluxomni_storage_unknown_or_shared_bytes` is used space minus the last
  attributed blocks on that device, floored at zero. It includes other applications,
  filesystem overhead, unrecognized files and hard links. Symlinks are never
  followed. Concurrent writes, shared extents and quotas can skew estimates.
- Alert on scrape failure, `fluxomni_storage_scan_success` equal to zero or
  `fluxomni_storage_scan_timestamp_seconds` older than 20 minutes. Failed scans omit
  category totals and the residual. Check permissions and directory size.

Use the storage provider's inventory for durable originals. Relay files can be
temporary. Garage or external S3 can hold originals, renders and recordings
together. Local disk use cannot distinguish those objects.

## Optional Core telemetry

The storage profile leaves existing telemetry alone. Stable v26.4.2 sends
both metrics and traces to `FLUXOMNI_OTLP_ENDPOINT` over OTLP/gRPC.
Changing it requires an application restart and can redirect sensitive spans.
Keep any existing destination unless you explicitly plan that change.

[Example receiver](otel.example.yaml) is a separate configuration for an
operator-managed OpenTelemetry Collector Contrib instance. The installer
does not download or start it. Use one receiver per install on an isolated
network shared only with trusted senders and the monitoring agent. Do not
publish the receiver or exporter on the host. The example listens on all
interfaces inside that network and has no authentication. Only use it where
all peers are trusted. For a receiver with the private DNS name `otel`, the
Core endpoint is `http://otel:4317`. Scrape `http://otel:9464/metrics` separately.

The example discards traces, filters five metric names, strips resource and
scope labels and limits outcome and process-kind labels. Check the effect
on existing telemetry before using it. A heartbeat or local file cannot
prove playlist readiness. Use Fleet and the playlist view for those checks.

Tested with the following image.

```text
otel/opentelemetry-collector-contrib:0.167.0@sha256:f563e1c93442c64c14b6922c9ec92ef611b74af509987e17014e685d64f2b8d0
```

Run `python3 -m unittest discover -s observability` from the repository root
with Docker Compose available to test accounting, serving and profile rendering.
