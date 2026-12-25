import { globSync } from "node:fs";
import { restoreIndexes, site } from "./src/books.mjs";
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

// Starlight calls its themes "light" and "dark". The copied tokens use the app names.
const appThemeNames = {
  name: "app-theme-names",
  enforce: "pre",
  transform(code, id) {
    if (!id.split("?")[0].endsWith("/src/theme/tokens.css")) return;
    return code
      .replaceAll('[data-theme="fluxomni"]', ':root[data-theme="light"]')
      .replaceAll('[data-theme="fluxomni-dark"]', ':root[data-theme="dark"]');
  },
};

export default defineConfig({
  site,
  build: { format: "file" },
  trailingSlash: "never",
  vite: { plugins: [appThemeNames] },
  integrations: [
    {
      name: "book-indexes",
      hooks: { "astro:build:generated": restoreIndexes },
    },
    starlight({
      title: "Fluxomni Docs",
      favicon: "/" + globSync("favicon-*.svg", { cwd: "book" })[0],
      customCss: [
        "./src/theme/fonts.css",
        "./src/theme/tokens.css",
        "./src/theme.css",
      ],
      components: {
        SiteTitle: "./src/Brand.astro",
        PageTitle: "./src/Title.astro",
      },
      pagination: false,
    }),
  ],
});
