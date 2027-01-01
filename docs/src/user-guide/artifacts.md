# Artifacts

Artifacts are reusable source files and generated media assets that Fluxomni tracks in a shared library. Use this page to import files once, tag them, monitor storage capacity, and reuse them from route playlists or fallback sources.

## Artifact Library

Open **Artifacts** in the menu to manage the shared source library.

In 26.4.2, you can upload files directly and use the built-in [OBS Desk](obs-desk.md#rehearse-a-cue) to prepare a Library photo or video and put it on air from OBS. Google Drive is optional. For the dock URL, see [Settings → Connected apps](obs-desk.md#add-the-dock-to-obs).

![The Artifacts page showing the shared media library, filters, tags, and storage summary](../images/user-guide/artifacts.jpg)

- **Search** finds files by name or file id.
- **Tags** group files by client, show, campaign, language, or day-part.
- **Filters** narrow the library by usage, artifact kind, location, lifecycle policy, or baseline compatibility.
- **Sort** switches between name, date, and artifact kind.
- **Selection mode** enables bulk tag and delete actions.

Rows show codec status, references from routes, tags, artifact kind, durable location, and lifecycle policy. Referenced files are protected from regular delete; admins can force-delete only when they intend to break those references.

## Add Files

Use **Add files** to bring media into the library.

![The Add files menu showing upload and Drive import options](../images/user-guide/artifacts-add-files.jpg)

The menu supports:

- **Upload file** — choose one or more local video files.
- **Upload folder** — choose a folder; extra files that are not videos are skipped.
- **Import from Drive** — enter a Google Drive file ID or URL. You can import folders from a playlist.

Uploads and imports share the same transfer drawer. The drawer shows queued files, upload progress, skipped non-video files, and storage rejections.

The **Add files** menu also includes **Video from photos**. That opens a composer for PNG and JPEG images already in the Library. Order the photos, set **Video name**, and keep or edit **Seconds per image**. The default is five seconds. **Create video** renders an MP4 and publishes it to configured object storage.

![The slideshow composer with one chosen photo and the five-second timing](../images/user-guide/v264/artifacts-slideshow.jpg)

Uploaded videos and preserved recordings can show a small thumbnail in the Library and in the shared file picker. A row may be preparing a thumbnail, showing one, or offering **Retry thumbnail** when one is unavailable. Playback, selection, and paging stay available in those states.

![A library row showing the thumbnail state of an uploaded video](../images/user-guide/v264/artifacts-thumbnails.jpg)

When the Library already contains a recording, open it to preview the file, including FLV, and use **Preserve to library** when that action is shown. Preservation copies the recording into an independent Library asset. A recording shows the size that its media node reports, and object storage usage counts a preserved recording.

## Storage Backends

The storage chip in the header summarizes the control-plane relay backend used for direct uploads.

This panel is about the Library. The media node that plays a playlist keeps its own copies on its own disk, with a separate limit. [Where Your Videos Are Stored](../getting-started/video-storage.md) explains both places.

![The Artifacts storage panel with the used and available space](../images/user-guide/artifacts-storage.jpg)

Expand the panel to inspect:

- Used and free artifact capacity.
- Raw disk size and configured headroom.
- Admission limit for new uploads.
- Space reserved for transfers in progress.
- Artifacts using the most storage.
- Reasons for recent storage rejections.

Fluxomni rejects uploads before they exceed the backend admission limit. The rejected upload also appears in System health as a storage issue so operators can free space or move content before retrying.

When files are stored or staged on the local disk, the limit cannot be more than the free space on that disk. Media nodes on the same disk keep cached copies of Library files there too.

In edge builds after 26.4.2:

- After you delete a Library file, the media node removes its cached copy within about a minute once the copy is 10 minutes old. In 26.4.2 the copy could stay up to 25 hours, and a new upload on the same disk could be refused for that time.
- An upload in progress counts once, so a second upload at the same time is not refused when it fits.
- The System health alert says that the storage did not have enough room for the file.

See [Disk Space](../getting-started/troubleshooting.md#disk-space) when uploads or playlist downloads are refused.

For durable artifact storage beyond the local disk, enable the S3-compatible backend: see [Object Storage (Garage)](../getting-started/object-storage.md).

## Playlist Reuse

Route playlists use the same library picker. Open a route, switch to **Playlist**, then choose **From library** to add existing artifacts without uploading or importing the same file again.

The picker can filter by tags and route baseline compatibility. In multi-select mode, it adds only visible, usable rows. It skips selections hidden by a previous filter.

## Operational Tips

- Use short, stable tags such as `client-acme`, `intro`, `sponsor`, or `2026-season`.
- Check the storage panel before folder uploads or Drive imports.
- Use file backup for fallback loops and playlists for scheduled playback.
- Use Fleet when you need to confirm whether a media node has cached artifacts required by an assigned route.
