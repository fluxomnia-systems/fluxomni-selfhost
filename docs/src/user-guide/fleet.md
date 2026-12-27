# Fleet

The Fleet page (`/fleet`) lists all media nodes attached to your Fluxomni instance. Use it to check node health, capacity, and cached artifacts.

## Fleet Overview

![The Fleet page showing media node inventory and health](../images/user-guide/fleet.jpg)

The top of the Fleet page shows a summary bar with:

- **Media nodes** — total attached nodes and how many are healthy (e.g. 1/1).
- **Assigned routes** — how many routes are placed on nodes.
- **Cached files** — total artifact files currently cached across the fleet.

Each media node is one lane. Lines go from its routes, through the node, to its outputs. The colors mean the same as on the [Routes](routes.md#a-lane) page. CPU and RAM are bars. Select the name of a node, or a free part of its card, to open the node page. In the Classic look a node is a card in a list, and selecting it opens a **Node details** panel beside the list.

Click **+ Add Node** to register a new media node (see the [Quick Start](../getting-started/quick-start.md#attach-another-media-node) guide for the installation command).

## Fleet Tabs

### Controls

The default view with a search bar and filters. You can search by node name, route, capabilities, visibility, or host. The main panel shows each media node as a card with live telemetry.

### Nodes

A focused list of all registered nodes.

### Artifacts

Shows where artifacts required by assigned routes are cached. Use the separate [Artifacts page](artifacts.md) to upload, import, tag, delete, or inspect library storage.

## Media Node Card

Each media node card displays:

| Field | Description |
| ------- | ------------- |
| **Node name** | Human-readable name (e.g. "Media Node 1") |
| **Node ID** | Machine identifier (e.g. "media-node-1") |
| **Node Health** | Current health status: Healthy, Degraded, or Offline |
| **Worker** | Number of active worker processes |
| **Assignments** | Number of routes placed on this node |
| **Heartbeat** | Time since last heartbeat (e.g. "2s ago") |
| **Reachability** | Network visibility: Public or Private |
| **Control Plane** | Access mode: Operator-only or Full |
| **Cache** | Number of cached artifacts on the node |
| **Scheduling** | Whether the node is accepting new work |
| **Telemetry** | Freshness of telemetry data |

### Capabilities

Each node advertises its supported protocols and features as tags:

- **Protocols**: RTMP, SRT, HLS, WEBRTC
- **Visibility**: Public, local
- **Functions**: Artifact compute, Public ingest, Public egress. Architecture names these `ARTIFACT_COMPUTE`, `PUBLIC_INGEST`, and `PUBLIC_EGRESS`. A node can also advertise `GPU_TRANSCODE`.

### Routes

Below the capabilities, you can see which routes are currently placed on this node.

## File Distribution (Artifacts)

The Fleet **Artifacts** section shows node caches. Use it to check whether the artifacts required by a route are on its assigned node. To edit the shared library, use the separate Artifacts page.

- **Cached artifacts** — total files cached across all nodes.
- **Nodes with gaps** — nodes that are missing files required by their assigned routes.
- **Blocked routes** — routes that cannot start because required files are not cached on the assigned node.

The distribution table lists required, cached, and missing files for each node and route, with an overall status (Applied, Pending, etc.).

If a row shows a baseline compatibility status such as **Compatible**, **Incompatible**, or **Unknown**, the exact preset definitions are in [Settings → Media profiles](settings.md#media-profiles). Fleet shows whether required files are present on nodes; profile definitions explain why a file may or may not match the route's expected media properties.

For library operations, use:

- [Artifacts](artifacts.md) — upload files, import from Drive, tag assets, inspect storage, and reuse files in playlists or file-backup sources.
- [Settings → Artifacts](settings.md#artifacts) — configure Google Drive imports and shared file-operation limits.
- [Settings → Media profiles](settings.md#media-profiles) — review the baseline presets used by route, playlist, and artifact compatibility checks.

## Opening a Node

Click **Open node →** on any media node card to view detailed node information, including full telemetry, route assignments, and cached file inventory. Use [System health](attention.md) to review node issues that need action, then return to node diagnostics.

## Control connection

Each node reports **Control connection** separately from media reachability. A private node can show a control connection without exposing an inbound control port.

![Fleet showing control connection separately from media access](../images/user-guide/v264/fleet-control.jpg)

## Admission ceilings

Open a node, select **Actions**, then **Edit node** to set **Route limit** and **Output limit**. Blank means unlimited. Zero prevents new demand. **Save** applies the limits to new work. Assigned work keeps running. The node page shows routes and outputs already reserved under **Live admission capacity**, including work that is starting or retiring.

![Per-node route and output ceilings with reserved demand](../images/user-guide/v264/fleet-capacity.jpg)

## Preparation resources

The node page includes **Preparation resources** when the node has a preparation budget. It shows CPU, memory, tasks, the preparation queue, and **enforced** when the limits are active. The figures describe offline preparation. They do not predict how many additional routes or outputs will fit. See [Offline Preparation Resource Limits](../getting-started/configuration.md#offline-preparation-resource-limits) to turn the budget on.

![Preparation CPU, memory, tasks, and queue on a media node](../images/user-guide/v264/fleet-preparation.jpg)

## Add a private node

[Open the control port](../getting-started/quick-start.md#open-the-control-port) on the control-plane host first.

**Add Node** opens the enrollment form. Set **Enrollment URL** to the control plane HTTPS address the new node can reach. **Generate join command** creates a one-time code and a copy-and-run installer command. Follow [Attach Another Media Node](../getting-started/quick-start.md#attach-another-media-node) for the install itself.

From 26.4.2, the form has two more choices:

- **Private node** — the node has no public address. Live publishing routes are not placed on it automatically.
- **Capabilities** — labels that describe the node. **GPU available** needs GPU access for the container too. See [GPU encoding](../getting-started/private-nodes.md#gpu-encoding). For example setups, see [Ways to use a private GPU node](../getting-started/private-nodes.md#ways-to-use-a-private-gpu-node).

The node must run the same release as the control plane. In v26.4.1, select that release in the form. From 26.4.2, the form fills it in for you.

See [Private Media Nodes](../getting-started/private-nodes.md) for what works on such a node.

![The Add Node form before a join command is generated](../images/user-guide/v264/fleet-enroll.jpg)
