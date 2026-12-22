import {
  globSync,
  readFileSync,
  mkdirSync,
  renameSync,
  writeFileSync,
} from "node:fs";

export const site =
  process.env.DOCS_SITE ?? "https://fluxomni-starlight.pages.dev";

const sections = {
  deployment: "Deployment",
  "user-guide": "Operate",
  "getting-started": "Maintain",
  scenarios: "Scenarios",
  ai: "AI setup",
  "agent-context": "Agent context",
  api: "API reference",
};

function section(path) {
  if (
    [
      "index.html",
      "getting-started/quick-start.html",
      "getting-started/first-stream.html",
    ].includes(path)
  )
    return "Get started";
  return sections[path.split("/")[0]] ?? "Releases";
}

// Use the generated table of contents for each release. Older books omit newer topics.
export function chapters() {
  const routes = [];
  for (const toc of globSync("**/toc.html", { cwd: "book" })) {
    const prefix = toc.slice(0, -"toc.html".length);
    const html = readFileSync("book/" + toc, "utf8");
    const groups = new Map();
    const files = new Set();
    for (const [, path, text] of html.matchAll(
      /<a href="([^"]+\.html)"[^>]*>(.*?)<\/a>/g,
    )) {
      if (files.has(path)) continue;
      files.add(path);
      const group = section(path);
      if (!groups.has(group)) groups.set(group, []);
      const label = text
        .replace(/<strong.*?<\/strong>/, "")
        .replace(/<[^>]+>/g, "")
        .trim()
        .replaceAll("&amp;", "&");
      groups
        .get(group)
        .push({
          label,
          link:
            "/" +
            prefix +
            path.replace(/index\.html$/, "").replace(/\.html$/, ""),
        });
    }
    for (const path of files) {
      const file = prefix + path;
      const sidebar = Array.from(groups, ([label, items]) => ({
        label,
        items,
        collapsed: label !== section(path),
      }));
      sidebar.push({
        label: "Print full book",
        link: "/" + prefix + "print.html",
      });
      routes.push({
        params: {
          slug:
            file === "index.html"
              ? undefined
              : file.replace(/index\.html$/, "").replace(/\.html$/, ""),
        },
        props: { file, prefix, path, sidebar },
      });
    }
  }
  return routes;
}

// Astro's file format flattens nested indexes. Restore them before Pagefind runs
// so relative links, assets and indexed URLs resolve inside the right book.
export function restoreIndexes({ dir }) {
  const indexes = new Map();
  const pages = chapters();
  for (const {
    props: { file },
  } of pages) {
    if (!file.endsWith("/index.html")) continue;
    const flat = file.replace(/\/index\.html$/, ".html");
    mkdirSync(new URL("./", new URL(file, dir)), { recursive: true });
    renameSync(new URL(flat, dir), new URL(file, dir));
    indexes.set("/" + flat, "/" + file.slice(0, -"index.html".length));
  }
  for (const {
    props: { file },
  } of pages) {
    const output = new URL(file, dir);
    const html = readFileSync(output, "utf8");
    writeFileSync(
      output,
      html.replace(
        /href="(https?:\/\/[^/"]+)?(\/[^"]+\.html)"/g,
        (match, origin, url) => {
          if (origin && new URL(origin).origin !== new URL(site).origin)
            return match;
          return indexes.has(url)
            ? 'href="' + (origin || "") + indexes.get(url) + '"'
            : match;
        },
      ),
    );
  }
}
