import { globSync } from "node:fs";
import { restoreIndexes, site } from "./src/books.mjs";
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

export default defineConfig({
  site,
  build: { format: "file" },
  trailingSlash: "never",
  integrations: [
    {
      name: "book-indexes",
      hooks: { "astro:build:generated": restoreIndexes },
    },
    starlight({
      title: "Fluxomni Docs",
      favicon: "/" + globSync("favicon-*.svg", { cwd: "book" })[0],
      customCss: ["./src/theme.css"],
      components: {
        SiteTitle: "./src/Brand.astro",
        PageTitle: "./src/Title.astro",
      },
      pagination: false,
    }),
  ],
});
