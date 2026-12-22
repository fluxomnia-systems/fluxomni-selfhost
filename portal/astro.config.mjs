import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

export default defineConfig({
  site: "https://fluxomni-starlight.pages.dev",
  build: { format: "file" },
  trailingSlash: "never",
  integrations: [
    starlight({
      title: "Fluxomni Docs",
      customCss: ["./src/theme.css"],
      components: { SiteTitle: "./src/Brand.astro" },
      pagination: false,
      sidebar: [
        {
          label: "Get started",
          items: [
            { label: "Overview", link: "/" },
            { label: "Quick start", link: "/getting-started/quick-start" },
            { label: "First stream", link: "/getting-started/first-stream" },
            { label: "Deployment", link: "/deployment/overview" },
          ],
        },
        {
          label: "Operate",
          items: [
            { label: "Routes", link: "/user-guide/routes" },
            { label: "Rundowns", link: "/user-guide/rundowns" },
            { label: "Artifacts", link: "/user-guide/artifacts" },
            { label: "Fleet", link: "/user-guide/fleet" },
            { label: "Settings", link: "/user-guide/settings" },
          ],
        },
        {
          label: "Maintain",
          items: [
            {
              label: "Troubleshooting",
              link: "/getting-started/troubleshooting",
            },
            { label: "Monitoring", link: "/getting-started/monitoring" },
            { label: "Backup and restore", link: "/getting-started/backup" },
            { label: "Full book", link: "/print.html" },
          ],
        },
      ],
    }),
  ],
});
