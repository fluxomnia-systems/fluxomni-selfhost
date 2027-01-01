# First Stream

Use this tutorial after [installing Fluxomni](quick-start.md) to create a protected operator account, accept one RTMP stream, send it to one destination, and confirm that it is live.

## Before you begin

You need a running single-host installation and an encoder that can publish RTMP, such as OBS or FFmpeg. Open `/routes` locally or through a private connection.

This tutorial uses the default single-host media node. If you are deploying behind a domain or reverse proxy, configure the public host values first so generated ingest and playback URLs are usable. See [Configuration](configuration.md) and [Reverse Proxy & TLS](reverse-proxy.md).

## Create the first operator account

If the [installer created the first Admin](quick-start.md#first-admin-on-supported-builds), sign in as `admin` with the password you supplied. Verify that a private browser window requires sign-in before opening access over HTTPS. For browser OIDC, use your configured issuer.

On v26.4.1 and older builds with local sign-in, an **Open shell** gives anyone who can reach the UI Admin access. Keep the UI and API private. If you already see a sign-in screen, use your existing account. Otherwise:

1. Open **Settings → Users**. On a narrow screen, tap **Menu**, open **Settings**, then tap the current section title (**Switch section**) and choose **Users**.
2. Enter a username, optional display name, and a strong password.
3. Select **Create user**.

The first saved user becomes an Admin and enables named-user sign-in. Save the credentials in your password manager. In a private browser window, check that opening `/routes` requires sign-in and that you can sign in as Admin. Only then allow other devices to connect over HTTPS. For details about accounts and roles, see [Settings](../user-guide/settings.md#users).

## Create an RTMP route

1. Open **Routes** and select **+ New Route**. On a narrow screen, tap **+** (**Create route**). If the list is empty, you can also select **Create Route** under **Create your first route**.
2. Enter a name, such as `Main broadcast`.
3. Under **Video comes by**, keep **RTMP**.
4. Keep **Switch to a backup when the signal is lost** on if you have a second encoder. Clear it for a single encoder.
5. Select **Create route**.

![The New route form](../images/user-guide/create-route.jpg)

In 26.4.2, encoder details still open by default after you create the route. To skip the dialog, turn off **Settings → General → This browser → Show encoder details after creating a route**. The change applies immediately in this browser only. The browser saves your choice locally unless storage is blocked. To open the details manually, select **Encoder setup** in the **Route created** notice once the route card appears and you can edit it.

Use **Copy address** for the **Publish address** and **Copy key** for the **Stream key**. The key stays hidden unless you select **Show key**. Select **Done** when finished. If the address is not ready, check that the route has a media node.

To copy the full publish URL later, open the route page. Under **Sources**, select the primary source name, then select **Copy** beside its URL. On the route card in **Routes**, you can also use **Route actions → Copy Primary publish URL**. You can copy it while the key is hidden.

## Publish from OBS

For RTMP, you can use [OBS Desk](../user-guide/obs-desk.md#stream-to-a-route) to apply the Route to your OBS profile and monitor the incoming stream. To enter the settings manually, follow the steps below.

For SRT or WebRTC, create the route with that protocol and copy the full primary publish URL as described above. Keep any nonstandard port. If the URL is unavailable, check the media node assignment.

### RTMP

In OBS, open **Settings → Stream** and select **Service: Custom**. From **Encoder setup**, paste the **Publish address** into **Server** and the **Stream key** into **Stream Key**. If you copied the full RTMP URL instead, split it at the final `/`:

- Copied URL: `rtmp://media.example.com:1935/live/pk_example`
- **Server**: `rtmp://media.example.com:1935/live`
- **Stream Key**: `pk_example`

Use H.264 video and AAC audio, select **Apply**, then **Start Streaming**.

### SRT

In **Settings → Stream**, select **Service: Custom**, paste the **complete copied SRT URL** into **Server**, and leave **Stream Key** empty. Keep the `streamid` and any latency or passphrase parameters unchanged. OBS connects in caller mode by default.

Use H.264 video and AAC audio, select **Apply**, then **Start Streaming**. See the official [OBS SRT streaming guide](https://obsproject.com/kb/srt-protocol-streaming-guide).

### WebRTC / WHIP

In **Settings → Stream**, select **Service: WHIP** and paste the **complete copied HTTP WHIP URL** into **Server**, for example:

```text
http://media.example.com:8003/rtc/v1/whip/?app=live&stream=pk_example
```

Leave **Bearer Token** empty: Fluxomni includes the publishing credential in the URL's `stream` parameter. Use H.264 video and Opus audio, select **Apply**, then **Start Streaming**.

Choose **WHIP**, not **Custom**: pasting this HTTP URL into Custom leaves OBS using RTMP and causes a handshake failure. If WHIP is missing, use an OBS build that supports it. See the official [OBS WHIP streaming guide](https://obsproject.com/kb/whip-streaming-guide).

WHIP requires a media node with public gateway support. Both signaling TCP (default `8003`) and RTC media UDP (default `8000`) must be reachable from OBS, and the node must advertise a reachable ICE candidate. Use your deployment's actual ports; access to the web UI alone does not mean that media ports are reachable.

### Confirm publishing

The source should become live and the route monitor should show your media. If OBS reports **Failed to connect to server**, check the selected service, copied address, and reachable protocol ports. Keep publish URLs private: they authorize publishing to the route. For other encoders, use the same copied endpoint with the matching publishing protocol. See [Troubleshooting](troubleshooting.md).

## Add one output

1. On the route page, find **Outputs** and select **+ Add output**.
2. Choose the platform, such as **YouTube**. Choose **Custom** to paste a full destination URL.
3. Paste the stream key supplied by your streaming platform. Optionally change the label.
4. Select **Add destination**.
5. Turn on the switch of the new output.

A new output starts disabled. An enabled platform destination can begin receiving the stream as soon as the encoder publishes. Confirm the selected destination and its stream key before you enable it.

![The route page after an output has been added](../images/user-guide/flows/add-output-4-added.jpg)

Fluxomni supports RTMP/RTMPS, SRT, Icecast, and local recording destinations. Use an RTMP or RTMPS destination for a typical streaming platform.

## Verify the stream

Check the following before using the route in production:

- The route header shows **LIVE**. **Running** means the route carries media but no output is live yet.
- The **Monitor** panel shows the expected stream.
- The destination has received the expected stream.
- [System health](../user-guide/attention.md) has no active critical issue for the route or its media node.

The [Routes guide](../user-guide/routes.md) explains the route page, output states, preview, playlists, and route-level alerts in more detail.

## Protect your configuration

Create a backup after this first successful stream. From the install directory, stop the stack, archive `data/` and `.env`, then start the stack again as described in [Backup & Restore](backup.md).

## Next steps

- [First Playlist](first-playlist.md) — run a channel from video files without an encoder
- [Routes](../user-guide/routes.md) — add backups, playlists, and more outputs
- [Reverse Proxy & TLS](reverse-proxy.md) — serve the operator UI securely on a domain
- [Monitoring](monitoring.md) — monitor route and media-node health
- [Backup & Restore](backup.md) — set up regular backups
