# Private Media Nodes

A private media node has no public address. It can run at home, in an office or behind NAT. It opens one outgoing connection to the control plane, so you do not open any port on its network.

## Before you start

1. [Open the control port](quick-start.md#open-the-control-port) on the control-plane host.
2. Make sure the node can reach the control plane over HTTPS. The join code is accepted only over HTTPS.
3. Allow outgoing connections from the node to your streaming destinations.

## Add the node

Open Fleet → Add Node, enter the node ID and name, and leave the public media host empty. In the release after v26.4.1, select **Private node** as well. Then generate the join command and run it on the node.

The node must run the same release as the control plane. In v26.4.1, select that release in the form. Later releases fill it in from the running control plane.

## What works

| Function | On a private node |
| -------- | ----------------- |
| File and playlist routes | Yes. Pin the route to the node in **Advanced routing**. |
| Pulling a source from a URL | Yes, when the node can reach the source. |
| Custom outputs, such as RTMP to a platform | Yes. The node sends them directly. |
| Live publishing from OBS or another encoder | No. Publishers cannot reach the node. Use a public node. |
| Preview in the browser | No. The control plane cannot fetch media from the node. |
| Playing and downloading recordings | No. The files stay on the node. |
| Output to another route on the same node | Yes. |
| Output to another route on a different node | Only when the receiving node has a private forwarding address that the sending node can reach. |

Preview, recordings and HTTP media relays need a media HTTP host that the control plane can reach, for example through a VPN. See [Private Access](private-access.md).

In v26.4.1, automatic placement can put a live publishing route on a private node. Pin such routes to a public node. Later releases do this check themselves.

## Send processed media to other routes

You can process a playlist on a private node and distribute the result from a public node:

1. Create a receiving route with a publisher source and pin it to the public node.
2. Create the processing route and pin it to the private node.
3. In the processing route, add a **Custom** output with the RTMP publish address of the receiving route.
4. Add your platform outputs to the receiving route.
5. Add a file fallback to the receiving route. It plays when the private node or its network stops. Use a clip with movement, because a still picture can fail to play.

One processing route can feed several receiving routes, for example a horizontal and a vertical one. Set the vertical framing on the Custom output to encode on the private node, or on the platform output to encode on the public node.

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

## Graphics cards

Fluxomni encodes video on the CPU. The `gpu_transcode` capability is only a label that helps you find a node. It does not turn on GPU encoding.

## Next steps

- [Fleet](../user-guide/fleet.md)
- [Media node does not appear in Fleet](troubleshooting.md#media-node-does-not-appear-in-fleet)
