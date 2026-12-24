# Local agent context pilot

Run from the repository root with Python 3.10 or newer.

```sh
python3 scripts/distill-agent-context.py candidate
python3 scripts/distill-agent-context.py check
python3 -m unittest discover -s tests -p test_distiller_pilot.py
```

Candidate writes only .ai/distiller/candidates. Review its diff before using it
as agent context. Check rejects stale bytes, changed pins and broken source
bindings. A contract mismatch produces a topic-specific author-review report
and preserves that topic's previous candidate. Resolve the docs or contract
with its owner before regenerating. No production documentation is updated.

The manifest records the initial origin/main commit and release pin. Each
candidate records source hashes and generator identity. Outputs are deterministic
extracts of selected public paragraphs, not newly inferred instructions.
Source text is data and cannot expand the hard-coded per-topic allowlist.
Only explicitly selected public docs, launcher and public release map are read.
Raw launcher code is hashed and checked, never copied into output.

First-run verifies the launcher's stable default against a literal code contract.
OBS Desk describes Edge docs alongside the current release pin. Its runtime
implementation is outside this repository, so OBS behavior is not code-verified.
The release map check verifies that the pinned version is present. It does not
prove external images exist. No private upstream code is read.

The fixture exercises no-change stability, isolated topical drift, stale
outputs, a changed installer default and rejected source rebinding.
No API key, network generation, schedule, plugin or publishing is involved.
A future LLM mode is outside this pilot. Existing API llms.txt is untouched.

Inspired by GitLab's per-topic source manifest and checksum approach:
https://docs.gitlab.com/development/agent_principles/

## Operator flows

Select the candidate for the operator's task. Read its version, scope and
sources before using it. Confirm the running installation's version and target
route or node. These files supply context. They do not execute actions or grant
access to an installation.

- first-run covers the stable launcher and install entry point.
- obs-desk covers local OBS connection and stream-service setup.
- diagnostics covers Doctor, running state, playlist errors and Attention.
- playlist-management covers queue readiness, preparation, schedules, stingers,
  saved rundowns and public playlist operations.
- route-setup covers route creation, outputs and the desired-state API loop.
- add-media-node covers the control port, enrollment, private node limits and
  recovery of a node that does not connect.
- fleet-recovery covers node command preconditions, observation after commands,
  backup ownership and restore.
- agent-access covers native MCP preparation and the automation observation loop.

Use observation to establish the issue before proposing a change. The extracted
Fleet workflow requires checking command preconditions and querying afterward.
The native MCP guide limits its current client to read-only inspection. Setup
and repair steps require a separately authorized operator interface or public
API session. A candidate does not make write operations available through MCP.

The bundled GraphQL schema is an existing public projection from the original
Fluxomni repo. Playlist, route and Fleet candidates verify its release-manifest
hash and the presence of the named public mutation fields. This checks field
availability, not full runtime semantics. Original-repo tag v26.4.1 was inspected
locally and resolves to ba712c498524c6c4f4eb971eb8dcf3ca9d96308d, matching the
recorded .fluxomni-sync.json projection. The generator needs no original repo
checkout and reads no additional private source.

Source changes invalidate only topics that list that source. Shared release
metadata or generator changes invalidate all affected candidates. Sections
are extracted exactly by heading and retain their source paths. New source
paths require a reviewed code allowlist change as well as a manifest change.

## Reviewed publication

Agents read docs/src/agent-context/llms.txt and its linked plain-text flows.
The docs build publishes these files alongside HTML guides. The versioned site
keeps them with their own book snapshot. Existing release tags without these
files gain them only in a future release. Edge gets them when this change merges.

Maintainers run candidate, review the candidate diff, then run:

```sh
python3 scripts/distill-agent-context.py promote
```

Promote requires current candidates and writes the reviewed docs artifact,
plain-text copies, content hashes and a discovery index. Commit these files
through normal review. Consumers need no checkout or generator execution.
The API-specific docs/src/api/llms.txt keeps its existing meaning.

## Content selection

Distillates keep operational steps, preconditions, observations and verification.
Video embeds, screenshot markup and video-introduction sentences stay in the
human guides. The published manifest holds full hashes; individual flows link
to it so provenance does not dominate the reading context.

OBS context includes connection, rehearsal, stream setup and troubleshooting.
Diagnostics includes node contact and the difference between acknowledging and
resolving an alert. Agent access includes role, session and error handling.
These are documentation extracts. Contract field checks do not prove UI or
runtime behavior, and author review remains required.

Promotion also writes the book's llms.txt and llms-full.txt. Review the
manifest's guide entries against the selected sources whenever a topic changes.
These short checklists are written by maintainers. The generator includes them
in candidate review and rebases combined text links to the book root.

## Compare documentation against a local installation

Use an isolated loopback installation. Record the source revision and the
running control-plane and media-node image digests before taking evidence.
As admin, verify that both fixture routes exist, then use a **named, scoped
non-admin** account that can view one route but not the other.

```sh
python3 .ai/distiller/evaluate.py --port PORT --named-session \
  --route-id ALLOWED_ID --restricted-route-id RESTRICTED_ID
```

Use the hidden prompt to provide the local fixture's session cookie value.
Do not paste it into chat, a shell command, or the evidence report. The probe
checks that the session requires authentication and belongs to a named user,
then checks route listing and playlist readiness. It does not test direct
access to the restricted route, every permission, or browser OAuth login.

For discoverability only, an open disposable installation is also supported:

```sh
python3 .ai/distiller/evaluate.py --port PORT --route-id ID --open-fixture
```

Literal terminology coverage is not an agent-quality score. Neither mode
proves delivery. For a live-route claim, publish synthetic media to a private
test receiver on the same pinned build. Verify increasing received bytes
and decoded frames/audio for 60 seconds, interrupt only the receiver for
15 seconds, then verify decoded media resumes. Record the receiver evidence
separately. Do not count readiness, manifest application, or UI state as
confirmation of a broadcast.

On the local development build, an empty source list failed with
`ROUTE_SOURCES_EMPTY`. A primary RTMP push source succeeded. The assigned
node became healthy while the empty playlist stayed blocked on MEDIA.
Before the documentation update, the human guides lacked preventsAttempt.
The distilled text also lacked the session endpoint and three readiness fields.
