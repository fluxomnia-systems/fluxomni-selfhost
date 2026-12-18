# obs-desk

Release reference: v26.4.1

Scope: edge documentation only; OBS runtime contracts unavailable in self-host

## Provenance

- docs/src/release-manifest.json — SHA-256 2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518
- docs/src/user-guide/obs-desk.md — SHA-256 ad1e08d032763b20861ac98e20c0ecc37c85ea376aee0e61ab2625c58ce184ee
- scripts/generated-version-map.sh — SHA-256 6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4

## Flow

Source: docs/src/user-guide/obs-desk.md

Use OBS Desk to prepare a photo or video from the Fluxomni Library, put it on air and return to your presenter scene. You can do this while streaming or recording. OBS controls the stream and recording.

Source: docs/src/user-guide/obs-desk.md

The dock connects directly to OBS on this computer. You do not need a relay or a public WebSocket port. Only enter the password on a Fluxomni site you trust.

Source: docs/src/user-guide/obs-desk.md

1. Stop streaming and recording. Check the active OBS profile and the Route's downstream outputs.
2. In **Fluxomni Route**, choose the Route and its RTMP source. Select **Apply to OBS**. This replaces the stream service, server and key in the active OBS profile.
3. Select **Start Streaming** in OBS. **Receiving** means Fluxomni sees the incoming stream. Open the selected Route from the dock to check individual destinations.
