# Documentation portal plan

Keep mdBook on docs.fluxomni.io while we compare it with a Starlight preview. A change of generator needs a separate decision after review. Keep Markdown in `docs/src` as the shared source.

## 1. Protect published links and fix the current site

Start with the existing Cloudflare Pages build. Keep each improvement useful even if we stay with mdBook.

- Treat every published URL as permanent. Freeze the seven stable guide names and twenty versioned aliases independently of the generator. Check the HTTP 302, final topic, version and fragment. Keep missing historical topics on their existing fallback.
- Save a reviewed inventory from the production build and earlier releases. Include the root, stable chapters, tagged books, edge, direct HTML links, clean paths, print pages, old redirects, images, downloads, videos and heading IDs. Include external links from installed clients and bookmarks when known. Never regenerate the baseline from the candidate during comparison.
- Fix duplicated source paths in GitHub links. Check that release pages open the matching tag and edge opens the editable file on main. Generate a sitemap of canonical stable pages and a robots file. Keep edge and previews out of search results.
- Run the inventory against each build and its HTTPS preview. Check case, trailing slashes, query strings, old anchors, redirect loops, soft 404s and version switches. A successful response for the wrong chapter is a failure. Keep old paths and IDs when moving content.
- Review Cloudflare Web Analytics separately. Document the data collected and get approval before enabling it.

Exit when the current build has a repeatable link report, the app aliases pass, and a test removal of a published topic, version or anchor fails. Keep any gaps in the inventory visible.

## 2. Compare Starlight on a Cloudflare preview

Use an isolated Git-backed Pages project with no custom domain. The current production project builds mdBook from main and previews only ai/docs-pages. Keep its build command, DNS and release process unchanged.

1. Pin Node and package versions and commit a lockfile. Build a static Astro Starlight site from a branch using the same tagged Markdown and assets as mdBook. Keep generated files out of the source tree. Record the source commit, book versions and preview URL.
2. Start with the homepage, Quick Start, Routes, Rundowns, Artifacts and troubleshooting. Test a tagged guide, a missing historical chapter and edge. Keep mdBook output for all other paths in the preview. Check relative links, raw HTML, tables, code, images and video.
3. Try a branded header, keyboard search, a compact version selector, section navigation and an article outline. Group homepage tasks by installation, operation and maintenance. Keep the current chapter when switching versions where possible.
4. Send noindex headers on the preview. Run the same URL report against both builds. Test keyboard navigation, focus, mobile navigation, light and dark themes, search, playback and deep links. Capture full pages at phone and desktop widths.
5. Compare task completion, broken links, accessibility, page weight, build time and author effort. Include an mdBook theme option. Document any hand-written content conversions and their maintenance cost.

Stop with a preview URL, comparison report and recommendation. Leave production on mdBook. A successful prototype alone does not authorize migration.

## 3. Complete the selected design

After approval, apply the chosen layout to all chapters. Preserve version-specific content and every existing URL. Add contextual guide aliases only after their targets exist. Keep captions and written steps with walkthroughs. Evaluate Markdown exports, AI discovery and media hosting separately.

Before release, run the full inventory against the complete candidate. Verify search, downloads and the app links in a browser. Require zero unexplained differences and explicit production approval. Record the last working Pages deployment. Verify the public host again after release and restore the previous deployment if checks fail.
