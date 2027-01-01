# Where Your Videos Are Stored

A video in Fluxomni can be in two places, and each place has its own limit. Keep this picture in mind when you plan disk space.

```text
  Upload or Drive import
            │
            ▼
┌──────────────────────────┐
│ LIBRARY                  │
│ object storage           │
│ limit: bucket and quota  │
└──────────────────────────┘
            │  Add to a playlist:
            ▼  the node gets a copy
┌──────────────────────────┐
│ MEDIA NODE               │
│ playback cache           │
│ limit: disk of this node │
└──────────────────────────┘
```

- **The Library is the storage.** An uploaded or imported video is kept in object storage (S3). It stays there until you delete it. The limit is the bucket and its quota. With an external bucket the Library can be much bigger than the disk of your server.
- **A playlist is on the node.** When you add a Library video to the playlist of an enabled route, the media node that runs the route downloads its own copy and plays from that copy. The limit is the disk of that node. In 26.4.2 and the current edge image the whole playlist must fit that disk. Later builds need room only for the playing file and the next one, see below.
- **The two limits are separate.** A video can fit the Library and still not fit the node. A big Library does not make the node disk bigger.

The storage panel at the top of **Artifacts** shows the Library. **Fleet** shows how many files each node has in its cache, and the page of a node lists them. In builds after the current edge image, the playlist of a route also shows whether its videos fit the node: see [Does the playlist fit the node](#does-the-playlist-fit-the-node).

## What takes space, and where

| Action | Library (object storage) | Media node disk |
| --- | --- | --- |
| Upload a video or import it from Drive | The file is added | Nothing |
| Add the video to a playlist, or use it as file backup | Nothing | A copy is downloaded |
| Prepare a video for the output format | Nothing | A prepared copy is added |
| Take the video out of the playlist | Nothing | The copy stays until the node needs the room for another file |
| Delete the video from the Library (first take it out of playlists) | The file is removed | The copy is removed a few minutes later |

The last two rows describe edge builds after 26.4.2. A node makes room only from files that the Library keeps in object storage. A node that runs with `FLUXOMNI_DESIRED_MANIFESTS=1` removes an unused copy after about 10 minutes. In 26.4.2 a node can keep the copy of a deleted file for up to 25 hours, and it does not make room by itself. See [Disk Space](troubleshooting.md#disk-space).

## Does the playlist fit the node

> This is in the development branch after 26.4.2. It is not in 26.4.2 and not in the current edge image.

The playlist of a route shows one line about the node that runs it, for example **On node main: 16 GiB of 33 GiB**. The first number is what the node must hold at once. The second is what the node can give to this playlist: its free space, the files that no route uses, and the playlist files it already has. When the first number is bigger, the line turns into the warning **Does not fit on node main**.

The node no longer needs the whole playlist on its disk. It keeps the playing file and the next one, and downloads the files after them when there is room. So the needed number is the biggest two files that play one after another, and a stinger counts on top. When the whole playlist fits, the node keeps all of it and downloads nothing twice. A playlist that does not fit as a whole downloads a file again each time it comes around in a loop.

Three limits:

- The line is not shown when the playlist prepares its videos for the output format, and not on installs without object storage.
- A playlist that has the same video twice still must fit the node as a whole.
- The numbers are per route. Two playlists on one node each count the same free space.

## Two details of the current builds

Both are changing. The picture above stays the same.

- **An upload or a Drive import passes through the disk of the server.** The control plane writes the file to its local disk first and then moves it to object storage. So the server needs free space for the largest file you add, even when the bucket is far bigger. A file is refused when it does not fit that free space. One browser upload can be 10 GiB at most. In builds after the current edge image, an external bucket on a public HTTPS address removes this limit for browser uploads, with no setup: see [Direct browser access to an external bucket](object-storage.md#direct-browser-access-to-an-external-bucket). A Drive import still passes through the server.
- **In 26.4.2 and the current edge image the node downloads every file of a playlist at once.** The whole playlist must fit the node disk together, not only the file that plays now. There a node with a 40 GB disk cannot hold a 60 GB playlist, even when each file is small. Builds after the current edge image keep only the playing file and the next one when the playlist does not fit.

## How your setup changes the picture

- **One server with the built-in object storage (the default install).** Garage, the upload staging and the node cache are usually all on the same disk. The node cache is the Docker volume `media-node-cache`, so it is on the disk that holds the Docker data, which `df` of the install folder may not show. A video in a playlist is on that disk twice: once in the Library and once in the node cache. Plan about twice the size of your playlist files, plus the largest upload. The Garage bucket also has its own quota, `FLUXOMNI_OBJECT_STORAGE_QUOTA_SIZE`, 10 GiB by default.
- **External S3 bucket.** The Library no longer uses the server disk, apart from an upload or import that passes through. The node disk still limits what can play.
- **No object storage.** The Library is a folder on the disk of the control plane. The limit is that disk. The node still keeps its own copies, so on one server a playlist video is again on the disk twice. Such a copy stays on the node until you delete the file from the Library.
- **Separate media nodes.** Each node has its own cache and its own limit. A route uses the disk of the node that runs it.

## Next steps

- [First Playlist](first-playlist.md) — upload videos and play them on a route
- [Object Storage (Garage)](object-storage.md) — the built-in storage, its quota, and external buckets
- [Disk Space](troubleshooting.md#disk-space) — what to do when an upload or a download is refused
- [Artifacts](../user-guide/artifacts.md#storage-backends) — the storage panel
