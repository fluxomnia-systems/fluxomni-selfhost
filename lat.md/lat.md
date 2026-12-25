# Self-host deployment

Internal contracts for the public installer and deployment assets. Operator instructions live in `docs/src/`.

- [[installation]] — Container limits, installation behavior, and regression checks.

## Documentation language

Write public docs in simple English with short sentences, common words, and no idioms. Keep technical meaning, UI labels, commands, links, and release facts unchanged.

Apply this style to the repository README and the mdBook guides in `docs/src/`. Explain technical terms when needed. Prefer direct instructions over abstract interface or marketing terms. Keep headings stable so existing links still work.

Run `make lint.ci` after editing public docs. It builds the book, checks local Markdown links, and checks Markdown style.

## Capacity planning

The public sizing guide presents a measured relay workload and explicit planning extrapolations, with matching examples in the operator scenarios.

[[docs/src/getting-started/sizing.md|The sizing guide]] shows the one-hour four-route, 48-output measurement beside 2×, 4×, and 8× estimates. The estimates scale media-container budgets, active routes, outputs, and payload under stated workload and CPU assumptions. Whole-host overhead and physical network limits remain separate.

[[docs/src/scenarios/multistream-agency.md|The agency scenario]] applies the same budgets to client routes. [[docs/src/scenarios/power-creator.md|The creator scenario]] calculates outgoing payload from bitrate and destinations. [[docs/src/scenarios/distributed-fleet.md|The fleet scenario]] marks its combined-node example as an estimate.

- [[agent-context]] — Offline operator context and public contract checks.

## Public guide URLs

The app depends on permanent guide URLs. Keep the published paths and version suffixes in `PUBLISHED_GUIDES` when a chapter moves. Update its destination in `GUIDES` and preserve existing bookmarks.

The versioned build checks each chapter and anchor before it writes Cloudflare Pages redirects. The sitemap lists stable chapters only. Source links open the tagged Markdown for releases and the main branch editor for edge.

## Starlight documentation

Starlight renders every chapter in the stable, tagged and edge books. mdBook supplies Markdown rendering, original paths, anchors, assets, print pages and version links.

Run `bash build.sh` from `portal/` in a clean checkout with release tags, mdBook 0.5.2 and Node from `portal/.node-version`. The build reads each book's own table of contents and restores directory indexes before Pagefind runs. Search covers all books. Results include the release, support a Version filter and give more weight to stable chapter titles.

The portal uses the look of the app. `portal/src/theme/` is an unchanged copy of `packages/ui/theme` from the app repository, with color tokens, IBM Plex Sans and shared page parts such as the signal bar. Do not edit the copy. Change the app repository; a workflow there then opens a pull request here. A small Vite step in `portal/astro.config.mjs` renames the two theme selectors, because Starlight uses `light` and `dark`. It also makes printed chapters light in both themes. `portal/src/theme.css` maps the tokens to Starlight variables. A blue bar marks the current page in the sidebar. The error page and print views keep the mdBook look.

The check compares each chapter with the mdBook input, verifies local destinations, checks original files and redirect rules and requires the search index count to match the chapter count. Keep the public sitemap limited to stable chapters. See `.github/workflows/README.md` for preview and deployment settings.
