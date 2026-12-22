# Starlight preview results

[Open the preview](https://fluxomni-starlight.pages.dev/). Keep production on mdBook while we compare a custom mdBook theme. Starlight gives us a useful navigation design, but this prototype depends on two generators.

## Scope and build

The Git-backed Pages project `fluxomni-starlight` builds `ai/docs-starlight` without a custom domain. The production project and DNS are unchanged. The preview uses the same mdBook 0.5.2 setup and tags as production. Set Node to the version in `portal/.node-version`, run `cd portal && bash build.sh` from a clean checkout and publish `portal/dist`.

The baseline is self-host commit `cdd8b1a`. Stable is v26.4.1. The build also includes v26.4.0, v26.3.2 and edge. The first preview at `1c5d45f` covered the homepage, Quick Start, Routes, Rundowns, Artifacts and Troubleshooting. Tagged pages, edge and all other chapters keep mdBook. Expect a layout change when leaving the sample.

## Findings

The strongest improvements are the task links on the homepage, the article outline and the compact version selector. The toolbar supports keyboard search. Starlight search covers only the sample. The original book still has broader search and navigation.

| Check | Result |
| --- | --- |
| Output | All 880 baseline paths remained. The build checks article IDs and media paths on the six pages and compares existing non-HTML files byte for byte. |
| Public links | All 27 guide redirects reached their expected destinations on the preview. Sampled responses included noindex. Historical paths outside the current build still need an independent inventory. |
| Browser | Chromium at 1440 and 390 pixels opened all six pages in light and dark layouts respectively. Long shell commands scroll inside their blocks. Ctrl+K found Rundowns. |
| Playback and versions | The Routes deep link reached the workspace heading. Video played. Switching to v26.4.0 kept Routes. Rundowns on v26.3.2 opened that book's home. Edge opened separately. |
| Uncompressed HTML | Homepage grew from 27,142 to 29,476 bytes. Routes grew from 40,046 to 41,328 bytes. This excludes scripts, styles and media. |
| Local build | The versioned mdBook build took about 2.5 seconds. Astro added about 1.3 seconds before indexing, plus dependency installation and output checks. These are individual runs. |

Two production links returned 404 during the comparison. The preview sends the homepage Scenarios link to `/scenarios/` and the Quick Start deployment link to `/deployment/overview.html`. Fix these in the shared build separately so existing releases benefit.

## Decision still open

Authors keep one Markdown source. The preview reads generated HTML and relies on mdBook markup for headings, version links and source links. A template change can break that extraction. Search scope, code copy controls, navigation outside the sample and full keyboard and screen reader checks need work before migration.

Try the same header, version picker and article outline in mdBook. Compare the two versions with operators who need to install Fluxomni, find a route control and recover a stream. The current checks cover functional paths, not measured user task times. Require complete historical link coverage and explicit approval before switching production.
