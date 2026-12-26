import {
  cpSync,
  globSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { posix as path } from "node:path";
import { Marked, Renderer } from "marked";
import GithubSlugger from "github-slugger";
const repo = "https://github.com/Stephanvs/gutted";
const read = (file) => readFileSync(file, "utf8");
cpSync("public", "dist", { recursive: true });
for (const [pkg, variant] of [
  ["@fontsource/anton", "400"],
  ["@fontsource/ibm-plex-mono", "400"],
  ["@fontsource-variable/dm-sans", "wght"],
]) {
  const name = path.basename(pkg);
  cpSync(
    "node_modules/" +
      pkg +
      "/files/" +
      name +
      "-latin-" +
      variant +
      "-normal.woff2",
    "dist/" + name + ".woff2",
  );
  cpSync("node_modules/" + pkg + "/LICENSE", "dist/" + name + "-license.txt");
}
const pages = new Map([
  ["README.md", "Getting started"],
  ["docs/cli.md", "Command line"],
  ["docs/features.md", "Feature scoreboard"],
  ["docs/architecture.md", "Architecture"],
  ["docs/roadmap.md", "Roadmap"],
  ["docs/README.md", "Feature index"],
]);
for (const file of globSync("docs/**/*.md", { cwd: ".." })
  .map((x) => x.replaceAll("\\", "/"))
  .sort()) {
  if (!pages.has(file))
    pages.set(
      file,
      file.includes("/design/")
        ? "Decompiler design"
        : read("../" + file)
            .split(/\r?\n/)[0]
            .replace(/^# /, ""),
    );
}
function route(file) {
  if (file === "README.md") return "/docs/";
  if (file === "docs/README.md") return "/docs/feature-index/";
  return "/" + file.replace(/(\/README)?\.md$/, "/");
}
const template = read("layout.html");
function render(url, title, content) {
  mkdirSync("dist" + url, { recursive: true });
  writeFileSync(
    "dist" + url + "index.html",
    template
      .replace("{{title}}", title)
      .replace("{{url}}", url)
      .replace("{{content}}", () => content),
  );
}
render("/", "Gutted — Reverse engineering in Blood", read("home.html"));
for (const [file, title] of pages) {
  const slugger = new GithubSlugger();
  const md = new Marked({
    renderer: {
      heading({ tokens, depth, text }) {
        const id = slugger.slug(text.replaceAll("`", ""));
        return `<h${depth} id="${id}">${this.parser.parseInline(tokens)}</h${depth}>`;
      },
      link(token) {
        if (!/^(?:[a-z]+:|#|\/)/i.test(token.href)) {
          const [relative, hash] = token.href.split("#");
          const target = path.join(path.dirname(file), relative);
          token.href =
            (pages.has(target)
              ? route(target)
              : pages.has(target + "/README.md")
                ? route(target + "/README.md")
                : repo + "/blob/main/" + target) + (hash ? "#" + hash : "");
        }
        return false;
      },
      table(token) {
        return (
          '<div class="scroll">' +
          Renderer.prototype.table.call(this, token) +
          "</div>"
        );
      },
    },
  });
  const nav = Array.from(
    pages,
    ([key, label]) =>
      `<a href="${route(key)}" ${key === file ? 'aria-current="page"' : ""}>${label}</a>`,
  ).join("");
  const body = md.parse(read("../" + file).replace(/^> \[!NOTE\]\r?\n/gm, ""));
  render(
    route(file),
    title + " — Gutted",
    `<main class="docs"><aside><details open><summary>Documentation</summary><nav>${nav}</nav></details></aside><article>${body}<hr><a href="${repo}/blob/main/${file}">View source</a></article></main>`,
  );
}
writeFileSync(
  "dist/404.html",
  template
    .replace("{{title}}", "Page missing")
    .replace("{{url}}", "/404")
    .replace(
      "{{content}}",
      '<main><h1>404 · Page missing</h1><a href="/docs/">Browse the docs</a></main>',
    ),
);
