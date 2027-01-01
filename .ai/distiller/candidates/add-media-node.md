{
  "generator": "29e5341b2a41bb7f97a951987ef2fa24e528c1c4d92ad93966c356ed7635f97f",
  "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
  "sources": {
    "docs/src/getting-started/private-nodes.md": "fb870ce4da1e72b0aa470d2b9ddd950c587ce9c97955d666d70c312404d19751",
    "docs/src/getting-started/quick-start.md": "1c94db65c965cec4f2dec9b4193a021fd76eb3f96a5f3322d965d0cc7d39d1ea",
    "docs/src/getting-started/troubleshooting.md": "d4c839f1ab02301fa3373615985a0087a920cd3ace39d813ff3ed3d732184508",
    "docs/src/release-manifest.json": "3b9c49c6b66ef831e93fa3dc516ee33f426fd8c2d8781f489fbc44e60dd194d3",
    "scripts/generated-version-map.sh": "03ec8709adccee4c439d16cb88064b41976483a24bac22afda368876afbea543"
  },
  "topic": {
    "guide": {
      "Actions": "Stop all routes, open the control port, then run the join command from Fleet on the node host.",
      "Inspect": "Check the release of the control plane, active routes and whether the control port is open.",
      "Prerequisites": "Admin access to Fleet, a trusted HTTPS address of the control plane and shell access to both hosts.",
      "Purpose": "Add a media node on another machine",
      "Recovery": "If the control port is blocked, open it and run the same join command again. Keep the saved node credential.",
      "Verify": "Confirm that the node is connected and healthy in Fleet before you place routes on it."
    },
    "scope": "checkout docs; verify running installation version before applying changes; public schema pinned to release where listed",
    "sections": [
      {
        "heading": "### Open the control port",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "heading": "### Fleet enrollment",
        "source": "docs/src/getting-started/quick-start.md"
      },
      {
        "heading": "## Add the node",
        "source": "docs/src/getting-started/private-nodes.md"
      },
      {
        "heading": "## What works",
        "source": "docs/src/getting-started/private-nodes.md"
      },
      {
        "heading": "## Send processed media to other routes",
        "source": "docs/src/getting-started/private-nodes.md"
      },
      {
        "heading": "## GPU encoding",
        "source": "docs/src/getting-started/private-nodes.md"
      },
      {
        "heading": "## Media Node Does Not Appear in Fleet",
        "source": "docs/src/getting-started/troubleshooting.md"
      },
      {
        "heading": "## An Output to Another Route Does Not Start",
        "source": "docs/src/getting-started/troubleshooting.md"
      }
    ],
    "sources": [
      "docs/src/getting-started/quick-start.md",
      "docs/src/getting-started/private-nodes.md",
      "docs/src/getting-started/troubleshooting.md",
      "docs/src/release-manifest.json",
      "scripts/generated-version-map.sh"
    ],
    "version": "v26.4.2"
  },
  "version": "v26.4.2"
}

- **Purpose** — Add a media node on another machine
- **Prerequisites** — Admin access to Fleet, a trusted HTTPS address of the control plane and shell access to both hosts.
- **Inspect** — Check the release of the control plane, active routes and whether the control port is open.
- **Actions** — Stop all routes, open the control port, then run the join command from Fleet on the node host.
- **Verify** — Confirm that the node is connected and healthy in Fleet before you place routes on it.
- **Recovery** — If the control port is blocked, open it and run the same join command again. Keep the saved node credential.

Source: docs/src/getting-started/quick-start.md

### Open the control port

A new node opens a TLS connection to the control plane on TCP port 50052. By default this port listens on localhost only, so nodes on other machines cannot connect. Open it before you create a join command.

On the control-plane host, stop all routes and run:

```bash
curl -fsSL https://install.fluxomni.io | bash -s -- full --external-nodes on
```

- For a new install, the same option opens the port from the start. Set `FLUXOMNI_PUBLIC_HOST` to the address the nodes will use, because the installer creates the control certificate for that address.
- An existing install keeps its version and data. The command restarts only the control plane. It refuses to continue while routes are active.
- The command also stops when the control certificate does not cover `FLUXOMNI_PUBLIC_HOST`. See [Changing the control certificate host](../getting-started/quick-start.md#changing-the-control-certificate-host).
- `--external-nodes off` closes the port again. Remote nodes then lose their connection.

Allow TCP port 50052 in the host firewall and in the cloud firewall. Allow only the addresses of your nodes when you know them. Docker can bypass `ufw` rules for published ports, so prefer the cloud firewall.

Check the port from the machine that will run the node:

```bash
openssl s_client -connect control.example.com:50052 </dev/null 2>/dev/null | grep -c 'BEGIN CERTIFICATE'
```

`1` means the port answers with a certificate. `0` means a firewall or the localhost setting blocks it. On the control-plane host, `fluxomnictl doctor` from the CLI release after v0.1.0 also shows whether the port is open for other machines.

To keep the port off the public internet, use [private access](../getting-started/private-access.md) instead of this option.

Source: docs/src/getting-started/quick-start.md

### Fleet enrollment

Open Fleet → Add Node as an Admin and choose the node ID and name. You can open
Fleet over HTTP, but the remote installer needs HTTPS to redeem the join code.
If the form prefills an HTTP address, **Generate join command** stays disabled.
In **Enrollment URL**, enter the control plane's trusted HTTPS address with
`/api/node-enrollment/redeem`, for example
`https://control.example.com/api/node-enrollment/redeem`. Use an address the new
node can reach.

The control-plane RPC address is separate. The node uses it for its TLS
connection after enrollment. Select **Generate join command**, then copy the
command and run it on the remote node host.

The command contains a fifteen-minute, single-use enrollment code. The installer creates and saves a machine credential before redeeming the code over verified HTTPS. The control plane stores its hash; the machine secret never passes through the browser.

The enrollment HTTPS origin and outbound control endpoint must be reachable from the node. Their certificates must match their hostnames. Fleet includes the control listener certificate as a pin. Advanced settings can use a stable issuing CA instead. Update the saved trust file when a pinned certificate is renewed. Use the separate enrollment HTTPS CA field for a private HTTPS origin.

From 26.4.2, the node installer checks the control port before it uses the code. If the port is blocked, open it and run the same command again within the fifteen minutes.

A VPN, public node address and inbound node control port are optional. Leave the public host and HTTP relay host empty for a private node with no published ports. Configure media hosts only when publishers, viewers or HTTP relays need them. See [Private Media Nodes](../getting-started/private-nodes.md) for what works without them.

Fleet distinguishes a consumed code from a connected node. After redemption, the existing outbound TLS handshake completes registration. Codes can be cancelled in Add Node, and expired codes can be replaced before successful enrollment.

The installer keeps credentials in owner-only `node-secrets/` under `~/fluxomni-media-node` (personal) or `/opt/fluxomni-media-node` (server). Repeating an interrupted installation reuses the saved secret. For a node that already started, follow [Capacity Ledger Upgrades](../getting-started/capacity-upgrades.md) before recreating it; maintenance reruns do not repeat enrollment.

If redemption loses its response, the installer keeps the same credential and confirms it through the outbound control connection. Rerun the original command after an interrupted install. Never delete `node-secrets/` to retry.

Source: docs/src/getting-started/private-nodes.md

## Add the node

Open Fleet → Add Node, enter the node ID and name, and leave the public media host empty. From 26.4.2, select **Private node** as well. Then generate the join command and run it on the node.

The node must run the same release as the control plane. In v26.4.1, select that release in the form. From 26.4.2, the form fills it in from the running control plane.

Source: docs/src/getting-started/private-nodes.md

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
| Output to another route on a different node | Yes, when the receiving node has an open [Node forwarding port](../getting-started/private-nodes.md#node-forwarding-port). |

From 26.4.2, the Monitor shows the label **Via server** while it plays such a route. Update the media node together with the control plane. An older node shows a text that it must be updated. One control plane allows 8 open previews from private nodes. The Monitor and the output preview share this limit. An output preview can use up to 20 Mbit/s and stops after 30 minutes. A browser that cannot play this video shows a text about it. In edge builds after 26.4.2 this text names iOS 17.1 as the oldest iPhone system that plays it and says to open the route on a computer.

One control plane also allows 8 open recording transfers from private nodes. All recording transfers of one node share up to 20 Mbit/s.

Copying recordings to object storage and HTTP media relays need a media HTTP host that the control plane can reach, for example through a VPN. See [Private Access](../getting-started/private-access.md).

In v26.4.1, automatic placement can put a live publishing route on a private node. Pin such routes to a public node. From 26.4.2, placement does this check itself.

Source: docs/src/getting-started/private-nodes.md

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

Source: docs/src/getting-started/private-nodes.md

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

Source: docs/src/getting-started/troubleshooting.md

## Media Node Does Not Appear in Fleet

If the Control Surface loads but a standalone node does not appear under `/fleet`, check the media-node logs:

```bash
cd ~/fluxomni-media-node
docker compose logs -f media-node
```

Look for a successful `Registered media node with control plane` message.
If it never appears, verify:

- `FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT` uses HTTPS and is reachable from the node.
- Its hostname matches the server certificate and its CA is trusted.
- `node-secrets/credential` and the identity metadata remain present and readable by the node.
- Fleet shows the expected node ID and a consumed enrollment code.
- No inbound node control port is required. Public media settings do not affect admission.

### The join code is used, but no node is connected

The node reached the HTTPS address and used its code, but it cannot open the control connection. The usual cause is the control port, which listens on localhost by default.

1. On the control-plane host, [open the control port](../getting-started/quick-start.md#open-the-control-port) and allow it in the firewall.
2. On the node, run the reachability check from the same section.
3. Run the same join command again on the node. You do not need a new code, because the installer saved the credential of the node.

### Other enrollment problems

If an enrollment response was lost, rerun the original command. If its first redemption expired or was cancelled, generate a new code for the same node and retain the saved credential. An already committed code can only confirm that same hash.

For a running installation, use the [standalone maintenance mode](../getting-started/capacity-upgrades.md) before recreating containers. A changed node ID or control endpoint cannot reuse another saved identity directory.

If the machine credential is permanently lost or damaged, stop the node and follow [Rotate or recover a node credential](../getting-started/quick-start.md#rotate-or-recover-a-node-credential). Revocation and recovery do not release reserved capacity or clear uncertain execution ownership.

Source: docs/src/getting-started/troubleshooting.md

## An Output to Another Route Does Not Start

An output of the type **Another route** starts only when the sending node can reach the receiving node on a private address. Two routes on the same node always work.

- Pin both routes to the same node, or
- replace the output with a **Custom** output that uses the RTMP publish address of the receiving route. The receiving route must be on a node with public ingest.

In v26.4.1 the output only shows **Idle**. From 26.4.2, it shows the reason. See [Private Media Nodes](../getting-started/private-nodes.md#send-processed-media-to-other-routes).
