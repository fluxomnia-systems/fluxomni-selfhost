# Private storage metrics

This optional profile works with a standard full Linux installation of v26.4.2.
Keep the installed release files and images. Copy this whole directory from one
reviewed revision to a stable location outside the installer directory. The
installer does not download, start or update the collector. No host agent is required.

## Start and stop

Run as the operator who manages the local Docker Compose project, from its
installation directory. Use the same Compose environment as the installer.
Check that the proposed mounts point to the expected local directories and
cache volume. Do not use custom storage layouts or nested mounts.

```sh
tool=/path/to/observability
chmod 0644 "$tool/collector.py"
python3 "$tool/run.py" config
python3 "$tool/run.py" up
curl --fail --retry 5 --retry-connrefused http://127.0.0.1:9817/metrics
```

Only the script needs to be readable by the runtime user. Keep existing data
permissions. The launcher reads the local Compose configuration in memory.
It starts the observability profile in a separate project with the same
non-root UID and GID. It mounts only the script, control-plane videos, node
DVR and SRS directories and the existing node cache, all read-only.
The container can read media. The code only inspects directory and file metadata.

To roll back, run `python3 "$tool/run.py" down` before moving directories,
changing the project name or removing the installation. The external cache
stays in place. After an installer rerun, check the mounts and run `up` again
if the layout or the collector changed. This recreates only the collector.

## Scrape privately

The endpoint has no authentication. Keep the loopback binding on a trusted
host with a current Docker release. Allow no external access to the container
network. For a remote scraper use an authenticated tunnel or a private reverse
proxy that allows only GET /metrics, verifies client certificates, limits
requests and accepts traffic only from the scraper. Verify the server certificate
and hostname. Never route this path through the public frontend.

Use a 60-second scrape interval. The container requests limits of 0.25 CPU,
64 MiB and 16 processes. Check that the Docker host enforces cgroup limits.
Disk space updates every minute. A single worker scans two directory levels
at startup and waits 15 minutes after each scan. It stops after 500,000 entries
or 120 seconds between entry checks. Slow filesystem calls can still block.
Scrapes read a cached snapshot.

## Interpret the results

- `fluxomni_storage_allocated_bytes` estimates local allocated blocks by category.
  `relay` and `cache` cover top-level file IDs, including protected files.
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
together. Local disk use cannot distinguish those objects. Use existing Core
OTLP signals such as `fluxomni.node.heartbeat_interval_seconds` and
`fluxomni.manifest_sync.request_total` for service activity. Check playlist
readiness in Fluxomni. File presence cannot establish playback health.

Run `python3 -m unittest discover -s observability` from the repository root
with Docker Compose available to test accounting, serving and profile rendering.
