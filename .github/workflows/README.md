# Workflow checks

The Installer workflow runs when installer, Compose, test or helper sources change. It checks shell syntax and ShellCheck, runs Ruff for Python helpers, tests the public install proxy and runs the full installer test suite.

Credential replacement uses `scripts/node-credentials.py`; changes to that helper run the same checks and the saved-candidate recovery tests in `tests/test_node_credentials.py`.

## Documentation hosting

Cloudflare Pages builds `fluxomnia-systems/fluxomni-selfhost` from GitHub.
The `fluxomni-docs-git` project publishes `main` and previews `ai/docs-pages`.
GitHub Actions checks the book without deployment credentials.

The Pages build fetches tags, installs mdBook 0.5.2 and runs
`python3 scripts/build-versioned-docs.py --output site`. Publish the `site`
directory. Retry the main build after publishing a release tag if the merge
built before the tag existed. Check the stable book and its version switcher.

Keep application links under `/go/<topic>` and `/go/<topic>/v<version>`.
Change chapter destinations in `GUIDES` when moving documentation. The build
checks the targets and emits temporary redirects so bookmarks follow moves.
