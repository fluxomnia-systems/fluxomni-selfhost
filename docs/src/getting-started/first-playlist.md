# First Playlist

Use this tutorial after [installing Fluxomni](quick-start.md) to run a channel from video files. You upload the files, put them in a playlist on a route, start it, and send it to one destination. You do not need an encoder such as OBS.

This page describes 26.4.2. For a live encoder, follow [First Stream](first-stream.md) instead.

## Before you begin

You need:

- A running single-host installation and an Admin or Operator account. If nobody has signed in yet, [create the first operator account](first-stream.md#create-the-first-operator-account) first and keep the UI private until sign-in works.
- Two or three video files. Use H.264 video and AAC audio with the same resolution and frame rate when you can. Fluxomni can prepare other files for you, but that takes time and CPU.
- Free disk space. The server keeps the Library file, and the media node keeps its own copy for playback. Plan for about twice the size of your files, plus headroom. See [Disk Space](troubleshooting.md#disk-space).
- One destination for the test, for example a private or unlisted stream on your platform, and its stream key.

## Add the videos to the Library

1. Open **Artifacts** and select **Add files**.
2. Choose **Upload file** and pick your videos. To take a file from Google Drive, choose **Import from Drive** and paste its link. Drive imports need a key in [Settings → Artifacts → Google Drive](../user-guide/settings.md#google-drive).
3. Wait until the transfer drawer shows every file as finished.

![The Add files menu showing upload and Drive import options](../images/user-guide/artifacts-add-files.jpg)

If an upload is refused, open the storage panel at the top of **Artifacts**. It shows the free space and the reason. In 26.4.2, an upload made right after you delete files can be refused for a while, because the media node still holds its copies of the deleted files. Wait, or free more space, and try again.

Imports from Google Drive start only when you ask for them. Fluxomni does not watch a Drive folder for new files by itself.

## Create a route for the playlist

1. Open **Routes** and select **+ New Route**.
2. Enter a name, such as `Video channel`.
3. Keep **RTMP** under **Video comes by**. A playlist does not use this address, but the route needs one source type.
4. Clear **Switch to a backup when the signal is lost**. You have no backup encoder.
5. Select **Create route**, then **Done** in the encoder details window. You do not need the publish address.

## Build the playlist

1. Open the route and choose the **Playlist** view.
2. Select **Add**. The Library picker opens.
3. Select your videos in the order you want them to play.
4. If the files differ in resolution, frame rate or codec, check **Prepare selected videos for the output format**.
5. Select **Add** and wait until every row is ready. Preparation can take several minutes for long files. It does not change the original Library files.

A row with a **DIFF** or **ERROR** badge does not match the others or could not be read. Prepare the files, or replace that file, before you start.

## Start the playlist

1. Select **Play** in the playlist and confirm.
2. Check that the **Monitor** shows the first video with sound.
3. Wait for the first file to end, or move the playback position near its end. Check that the second file starts.

The route header shows **Running** while the playlist plays and no output is on.

To play the files again from the start after the last one, turn on repeat for the playlist in the playback controls.

## Add one output

1. On the route page, find **Outputs** and select **+ Add output**.
2. Choose the platform, paste its stream key and select **Add destination**.
3. Turn on the switch of the new output.

The route header changes to **LIVE**. Check the picture and the sound at the destination itself. See [First Stream](first-stream.md#add-one-output) for more detail on outputs.

## Start at a set time

To start the playlist every day without pressing **Play**:

1. Above the queue, select **Schedule**.
2. Under **Repeat**, choose **Every day** or **Selected weekdays**, then set the time and check the time zone.
3. Select **Schedule** and check the start time shown above the queue.

See [Playlist programming](../user-guide/routes.md#playlist-programming) for one-time starts, stingers between files and saved rundowns.

## What to know before you rely on it

- **Turning the route off stops the playlist.** Turning the route on again does not start it. Select **Play** again yourself. 26.4.2 shows no notice for this, so check the Monitor after every restart of the route or the server.
- **A scheduled start can be missed**, for example when the route is off at that time. Check the playlist after the planned time on the first days.
- **Watch the disk.** Replace old files before you add new ones, and check the storage panel in **Artifacts** before a large upload.
- **Keep a fallback.** Add a **File fallback** under **Sources** so the route has something to send if a playlist file cannot play.

## Next steps

- [Routes](../user-guide/routes.md#playlist) — playlist controls, schedules and alerts
- [Artifacts](../user-guide/artifacts.md) — tags, storage and Drive imports
- [Linear channel (24/7 broadcast)](../scenarios/linear-channel-24-7.md) — a full channel setup
- [Backup & Restore](backup.md) — save your configuration after the first successful run
