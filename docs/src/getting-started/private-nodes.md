# Private Media Nodes

A private media node has no public address. It can run at home, in an office or behind NAT. It opens one outgoing connection to the control plane, so you do not open any port on its network.

## Before you start

1. [Open the control port](quick-start.md#open-the-control-port) on the control-plane host.
2. Make sure the node can reach the control plane over HTTPS. The join code is accepted only over HTTPS.
3. Allow outgoing connections from the node to your streaming destinations.

## Add the node

Open Fleet → Add Node, enter the node ID and name, and leave the public media host empty. From 26.4.2, select **Private node** as well. Then generate the join command and run it on the node.

The node must run the same release as the control plane. In v26.4.1, select that release in the form. From 26.4.2, the form fills it in from the running control plane.

## What works

| Function | On a private node |
| -------- | ----------------- |
| File and playlist routes | Yes. Pin the route to the node with **Runs on** under **More settings** in the route form. |
| Pulling a source from a URL | Yes, when the node can reach the source. |
| Custom outputs, such as RTMP to a platform | Yes. The node sends them directly. |
| Live publishing from OBS or another encoder | No. Publishers cannot reach the node. Use a public node. |
| Monitor on the route page and output preview | From 26.4.2, yes. The control plane gets the video from the node over the node's own connection. In v26.4.1, no. |
| Playing and downloading recordings | From 26.4.2, yes. The node sends the file over its own connection. In v26.4.1, no. |
| Copying a recording to object storage (**Preserve to library**) | No. This needs a node with a media HTTP host. |
| Output to another route on the same node | Yes. |
| Output to another route on a different node | Yes, when the receiving node has an open [Node forwarding port](#node-forwarding-port). |

From 26.4.2, the Monitor shows the label **Via server** while it plays such a route. Update the media node together with the control plane. An older node shows a text that it must be updated. One control plane allows 8 open previews from private nodes. The Monitor and the output preview share this limit. An output preview can use up to 20 Mbit/s and stops after 30 minutes. A browser that cannot play this video shows a text about it. In edge builds after 26.4.2 this text names iOS 17.1 as the oldest iPhone system that plays it and says to open the route on a computer.

One control plane also allows 8 open recording transfers from private nodes. All recording transfers of one node share up to 20 Mbit/s.

Copying recordings to object storage and HTTP media relays need a media HTTP host that the control plane can reach, for example through a VPN. See [Private Access](private-access.md).

In v26.4.1, automatic placement can put a live publishing route on a private node. Pin such routes to a public node. From 26.4.2, placement does this check itself.

## Node forwarding port

> This feature is new in 26.4.2. Releases up to 26.4.1 do not have it.

With this port, a private node sends a route directly to a route on a public node. You do not need a VPN and do not copy a publish key.

1. On the **receiving** node, choose a free TCP port, for example 8005. Add this setting to its install or upgrade command, before `bash`:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost/main/install.sh | FLUXOMNI_MEDIA_NODE_FORWARDING_PORT=8005 bash -s -- media-node --capacity-upgrade node --confirm-control-plane-ready
   ```

2. Allow this TCP port in the firewall of your provider.
3. Pin the processing route to the private node and the receiving route to the public node. In the processing route, add an output to the receiving route.

The port is closed by default. The installer saves your choice. Use `FLUXOMNI_MEDIA_NODE_FORWARDING_PORT=off` in the same command to close it.

The receiving node gives its public media host as the address, so `FLUXOMNI_MEDIA_NODE_PUBLIC_HOST` must be a public IP address or a DNS name that points to the node. The port accepts only encrypted connections from a sender that the control plane prepared. Other connections are closed before any media is read.

To use a VPN address instead, set `FLUXOMNI_FORWARDING_PRIVATE_IP` on the receiving node to its private or VPN address, for example the Tailscale address from `100.64.0.0/10`. The node never picks such an address by itself. All senders then use this address and must reach it.

Two private nodes still need a VPN or a shared private network.

## Send processed media to other routes

With a publish key, you can also do this in stable releases. You can process a playlist on a private node and distribute the result from a public node:

1. Create a receiving route with a publisher source and pin it to the public node.
2. Create the processing route and pin it to the private node.
3. In the processing route, add a **Custom** output with the RTMP publish address of the receiving route.
4. Add your platform outputs to the receiving route.
5. Add a file fallback to the receiving route. It plays when the private node or its network stops. Use a clip with movement, because a still picture can fail to play.

One processing route can feed several receiving routes, for example a horizontal and a vertical one. Set the vertical layout on the Custom output to encode on the private node, or on the platform output to encode on the public node.

### Measured limits

These numbers come from one test with the `edge` build on an AMD Ryzen 7 3700X. The source was 1920x1080 at 30 frames per second and 6 Mbit/s. Both nodes ran on the same machine, so internet delay is not included.

| Measurement | Result |
| ----------- | ------ |
| One vertical 720x1280 output | 0.6 to 0.75 of a CPU core on the node that encodes it |
| Upload for two horizontal copies | 12.3 Mbit/s |
| Upload for one horizontal and one vertical copy | 9.5 Mbit/s |
| Added delay of the horizontal copy | under 1 second |
| Switch to the file fallback after the private node stopped | under 4 seconds |

Each Custom output uploads its own copy of the stream. Test your own media and network before a live event.

### After a crash of the private node

A file or playlist route can stay **Pending** when its node restarts after a crash or a power loss. The control plane still waits for proof that the old playback stopped. Starting the playlist again did not help in our test. The receiving routes stay on their file fallback. Watch the processing route after such a restart, and do not rely on automatic recovery for an unattended channel.

The publish address contains the publish key of the receiving route. Treat it as a password.

## GPU encoding

A media node can encode vertical outputs on an NVIDIA GPU. Everything else, such as playlist preparation, stays on the CPU. Outputs with the Program layout copy the video, so a GPU does not change them.

> This feature is new in 26.4.2. Releases up to 26.4.1 encode on the CPU, and the installer refuses `--gpu on` for them.

1. Install the NVIDIA driver on the host. It must include the encoder library, for example `libnvidia-encode` on Ubuntu.
2. Install the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) and configure Docker with it.
3. Add `--gpu on` after `media-node` in the join command from Fleet. For an existing node, add it to the upgrade command:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/fluxomnia-systems/fluxomni-selfhost/main/install.sh | bash -s -- media-node --capacity-upgrade node --confirm-control-plane-ready --gpu on
   ```

The node encodes a short test video when it starts. If the test passes, Fleet shows **GPU transcode** for the node. If it fails, the node log shows the reason and the node uses the CPU. Fix the cause and restart the node to test again.

If the GPU encoder fails later, the CPU encodes the video and the output status shows it. `--gpu off` in the same command turns GPU encoding off.

## Ways to use a private GPU node

A private node with an NVIDIA GPU fits when you own a strong computer but do not want to rent a GPU server. The control plane and a public node can stay on a small server. Here are three common setups.

### Vertical copies of a playlist channel

The channel plays files all day. The GPU computer at home or in the office makes the vertical copies.

1. Add the computer as a private node with `--gpu on`.
2. Create the playlist route and pin it to this node with **Runs on** under **More settings**.
3. Add the TikTok and Instagram outputs. They start with the **Vertical** picture (in 26.4.2 with **Portrait Fit**, which keeps the whole picture), so the GPU encodes them. The node sends them directly to the platforms.
4. Add the horizontal outputs with the **Horizontal** picture (**Original** in 26.4.2). They copy the video and do not use the GPU.

The upload of the private network carries every output. Count about the stream bitrate for each horizontal output and about 3 Mbit/s for each vertical one.

### Encode at home, distribute from a public node

The private network has a small upload, or you want a fallback when it stops.

1. Follow [Send processed media to other routes](#send-processed-media-to-other-routes). Create one receiving route for the horizontal channel and one for the vertical channel.
2. For the vertical channel, set **Vertical** (**Portrait Fit** in 26.4.2) on the Custom output of the processing route. Then the GPU of the private node encodes it once.
3. Put the platform outputs on the receiving routes with the **Horizontal** picture (**Original** in 26.4.2). TikTok and Instagram outputs start with Vertical, so change them to Horizontal on the vertical route. The public node then only copies the video, so a small server is enough.

The private network then uploads one horizontal and one vertical copy. The public node sends them to every platform. When the private node stops, the receiving routes play their file fallback.

### A live source inside the private network

A camera encoder or a media server in the same network gives the stream at a URL.

1. Create a route that pulls the source from this URL and pin it to the private GPU node.
2. Add the outputs as in one of the two setups above.
3. Watch the route in the Monitor. While it plays, it shows **Via server**, because the picture comes through the control plane.

OBS or another encoder cannot publish to a private node. When the source can only publish, send it to a route on a public node. Vertical outputs of that route are encoded on the public node.

### What to check

- Fleet shows **GPU transcode** for the node. Without it the node encodes on the CPU.
- The output status shows when the CPU encodes an output after a GPU failure.
- The GPU encodes vertical outputs only. Playlist preparation stays on the CPU.
- A private node does not copy recordings to object storage. See [What works](#what-works).

## Next steps

- [Fleet](../user-guide/fleet.md)
- [Media node does not appear in Fleet](troubleshooting.md#media-node-does-not-appear-in-fleet)
