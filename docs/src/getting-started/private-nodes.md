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
5. Add a file fallback to the receiving route. It plays when the private node or its network stops.

Each Custom output uploads one full copy of the stream from the private network. For example, two receiving routes at 6 Mbit/s need about 12 Mbit/s of upload.

The publish address contains the publish key of the receiving route. Treat it as a password.

## Graphics cards

Fluxomni encodes video on the CPU. The `gpu_transcode` capability is only a label that helps you find a node. It does not turn on GPU encoding.

## Next steps

- [Fleet](../user-guide/fleet.md)
- [Media node does not appear in Fleet](troubleshooting.md#media-node-does-not-appear-in-fleet)
