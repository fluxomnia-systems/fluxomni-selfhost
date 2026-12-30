# OBS Desk

Use OBS Desk to prepare a photo or video from the Fluxomni Library, put it on air and return to your presenter scene. You can do this while streaming or recording. OBS controls the stream and recording.

## Add the dock to OBS

In 26.4.2, sign in to Fluxomni and open **Settings → Connected apps**. In the **OBS Desk** card, select **Copy** to copy the dock URL. **Open OBS Desk** opens the same URL in a browser tab; it does not add the dock to OBS.

If your build supports OBS Desk but does not show the card, add `/obs-desk` to your Fluxomni web address, for example `https://stream.example.com/obs-desk`. Use HTTPS for a remote server. If Fluxomni runs on the OBS computer, you can also use HTTP on `localhost` or `127.0.0.1` with the frontend port.

1. In OBS, open **Tools → WebSocket Server Settings**. Enable the server, keep authentication on and note the port and password. OBS Studio 28 and later include [WebSocket support](https://obsproject.com/kb/remote-control-guide).
2. Open **Docks → Custom Browser Docks**. Name the dock **Fluxomni** and paste the full dock URL. Select **Apply** and close the dialog.
3. Sign in to Fluxomni inside the dock. Use the same account you use for the Library.
4. In **Connect to OBS**, enter the local WebSocket port (usually `4455`) and the OBS WebSocket password. Select **Connect locally**.

The dock connects directly to OBS on this computer. You do not need a relay or a public WebSocket port. Only enter the password on a Fluxomni site you trust.

![OBS Desk in OBS with a selected Route, collapsed Show branding, a prepared video in the preview and layout controls](../images/user-guide/obs-desk.png)

## Rehearse a cue

Try this off air first. In [Artifacts](artifacts.md), upload a JPEG, PNG or WebP image and a video. Check that your account can read both files.

1. In OBS, put your presenter scene on **Program**. The dock uses this scene as **Studio**, the scene you return to.
2. In the dock, choose **Split** and the **Presentation** preset. Search the Library and select **Prepare** on a photo. Check the dock preview. Program should still show your presenter.
3. Select **Take**. Program now shows the presenter and photo together.
4. Select **Return** to restore the presenter scene.
5. Choose **Fullscreen** and prepare a video. The opening frame stays paused until **Take**. Select **Return when the clip ends** for automatic return, or select **Return** yourself during playback.

For a narrated clip, leave **Mute during video** set to **Keep studio audio**. To silence a presenter microphone during a clip, choose that input. Check the OBS mixer before going live.

### Studio Mode and manual scene changes

**Studio** in the dock is your return scene. **Studio Mode** in OBS gives you separate Preview and Program views. With Studio Mode on, Prepare sends the composed shot to OBS Preview. Use the dock's **Take** to put it on Program.

If you change Preview manually, prepare the cue again before Take. If you switch Program in OBS, the dock stops automatic control of the previous shot. Check the mixer, switch back to the original presenter scene and prepare again. To use a different presenter scene, finish the current cue with Return before switching.

## Set the look for a show

Expand **Show branding** above the layout buttons. Choose **Background** or **Logo**, then select **Use** on a Library image. Operators and admins can save changes. Each choice saves immediately to your Fluxomni account and applies across all five Split layouts. Remove an image with **×**. Fullscreen stays free of branding.

Choose **Presentation**, **Balanced**, **Presenter focus**, **Picture-in-picture** or **Portrait**. After preparing a Split cue, adjust framing for the presenter and media separately. **Save preset** saves framing for that layout. **Revert** restores saved framing and leaves branding unchanged.

Enable **Show played** to mark files after a successful Take. Prepare alone leaves them unmarked. Use the checkbox beside a file to correct a mark. **Reset played** clears all marks, including files outside the current search. Marks stay in this browser profile for your account on this Fluxomni site.

## Stream to a Route

You can rehearse or record without applying a Route. To stream, first [create a Route](routes.md) with an enabled RTMP push source.

1. Stop streaming and recording. Check the active OBS profile and the Route's downstream outputs.
2. In **Fluxomni Route**, choose the Route and its RTMP source. Select **Apply to OBS**. This replaces the stream service, server and key in the active OBS profile.
3. Select **Start Streaming** in OBS. **Receiving** means Fluxomni sees the incoming stream. Open the selected Route from the dock to check individual destinations.

For manual setup or a different protocol, see [First Stream](../getting-started/first-stream.md#publish-from-obs).

## Reconnect and troubleshoot

- **Sign-in after a restart.** On a trusted computer, select **Keep me signed in on this device** at local sign-in. The server session can still expire.
- **OBS connection after a restart.** Select **Remember on this device** when connecting. The OBS password stays in this browser profile after Fluxomni sign-out. Use **Forget OBS connection** in the dock’s OBS settings to remove it.
- **No connection.** Check the local WebSocket port and password. If the dock URL does not load, check the frontend address and [HTTPS configuration](../getting-started/reverse-proxy.md).
- **Missing media or an expired link.** Check file access in Artifacts and prepare the file again. OBS needs to reach the Fluxomni frontend to load the media.
