# Workflow checks

The Installer workflow runs when installer, Compose, test or helper sources change. It checks shell syntax and ShellCheck, runs Ruff for Python helpers, tests the public install proxy and runs the full installer test suite.

Credential replacement uses `scripts/node-credentials.py`; changes to that helper run the same checks and the saved-candidate recovery tests in `tests/test_node_credentials.py`.

## Documentation hosting

Cloudflare Pages builds `fluxomnia-systems/fluxomni-selfhost` from GitHub.
The `fluxomni-docs-git` project publishes `main` and previews `ai/docs-pages`.
GitHub Actions checks the book without deployment credentials.

Fetch tags and install mdBook 0.5.2 before either build. Run the portal
with the Node version from `portal/.node-version`. Skip automatic dependency
installation because `portal/build.sh` uses the lockfile.

- Preview on `fluxomni-starlight` from `ai/docs-starlight`. Run
  `cd portal && bash build.sh` and publish `portal/dist`. Keep `DOCS_SITE`
  unset for the preview. It sends a noindex header.
- For the approved production switch, use the same command and output
  with `DOCS_SITE=https://docs.fluxomni.io` in the production environment.
  Keep the existing domain. Verify the guide redirects, old HTML links,
  search filters, version switching, media and sitemap on the public host.
- For rollback, restore the previous Pages deployment and its build command
  `python3 scripts/build-versioned-docs.py --output site` with output `site`.
  Retry the main build if a release tag was published after its merge.

Keep application links under `/go/<topic>` and `/go/<topic>/v<version>`.
Change chapter destinations in `GUIDES` when moving documentation. The build
checks the targets and emits temporary redirects so bookmarks follow moves.
