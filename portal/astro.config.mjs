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
    const rename = (light, dark) =>
      code
        .replaceAll('[data-theme="fluxomni"]', light)
        .replaceAll('[data-theme="fluxomni-dark"]', dark);
    const screen = rename(':root[data-theme="light"]', ':root[data-theme="dark"]');
    // Paper is always light, also when the reader uses the dark theme.
    const print = rename(":root[data-theme]", ":not(*)");
    return `${screen}\n@media print {\n${print}\n}`;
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
        "./src/theme/parts.css",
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
