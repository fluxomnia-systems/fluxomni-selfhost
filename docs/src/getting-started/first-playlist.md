# First Playlist

Use this tutorial after [installing Fluxomni](quick-start.md) to run a channel from video files. You upload the files, put them in a playlist on a route, start it, and send it to one destination. You do not need an encoder such as OBS.

This page describes 26.4.2. For a live encoder, follow [First Stream](first-stream.md) instead.

## Before you begin

You need:

- A running single-host installation and an Admin or Operator account. If nobody has signed in yet, [create the first operator account](first-stream.md#create-the-first-operator-account) first and keep the UI private until sign-in works.
- Two or three video files. Use H.264 video and AAC audio with the same resolution and frame rate when you can. Fluxomni can prepare other files for you, but that takes time and CPU.
- Free disk space. The server keeps the Library file, and the media node keeps its own copy for playback. Plan for about twice the size of your files, plus headroom. [Where Your Videos Are Stored](video-storage.md) explains the two places and their limits.
- One destination for the test, for example a private or unlisted stream on your platform, and its stream key.

## Add the videos to the Library

1. Open **Artifacts** and select **Add files**.
2. Choose **Upload file** and pick your videos. To take a file from Google Drive, choose **Import from Drive** and paste its link. Drive imports need a key in [Settings → Artifacts → Google Drive](../user-guide/settings.md#google-drive).
3. Wait until the transfer drawer shows every file as finished.

![The Add files menu showing upload and Drive import options](../images/user-guide/artifacts-add-files.jpg)

If an upload is refused, open the storage panel at the top of **Artifacts**. It shows the free space and the reason. In 26.4.2, an upload made right after you delete files can be refused, because the media node still holds its copies of the deleted files. It can keep them for up to 25 hours. Keep enough free space for the new files before you delete the old ones, or wait and try again.

Imports from Google Drive start only when you ask for them. Fluxomni does not watch a Drive folder for new files by itself.

## Create a route for the playlist

1. Open **Routes** and select **+ New Route**. If the list is empty, you can also select **Create Route** under **Create your first route**.
2. Enter a name, such as `Video channel`.
3. Keep **RTMP** under **Video comes by**. A playlist does not use this address, but the route needs one source type.
4. Clear **Switch to a backup when the signal is lost**. You have no backup encoder.
5. Select **Create route**, then **Done** in the **Encoder setup** window if it opens. You do not need the publish address.

## Build the playlist

Until now the videos are only in the Library. Adding them to a playlist makes the media node download its own copies, so they must fit the disk of that node too. See [Where Your Videos Are Stored](video-storage.md).

1. Open the route and choose the **Playlist** view.
2. Select **Add files** (**Add** in the Classic look). The **Add to playlist** window opens on **Ready videos**.
3. Select your videos, then select **Add to playlist**. The button shows how many files you selected.

   ![The Add to playlist window with three videos selected](../images/user-guide/after-2642/first-playlist-add.jpg)
4. Check the queue. Each row shows the codec, picture size, frame rate and duration of the file. Use **Move up**, **Move down** or drag a row to change the order.

Wait until the line above the queue shows **Ready** and the number of local files, for example **3 local**. The media node has then fetched its copies.

![The playlist queue with three files, marked Ready and 3 local](../images/user-guide/after-2642/first-playlist-queue.jpg)

If the files differ in resolution, frame rate or codec, prepare them for the output format of the route. The window offers **Prepare selected videos for the output format** when it applies, and **Playlist actions** has **Prepare files** for the current queue. Preparation can take several minutes for long files. It does not change the original Library files.

A row with a **Diff** or **Error** badge does not match the others or could not be read. Prepare the files, or replace that file, before you start.

## Start the playlist

1. Select the play button under the current file. Its name is **Play queue on air**.
2. Read the **Play on air?** window. It says how many outputs are enabled. Select **Play on air**.

   ![The Play on air window before the playlist starts](../images/user-guide/after-2642/first-playlist-play-confirm.jpg)
3. Check that the route header shows **Running** and that the **Monitor** shows the first video with sound.
4. Wait for the first file to end. The queue marks it **Played** and the second file starts.

**Running** means the route carries media and no output is on yet.

![The route header shows Running while the first file plays](../images/user-guide/after-2642/first-playlist-running.jpg)

### Repeat the playlist

A new playlist plays the queue once and then stops. The route header goes back to **Pending** and nothing is sent.

For a channel that keeps playing, select the loop button beside the play controls until the text next to it says **Playlist loop**. Each click moves to the next mode: off, one file in a loop, the whole playlist in a loop. Hold the pointer over the button to read the current mode. With **Playlist loop**, **Planned program** shows **Looping · no finite total**.

## Add one output

1. On the route page, find **Outputs** and select **Add output**.
2. Choose the platform, or **Custom** for your own address. The window has three steps: **Destination**, **Connection** and **Video & audio**. Paste the stream key in **Connection**.
3. Select **Add destination** at the end, then turn on the switch of the new output.

The route header changes to **LIVE** when the output is connected. Check the picture and the sound at the destination itself. See [First Stream](first-stream.md#add-one-output) for more detail on outputs.

## Start at a set time

To start the playlist every day without pressing **Play**:

1. Above the queue, beside **No scheduled start**, select **Schedule**.
2. Under **Repeat**, choose **Once**, **Every day** or **Selected weekdays**. Set the time and check the time zone.
3. Save the schedule and check the start time shown above the queue.

See [Playlist programming](../user-guide/routes.md#playlist-programming) for one-time starts, stingers between files and saved rundowns.

## What to know before you rely on it

- **Turning the route off stops the playlist.** **Route actions → Disable route** turns it off. Turning the route on again does not start the playlist. Start it again yourself. 26.4.2 shows no notice for this, so check the Monitor after every restart of the route or the server.
- **Without Playlist loop the channel stops after the last file.** Check the loop button before you leave the route alone.
- **A scheduled start can be missed**, for example when the route is off at that time, when the first video is still being downloaded to the media node, or in the first minutes after the media node restarted. A one-time start that failed is not tried again. See [When a playlist is not playing](../user-guide/routes.md#when-a-playlist-is-not-playing). Check the playlist after the planned time on the first days.
- **Watch the disk.** Replace old files before you add new ones, and check the storage panel in **Artifacts** before a large upload.
- **Keep a fallback.** Add a **File fallback** under **Sources** so the route has something to send if a playlist file cannot play.

## Next steps

- [Routes](../user-guide/routes.md#playlist) — playlist controls, schedules and alerts
- [Artifacts](../user-guide/artifacts.md) — tags, storage and Drive imports
- [Linear channel (24/7 broadcast)](../scenarios/linear-channel-24-7.md) — a full channel setup
- [Backup & Restore](backup.md) — save your configuration after the first successful run
