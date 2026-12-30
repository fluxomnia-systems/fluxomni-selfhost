{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "Self-Host OBS Desk guide for 26.4.2, verify the local OBS setup before use",
  "sources": {
    "docs/src/release-manifest.json": "3995ae88395b27f2e2c94933d80e75f3a6a50f88f9f78eefe8d3d2b57517129e",
    "docs/src/user-guide/obs-desk.md": "c1e4de7f3d0c149cd662f4fd362d3ac3261aa2ef1be5871be42d6acb1b350142",
    "scripts/generated-version-map.sh": "4aafa11e49d5e32405b7e452d8a78e571d23a008ab140fb2fe64dd4a79f623da"
  },
  "topic": {
    "guide": {
      "Actions": "Prepare a clip off air, then use Take and Return.",
      "Inspect": "Check the local port, presenter scene and active OBS profile.",
      "Prerequisites": "OBS WebSocket authentication and Library access.",
      "Purpose": "Rehearse a cue in OBS Desk",
      "Recovery": "Check the dock URL and local connection. Prepare again after a manual preview change.",
      "Verify": "Confirm Program returns to the presenter and check the mixer."
    },
    "scope": "Self-Host OBS Desk guide for 26.4.2, verify the local OBS setup before use",
    "sections": [
      {
        "heading": "## Add the dock to OBS",
        "source": "docs/src/user-guide/obs-desk.md"
      },
      {
        "heading": "## Rehearse a cue",
        "source": "docs/src/user-guide/obs-desk.md"
      },
      {
        "heading": "## Reconnect and troubleshoot",
        "source": "docs/src/user-guide/obs-desk.md"
      },
      {
        "heading": "## Stream to a Route",
        "source": "docs/src/user-guide/obs-desk.md"
      }
    ],
    "sources": [
      "docs/src/user-guide/obs-desk.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.2"
  },
  "version": "v26.4.2"
}

- **Purpose** — Rehearse a cue in OBS Desk
- **Prerequisites** — OBS WebSocket authentication and Library access.
- **Inspect** — Check the local port, presenter scene and active OBS profile.
- **Actions** — Prepare a clip off air, then use Take and Return.
- **Verify** — Confirm Program returns to the presenter and check the mixer.
- **Recovery** — Check the dock URL and local connection. Prepare again after a manual preview change.

Source: docs/src/user-guide/obs-desk.md

## Add the dock to OBS

In 26.4.2, sign in to Fluxomni and open **Settings → Connected apps**. In the **OBS Desk** card, select **Copy** to copy the dock URL. **Open OBS Desk** opens the same URL in a browser tab; it does not add the dock to OBS.

If your build supports OBS Desk but does not show the card, add `/obs-desk` to your Fluxomni web address, for example `https://stream.example.com/obs-desk`. Use HTTPS for a remote server. If Fluxomni runs on the OBS computer, you can also use HTTP on `localhost` or `127.0.0.1` with the frontend port.

1. In OBS, open **Tools → WebSocket Server Settings**. Enable the server, keep authentication on and note the port and password. OBS Studio 28 and later include [WebSocket support](https://obsproject.com/kb/remote-control-guide).
2. Open **Docks → Custom Browser Docks**. Name the dock **Fluxomni** and paste the full dock URL. Select **Apply** and close the dialog.
3. Sign in to Fluxomni inside the dock. Use the same account you use for the Library.
4. In **Connect to OBS**, enter the local WebSocket port (usually `4455`) and the OBS WebSocket password. Select **Connect locally**.

The dock connects directly to OBS on this computer. You do not need a relay or a public WebSocket port. Only enter the password on a Fluxomni site you trust.

Source: docs/src/user-guide/obs-desk.md

## Rehearse a cue

Try this off air first. In [Artifacts](../user-guide/artifacts.md), upload a JPEG, PNG or WebP image and a video. Check that your account can read both files.

1. In OBS, put your presenter scene on **Program**. The dock uses this scene as **Studio**, the scene you return to.
2. In the dock, choose **Split** and the **Presentation** preset. Search the Library and select **Prepare** on a photo. Check the dock preview. Program should still show your presenter.
3. Select **Take**. Program now shows the presenter and photo together.
4. Select **Return** to restore the presenter scene.
5. Choose **Fullscreen** and prepare a video. The opening frame stays paused until **Take**. Select **Return when the clip ends** for automatic return, or select **Return** yourself during playback.

For a narrated clip, leave **Mute during video** set to **Keep studio audio**. To silence a presenter microphone during a clip, choose that input. Check the OBS mixer before going live.

### Studio Mode and manual scene changes

**Studio** in the dock is your return scene. **Studio Mode** in OBS gives you separate Preview and Program views. With Studio Mode on, Prepare sends the composed shot to OBS Preview. Use the dock's **Take** to put it on Program.

If you change Preview manually, prepare the cue again before Take. If you switch Program in OBS, the dock stops automatic control of the previous shot. Check the mixer, switch back to the original presenter scene and prepare again. To use a different presenter scene, finish the current cue with Return before switching.

Source: docs/src/user-guide/obs-desk.md

## Reconnect and troubleshoot

- **Sign-in after a restart.** On a trusted computer, select **Keep me signed in on this device** at local sign-in. The server session can still expire.
- **OBS connection after a restart.** Select **Remember on this device** when connecting. The OBS password stays in this browser profile after Fluxomni sign-out. Use **Forget OBS connection** in the dock’s OBS settings to remove it.
- **No connection.** Check the local WebSocket port and password. If the dock URL does not load, check the frontend address and [HTTPS configuration](../getting-started/reverse-proxy.md).
- **Missing media or an expired link.** Check file access in Artifacts and prepare the file again. OBS needs to reach the Fluxomni frontend to load the media.

Source: docs/src/user-guide/obs-desk.md

## Stream to a Route

You can rehearse or record without applying a Route. To stream, first [create a Route](../user-guide/routes.md) with an enabled RTMP push source.

1. Stop streaming and recording. Check the active OBS profile and the Route's downstream outputs.
2. In **Fluxomni Route**, choose the Route and its RTMP source. Select **Apply to OBS**. This replaces the stream service, server and key in the active OBS profile.
3. Select **Start Streaming** in OBS. **Receiving** means Fluxomni sees the incoming stream. Open the selected Route from the dock to check individual destinations.

For manual setup or a different protocol, see [First Stream](../getting-started/first-stream.md#publish-from-obs).
