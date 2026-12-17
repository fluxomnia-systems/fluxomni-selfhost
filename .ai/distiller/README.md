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
