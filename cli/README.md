# Release fluxomnictl

The CLI uses SemVer and its own GitHub releases. Application installers select the promoted CLI independently of the application version. A merge alone never publishes binaries.

## Build and test

Use Python 3.10 or later and uv. Run these commands from the repository root on Linux.

```bash
uv sync --locked --group build
uv run --locked --with-requirements scripts/requirements-test.txt pytest tests/test_fluxomnictl.py tests/test_cli_release.py
./scripts/build-cli.sh
python3 cli/smoke.py dist/fluxomnictl-v0.1.0-linux-amd64
```

The CLI workflow builds and runs each architecture on a native runner. PR artifacts have no production signing authority. Keep build outputs outside the repository when running the full installer fixtures.

## First release

1. Configure a protected GitHub environment named `cli-release` for main with required approval. Store the Ed25519 private PEM as environment secret `CLI_SIGNING_KEY`. Store the matching public PEM in the repository variable `CLI_PUBLIC_KEY`. Keep the private key out of the source tree and build jobs.
2. Run the CLI workflow manually from main with `v0.1.0`. It builds both binaries with the public key, signs SHA256SUMS and publishes `cli-v0.1.0` without changing the latest application release.
3. Download both binaries, SHA256SUMS and SHA256SUMS.sig. Use a trusted copy of the public key. Verify the release before promotion.

```bash
openssl pkeyutl -verify -pubin -inkey trusted.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
sha256sum -c SHA256SUMS
```

4. In a separate promotion PR run `PUBLIC_KEY="$(cat trusted.pem)" python3 cli/configure-key.py` from the repository root. Check the key against the trusted copy and set `cli/stable` to the verified version. Test the launcher on a disposable host before merging. Before this PR the launcher installs a Python archive. After promotion it requires a signed binary and never falls back to source on verification failure.

## Later releases

Change VERSION in scripts/cli_main.py, run `uv lock`, and submit the update. After merge, repeat publication and verification, then update cli/stable in a promotion PR. Do not reuse a version tag. The workflow rejects a changed signing key. Key rotation needs a separate trust update.

A failed download or signature check leaves the current executable in place. For recovery use `fluxomnictl self-update --rollback`. If the executable cannot run, inspect and restore the trusted fluxomnictl.previous file in the same directory.
