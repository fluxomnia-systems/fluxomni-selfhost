# Object Storage

Fluxomni can store durable artifacts in S3-compatible object storage instead of only on the local disk. Self-hosted full installs use [Garage](https://garagehq.deuxfleurs.fr/), a small single-node object store, behind a Compose overlay.

Fresh full installs enable object storage by default. Capacity upgrades do not turn it on by default for existing installs. The overlay keeps the local filesystem relay at `/app/fluxomni-data/videos` alongside Garage. Before disabling Garage, migrate the objects and update the catalog. A drained upgrade with `--garage off` checks the database and stops if object references remain or the database cannot be checked. Follow the [capacity upgrade guide](capacity-upgrades.md). Standalone media-node installs never include Garage.

When enabled, the installer:

1. Downloads `docker-compose.object-storage.yml` and includes it in the Compose stack.
2. Generates `object-storage/config.toml` and `object-storage/credentials.env` with `0600` permissions. The credentials are a dedicated Garage access key; they are written to `.env` like the internal auth token and are never printed in logs.
3. Starts `garage` and a one-shot `garage-init` container that provisions the bucket.

## Security properties

- **Isolated credentials**: the control plane receives only the generated access key. The Garage admin token stays in `object-storage/config.toml`, readable only by the provisioner.
- **Bounded uploads**: the key is allowed read and write on exactly one bucket (`FLUXOMNI_OBJECT_STORAGE_BUCKET`, default `fluxomni-artifacts`). It cannot create buckets and is not a bucket owner. The bucket has a size and object quota (`FLUXOMNI_OBJECT_STORAGE_QUOTA_SIZE`, default 10 GiB; `FLUXOMNI_OBJECT_STORAGE_QUOTA_OBJECTS`, default 100000).
- **No public buckets**: no bucket alias or website is ever created; anonymous requests are rejected.
- **Private endpoints**: the S3 and admin APIs publish on `127.0.0.1` only (`FLUXOMNI_OBJECT_STORAGE_API_PORT`, `FLUXOMNI_GARAGE_ADMIN_PORT`). The control plane reaches Garage over the private Compose network at `http://garage:3900`. Never bind these ports to `0.0.0.0`.
- **Verified checksums**: provisioning writes a probe object, reads it back, and compares SHA-256 checksums before reporting success. Garage also verifies block checksums internally on every write.
- **Pinned image**: Garage runs from `dxflrs/garage:v2.5.0` pinned by digest.

## Manual setup

Without the installer, in the installation directory:

```bash
python3 scripts/object-storage.py init --dir .
# add docker-compose.object-storage.yml to COMPOSE_FILE, set the
# FLUXOMNI_OBJECT_STORAGE_* variables from the generated credentials, then:
docker compose up -d
```

## Operating

- Data lives in `FLUXOMNI_OBJECT_STORAGE_DATA_DIR` (default `./data/garage`). Back it up with your regular data backup; see [Backup & Restore](backup.md).
- The control plane fetches artifacts with short-lived presigned URLs; no public URL is ever generated.
- To inspect the bucket: `docker exec fluxomni-garage /garage bucket info fluxomni-artifacts`.

## Use an existing external bucket

For a fresh full install, first create a private bucket and an application key scoped to that bucket. Allow object reads, writes, multipart transfers and deletion. Keep a separate backup. Use the same install directory in both steps.

```bash
fluxomnictl --dir "$HOME/fluxomni" configure-s3 \
  --endpoint https://hel1.your-objectstorage.com --region hel1 --bucket my-media
```

Enter the access key and secret at the hidden prompts, then run the full installer. For automation supply AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY to the configuration command only. The command writes a private object-storage/external.env file. Back it up. The installer loads it only into the control plane and skips Garage. It checks the file and does not test remote permissions. Verify upload, preview, seeking and deletion with a disposable clip.

Inside an existing full install such as `/opt/fluxomni`, you can omit `--dir`. An explicit `--dir` takes priority over `FLUXOMNI_DIR`, then the current folder. For a new folder always pass `--dir`.

```bash
cd /opt/fluxomni
fluxomnictl configure-s3 --endpoint https://hel1.your-objectstorage.com --region hel1 --bucket flx
```

For key rotation, configure the same bucket and rerun the installer. With Garage active, use the migration commands below. The older configure-s3 command refuses to switch an active Garage install.

## Direct browser access to an external bucket

> This is in the development branch after 26.4.2. It is not in 26.4.2 and not in the current edge image. Use it when an edge image or a release that names it is published.

With an external bucket on a public HTTPS address, the browser talks to the bucket itself. You do not set anything up.

- **Uploads** go from the browser to the bucket in parts. The file does not touch the disk of the server, so the free space of the server no longer limits an upload.
- **Playback** of a stored video or audio file is read from the bucket. The control plane checks access and answers with a signed link.

The control plane still decides everything. It checks the user, signs each link and verifies the uploaded file before it appears in the Library. The browser never gets the storage keys.

### What Fluxomni does by itself

- It uses the address of your bucket for browsers too, when that address is public HTTPS. The built-in Garage is not: its S3 port listens on `127.0.0.1` only, so installs with Garage work as before.
- At start it adds two rules to the bucket, each only when the bucket has no rules of that kind: browsers may send `PUT` requests, and unfinished multipart uploads of source files are removed after 2 days. Rules that you made are never changed. If your storage key may not set rules, Fluxomni writes a line to the log and goes on.
- When the browser gets no answer from the bucket at the start of an upload, the file goes through the server as before. Nothing is lost, the upload only starts a few seconds later, or about 20 seconds later when the bucket address does not answer at all.
- When a player of the web interface or OBS Desk cannot read from the bucket, it reads the file through the server as before. The first video starts a few seconds later, and the page then reads through the server until you reload it.

### When you need to do something

Usually nothing. Two cases need one line of configuration:

- **Your bucket already has CORS rules.** Fluxomni leaves them alone. Add `PUT` from the web address of your Fluxomni to them, or uploads keep going through the server.
- **Browsers reach the bucket on another address than the server does.** Add `,browser_endpoint_url=https://that-address` to the end of the `FLUXOMNI_STORAGE_BACKEND` line in `object-storage/external.env` and run `docker compose up -d control-plane`.

`fluxomnictl configure-s3` does not know `browser_endpoint_url`. Before you run it again for the same bucket, for example to change the keys, remove the addition from the line, and add it again afterwards. Remove it also before you go back to 26.4.2, which does not start with it.

If a player outside the web interface cannot play a stored file, see [Troubleshooting](troubleshooting.md#a-stored-video-does-not-play-in-an-external-player).

### What changes for users

- One file can be 10 GiB at most, as before. At most 16 uploads can wait for bytes at the same time.
- A restart of the control plane ends uploads that are still in progress. The user starts them again.
- A file that is not media is refused after its bytes are uploaded, not before.
- An upload link lives 24 hours.

### Playback links live 6 hours

A player gets a link to one file. The link works for 6 hours and cannot be taken back. It keeps working after the user logs out, and anyone who has the link can read that one file until it expires. The link is long because a player uses it for the whole playback.

Only players are sent to the bucket: the video and audio elements of the web interface and the media source of OBS Desk. Images, downloads from the interface, page previews that read the bytes, thumbnails and media nodes still read through the control plane.

When you open Fluxomni over plain HTTP on an address other than `localhost`, browser players keep reading through the control plane. Browsers send the needed request details only over HTTPS.

## Move Garage to external S3

Plan downtime for the full copy and readback. Back up the installation and Garage data first. Use an empty, private bucket with list, multipart, read, write and delete permissions. The command copies current objects, including files outside the library. It does not transfer bucket policies, tags or version history. An installation with recording preservation or slideshow publication history requires a separate migration because those records can refer to the original storage destination.

On Ubuntu, run as the installation owner. Only the Python source version needs the separate boto3 package. Skip the apt command for standalone binaries.

```bash
sudo apt install python3-boto3
cd /opt/fluxomni
fluxomnictl storage status
fluxomnictl storage configure hetzner --region hel1 --bucket flx
fluxomnictl storage test
```

The Hetzner command builds `https://hel1.your-objectstorage.com` and prompts privately for both keys. For another provider, use `storage configure s3 --endpoint https://s3.example.org --region region1 --bucket flx`. Configuration stages object-storage/destination.env. Garage stays active. The test writes, reads and deletes a random probe.

Unset `COMPOSE_PROFILES` in the shell and .env. Disconnect clients, stop automatic updates and external writers, disable routes and drain reservations and uploads. Keep both buckets exclusive throughout migration. Avoid other installer commands.

```bash
fluxomnictl storage migrate
fluxomnictl storage status
fluxomnictl doctor
```

Migration stops the applications, saves SQLite and configuration files in a private .storage-backup-* directory and copies objects without deleting the source. It reads back each object, checks SHA-256 and records the result in sha256.jsonl. After verification it switches the control plane and starts services. Keep the backup private because it contains keys. Check existing clips, a new upload and preparation limits before reopening access.

If copying fails before the switch, confirm Garage is still selected and there is no .storage-migration-pending file. Run `docker compose up -d --wait` to restart. Keep the partial destination for inspection and retry with an empty bucket.

If the marker exists, keep traffic off. It names the backup. Check the active Compose configuration and both buckets. If external S3 is selected, repair startup and verify reads before removing the marker. For recovery before any new writes, stop services, set aside the external overlay and external.env, restore the original .env, docker-compose.yml and object-storage files from the backup, then start and verify Garage. If any writes reached S3, reconcile them and SQLite before rollback. Never overwrite live SQLite with an older snapshot without checking for new data.
