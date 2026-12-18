{
  "generator": "7048344ba627598a67edafca9a18bd4684b65aba78539f21b68e398546621ac0",
  "scope": "edge documentation only; OBS runtime contracts unavailable in self-host",
  "sources": {
    "docs/src/release-manifest.json": "2d6612a93c195c4feff5c8f98532eecb1bde435f396a9c39300ef2963f8e7518",
    "docs/src/user-guide/obs-desk.md": "ad1e08d032763b20861ac98e20c0ecc37c85ea376aee0e61ab2625c58ce184ee",
    "scripts/generated-version-map.sh": "6a310fce8b0807062342dad69610755b7a49be815a5a33721df292d3a63ba2d4"
  },
  "topic": {
    "extracts": [
      "Use OBS Desk to",
      "The dock connects directly",
      "Stop streaming and recording."
    ],
    "scope": "edge documentation only; OBS runtime contracts unavailable in self-host",
    "sources": [
      "docs/src/user-guide/obs-desk.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.1"
  },
  "version": "v26.4.1"
}

Source: docs/src/user-guide/obs-desk.md

Use OBS Desk to prepare a photo or video from the Fluxomni Library, put it on air and return to your presenter scene. You can do this while streaming or recording. OBS controls the stream and recording.

Source: docs/src/user-guide/obs-desk.md

The dock connects directly to OBS on this computer. You do not need a relay or a public WebSocket port. Only enter the password on a Fluxomni site you trust.

Source: docs/src/user-guide/obs-desk.md

1. Stop streaming and recording. Check the active OBS profile and the Route's downstream outputs.
2. In **Fluxomni Route**, choose the Route and its RTMP source. Select **Apply to OBS**. This replaces the stream service, server and key in the active OBS profile.
3. Select **Start Streaming** in OBS. **Receiving** means Fluxomni sees the incoming stream. Open the selected Route from the dock to check individual destinations.
