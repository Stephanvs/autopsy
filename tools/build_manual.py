"""Bundle the public Gutted guides into one searchable, offline HTML manual."""

import argparse
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
# Include the supporting guides linked from the public documentation. Links in
# Markdown never decide which files the generator is allowed to read.
SUPPORT = ("samples/README.md", "library/README.md", "library/corrections/README.md",
           "library/types/SOURCES.md", "core/debuginfo/testdata/README.md")
HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[^~`]*$")
ITEM = re.compile(r"^ {0,3}([-+*]|\d+[.])\s+(.+)$")
RULE = re.compile(r"^:?-{3,}:?$")
INLINE = re.compile(r"(`+)(.+?)\1|\[([^\]\n]+)\]\(([^)\n]+)\)|\*\*([^*\n]+)\*\*|(?<!\w)\*([^*\n]+)\*(?!\w)")


def slug(text):
    return re.sub(r"[^\w -]", "", text.lower()).replace(" ", "-") or "section"


def unique(base, used):
    key = base
    suffix = 0
    while key in used:
        suffix += 1
        key = f"{base}-{suffix}"
    return key


def cells(line):
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def blocks(text):
    """Parse the Markdown used in the guides. Unknown blocks stay readable as prose."""
    lines = text.splitlines()
    pos = 0
    while pos < len(lines):
        line = lines[pos]
        pos += 1
        if not line.strip():
            continue
        if match := FENCE.fullmatch(line):
            fence = match[1]
            code = []
            while pos < len(lines):
                part = lines[pos]
                pos += 1
                if part.strip() == fence:
                    break
                code.append(part)
            yield "code", "\n".join(code)
        elif match := HEADING.fullmatch(line):
            yield "h" + str(len(match[1])), match[2].strip()
        elif (line.startswith("|") and pos < len(lines) and lines[pos].startswith("|")
              and all(RULE.fullmatch(cell) for cell in cells(lines[pos]))):
            table = [cells(line)]
            pos += 1
            while pos < len(lines) and lines[pos].startswith("|"):
                table.append(cells(lines[pos]))
                pos += 1
            yield "table", table
        elif match := ITEM.fullmatch(line):
            ordered = match[1].endswith(".")
            items = [match[2]]
            while pos < len(lines) and (other := ITEM.fullmatch(lines[pos])) and other[1].endswith(".") == ordered:
                items.append(other[2])
                pos += 1
            yield "ol" if ordered else "ul", (match[1].rstrip("."), items)
        elif line.startswith(">"):
            quote = [line[1:].strip()]
            while pos < len(lines) and lines[pos].startswith(">"):
                quote.append(lines[pos][1:].strip())
                pos += 1
            if quote[0] == "[!NOTE]":
                quote[0] = "**Note**"
            yield "blockquote", " ".join(quote)
        else:
            paragraph = [line]
            while pos < len(lines):
                part = lines[pos]
                if (not part.strip() or part.startswith((">", "|")) or HEADING.fullmatch(part)
                        or FENCE.fullmatch(part) or ITEM.fullmatch(part)):
                    break
                paragraph.append(part)
                pos += 1
            yield "p", " ".join(paragraph)


@dataclass
class Section:
    tag: str
    title: str
    anchor: str
    content: list = field(default_factory=list)


@dataclass
class Article:
    path: str
    anchor: str
    sections: list = field(default_factory=list)
    headings: dict = field(default_factory=dict)

    def heading(self, tag, title):
        key = unique(slug(title), self.headings)
        target = self.anchor if not self.sections else self.anchor + "--" + key
        self.headings[key] = target
        self.sections.append(Section(tag, title, target))


def articles(root):
    root = Path(root).resolve()
    paths = ["README.md", *sorted(p.relative_to(root).as_posix() for p in (root / "docs").rglob("*.md"))]
    paths.extend(name for name in SUPPORT if (root / name).is_file())
    guides, seen = {}, set()
    for path in paths:
        file = (root / path).resolve()
        if not file.is_relative_to(root):
            raise ValueError(f"Guide outside the source tree: {path}")
        stem = path.removesuffix("/README.md").removesuffix(".md").replace("/", "-")
        # Reserve a double dash for the section separator.
        key = unique("guide-" + re.sub("-+", "-", slug(stem)), seen)
        seen.add(key)
        article = Article(path, key)
        for tag, value in blocks(file.read_text(encoding="utf-8-sig")):
            if tag.startswith("h"):
                article.heading(tag, value)
            else:
                if not article.sections:
                    article.heading("h1", file.stem)
                article.sections[-1].content.append((tag, value))
        if not article.sections:
            article.heading("h1", file.stem)
        guides[path] = article
    return guides


def destination(guides, article, link):
    path, _, fragment = link.partition("#")
    key = posixpath.normpath(posixpath.join(posixpath.dirname(article.path), unquote(path))) if path else article.path
    target = guides.get(key) or guides.get(posixpath.normpath(posixpath.join(key, "README.md")))
    if target:
        return target.headings.get(unquote(fragment), target.anchor)


def inline(text, resolve, nested=False):
    """Emit only known markup. The sole possible href is a generated fragment."""
    parts, last = [], 0
    for match in INLINE.finditer(text):
        parts.append(escape(text[last:match.start()]))
        _, code, label, link, strong, emphasis = match.groups()
        if code is not None:
            parts.append(f"<code>{escape(code)}</code>")
        elif label is not None and not nested:
            target = resolve(link)
            name = inline(label, resolve, True)
            if target:
                parts.append(f'<a href="#{target}">{name}</a>')
            else:
                parts.append(f'<span title="{escape(link)}">{name}</span>')
        elif strong or emphasis:
            tag = "strong" if strong else "em"
            parts.append(f"<{tag}>{inline(strong or emphasis, resolve, True)}</{tag}>")
        else:
            parts.append(escape(match[0]))
        last = match.end()
    return "".join(parts) + escape(text[last:])


def block(tag, value, resolve):
    if tag == "code":
        return f'<pre tabindex="0"><code>{escape(value)}</code></pre>'
    if tag == "table":
        def row(values, cell):
            return "<tr>" + "\n".join(f"<{cell}>{inline(item, resolve)}</{cell}>" for item in values) + "</tr>"
        header = row(value[0], "th")
        body = "\n".join(row(values, "td") for values in value[1:])
        return (f'<div class="table" tabindex="0"><table><thead>{header}</thead>\n'
                f'<tbody>{body}</tbody></table></div>')
    if tag in ("ul", "ol"):
        start, items = value
        attribute = f' start="{start}"' if tag == "ol" and start != "1" else ""
        body = "\n".join(f"<li>{inline(item, resolve)}</li>" for item in items)
        return f"<{tag}{attribute}>{body}</{tag}>"
    return f"<{tag}>{inline(value, resolve)}</{tag}>"


def render(root):
    guides = articles(root)
    contents, pages = [], []
    for article in guides.values():
        def resolve(link):
            return destination(guides, article, link)
        title = escape(article.sections[0].title)
        contents.append(f'<li><a href="#{article.anchor}">{title}</a></li>')
        pages.append(f'<article aria-labelledby="{article.anchor}" data-path="{escape(article.path)}">')
        pages.append('<a class="back" href="#navigation">↑ Contents</a>')
        for i, section in enumerate(article.sections):
            tag, anchor = section.tag, section.anchor
            label = inline(section.title, resolve, True)
            pages.append(f'<section><{tag} id="{anchor}" tabindex="-1"><a href="#{anchor}">{label}</a></{tag}>')
            if i == 0 and len(article.sections) > 1:
                links = "\n".join(f'<li><a href="#{s.anchor}">{escape(s.title)}</a></li>' for s in article.sections[1:])
                pages.append(f"<details><summary>In this article</summary><ul>{links}</ul></details>")
            pages.append('<div class="prose">')
            pages.extend(block(kind, value, resolve) for kind, value in section.content)
            pages.append("</div></section>")
        pages.append("</article>")
    return HEADER + "\n".join(contents) + CONTENT + "\n".join(pages) + FOOTER


def build(root, output):
    page = render(root)
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8", newline="\n")
    return path


HEADER = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Gutted · Offline manual</title>
<style>
:root { color-scheme:light; --ink:#192f34; --paper:#fcfbf6; --soft:#efefe7; --edge:#d8d9cf;
    --link:#006853; --muted:#526567; --mint:#89e3bc; --rail:#142d32;
    --mono:'Cascadia Mono',Consolas,monospace; --sans:'Segoe UI',Helvetica,sans-serif }
* { box-sizing:border-box }
body { margin:0; display:grid; grid-template-columns:19rem minmax(0,1fr);
    color:var(--ink); background:var(--paper); font:1.13rem/1.65 Charter,Georgia,serif; overflow-wrap:anywhere }
a { color:var(--link); text-underline-offset:.18em }
a:hover { text-decoration-thickness:2px }
:focus-visible { outline:3px solid #d88a26; outline-offset:3px }
.skip { position:absolute; z-index:2; left:12px; top:-8rem; background:var(--paper); padding:.75rem }
.skip:focus { top:12px }
aside { position:sticky; top:0; align-self:start; height:100vh; height:100dvh; display:flex; flex-direction:column;
    color:#e4efea; background:var(--rail); font:1rem/1.4 var(--sans) }
aside header { padding:1.45rem 1.25rem 1rem; border-bottom:1px solid #375157 }
aside header a { display:flex; align-items:baseline; gap:.75rem; font:bold 1.65rem Charter,Georgia,serif }
aside header span { font: .78rem var(--mono); color:var(--mint) }
aside a { text-decoration:none; color:inherit }
aside nav { overflow:auto; overscroll-behavior:contain; scrollbar-color:#597974 var(--rail); padding:1rem .7rem 2rem }
aside nav a { display:block; padding:.46rem .65rem; border-left:3px solid transparent }
aside nav a:hover, aside nav a[aria-current] { color:white; background:#234347; border-color:var(--mint) }
aside ol { list-style:none; margin:0; padding:0 }
aside summary, #count { color:var(--mint); font-weight:600; padding:.2rem .65rem .65rem }
summary { cursor:pointer }
#manual-search { width:100%; border:1px solid #678781; color:white; background:#203c40; padding:.7rem;
    margin-top:1.2rem; border-radius:4px; font:inherit }
#manual-search::placeholder { color:#c6d6d4 }
#results small { display:block; margin-top:.3rem; color:#c4d6d0; font-size:.86rem }
#results a { padding-block:.8rem; border-bottom:1px solid #375157 }
mark { background:#fae49e; color:#2b2924 }
main { width:100%; max-width:58rem; justify-self:center; padding:0 clamp(1.2rem,4vw,4rem) 20vh; min-width:0 }
article { padding-block:2.7rem 4rem; border-bottom:2px solid var(--ink) }
.back { float:right; margin:.6rem 0 .4rem 1rem; font: .87rem var(--sans) }
h1,h2,h3,h4,h5,h6 { line-height:1.18; letter-spacing:-.025em; scroll-margin-top:1.25rem; margin:2em 0 .65em }
h1 { margin-top:0; font-size:clamp(2rem,4.4vw,3.8rem) }
h2 { font-size:1.65em; border-top:1px solid var(--edge); padding-top:1.15rem }
h3 { font-size:1.24em }
:is(h1,h2,h3,h4,h5,h6) a { color:inherit; text-decoration:none }
:is(h1,h2,h3,h4,h5,h6) a:hover, :target > a { color:var(--link); text-decoration:underline }
main details { color:var(--link); font: .95rem/1.6 var(--sans); padding-bottom:.5rem }
main details ul { padding-left:1.3rem }
p { margin:.85em 0 }
li + li { margin-top:.22em }
blockquote { border-left:3px solid var(--link); padding:.75rem 1rem; background:var(--soft); margin:1.4rem 0 }
blockquote strong:first-child { color:var(--link); display:block }
code { font:.86em/1.55 var(--mono); background:var(--soft); padding:.05em .22em; border-radius:3px }
pre { overflow:auto; background:#142d32; color:#dcf6e8; padding:1.1rem; border-radius:5px; line-height:1.4 }
pre code { color:inherit; background:none; padding:0 }
.table { overflow:auto; margin:1rem 0 }
table { width:100%; border-collapse:collapse; text-align:left; font:.95rem/1.5 var(--sans); overflow-wrap:normal }
th,td { vertical-align:top; border-bottom:1px solid var(--edge); padding:.6rem .7rem }
th { background:var(--soft) }
@media (prefers-color-scheme:dark) {
    :root { color-scheme:dark; --paper:#112126; --ink:#e4edeb; --edge:#395052; --soft:#1d3439; --link:#89e3bc }
}
@media (max-width:760px) {
    body { display:block; font-size:1.06rem }
    aside { position:static; height:auto; max-height:72vh; max-height:72dvh }
    aside header { padding:1rem }
    aside nav { padding:.6rem .4rem }
    aside summary { padding:.35rem .65rem }
    article { padding-top:1.5rem }
}
@media print {
    body { display:block; background:white; color:black; font-size:11pt }
    aside,.skip,.back,main details { display:none }
    article { break-before:page; padding:0; border:0 }
    main { padding:0; max-width:none }
    pre,.table { overflow:visible }
    pre { white-space:pre-wrap; color:black }
    table { font-size:9pt; overflow-wrap:anywhere }
}
</style>
</head>
<body>
<a href="#manual" class="skip">Skip to manual</a>
<aside id="navigation" tabindex="-1">
<header>
<a href="#manual">Gutted <span>Offline manual</span></a>
<input type="search" hidden id="manual-search" aria-label="Search the manual" placeholder="Search the manual    /"
       autocomplete="off" aria-controls="results" aria-keyshortcuts="/" maxlength="160">
<noscript>Use Find in page to search the manual.</noscript>
</header>
<nav aria-label="Manual">
<div id="count" role="status" hidden></div>
<ol id="results" aria-label="Search results" hidden></ol>
<details id="chapters" open><summary>Contents</summary><ol>
"""

CONTENT = """</ol></details>
</nav>
</aside>
<main id="manual" tabindex="-1">
"""

FOOTER = r"""</main>
<script>
'use strict';
const byId = id => document.getElementById(id);
const field = byId('manual-search'), results = byId('results'), count = byId('count'), chapters = byId('chapters');
const sections = Array.from(document.querySelectorAll('main section'), section => {
    const heading = section.firstElementChild, article = section.closest('article');
    const title = byId(article.getAttribute('aria-labelledby'));
    const label = (title === heading ? '' : title.textContent + ' · ') + heading.textContent;
    const text = section.querySelector('.prose').textContent.replace(/\s+/g,' ').trim();
    return {id:heading.id, label, text, key:label.toLowerCase(), body:text.toLowerCase()};
});
function updateLocation() {
    let fragment = location.hash.slice(1);
    try { fragment = decodeURIComponent(fragment); } catch { fragment = ''; }
    const target = byId(fragment)?.closest('article');
    const id = (target || document.querySelector('article')).getAttribute('aria-labelledby');
    for (const link of chapters.querySelectorAll('a')) {
        if (link.getAttribute('href') === '#' + id) link.setAttribute('aria-current','page');
        else link.removeAttribute('aria-current');
    }
}
function search() {
    const query = field.value.trim().toLowerCase().replace(/\s+/g,' ');
    results.replaceChildren();
    count.hidden = results.hidden = !query;
    chapters.hidden = !!query;
    if (!query) return;
    const words = query.split(' '), matches = [];
    for (const item of sections) {
        if (!words.every(word => item.key.includes(word) || item.body.includes(word))) continue;
        const phrase = item.body.indexOf(query);
        const score = item.key.includes(query) ? 0 : phrase >= 0 ? 1 : 2;
        const term = phrase >= 0 ? query : words.find(word => item.body.includes(word));
        matches.push({item, score, term});
    }
    count.textContent = matches.length === 0 ? 'No matching sections' :
        matches.length + (matches.length === 1 ? ' section' : ' sections');
    const fragment = document.createDocumentFragment();
    for (const {item, term} of matches.sort((a,b) => a.score-b.score)) {
        const row = document.createElement('li'), link = document.createElement('a');
        link.href = '#' + item.id;
        link.textContent = item.label;
        const at = term ? item.body.indexOf(term) : 0, end = at + (term?.length || 0);
        const excerpt = document.createElement('small'), mark = document.createElement('mark');
        mark.textContent = item.text.slice(at,end);
        excerpt.append((at > 42 ? '…' : '') + item.text.slice(Math.max(0,at-42),at), mark,
            item.text.slice(end,end+105) + (item.text.length > end+105 ? '…' : ''));
        link.append(excerpt);
        row.append(link);
        fragment.append(row);
    }
    results.append(fragment);
    results.parentElement.scrollTop = 0;
}
field.hidden = false;
if (matchMedia('(max-width:760px)').matches) chapters.open = false;
field.addEventListener('input',search);
field.addEventListener('keydown', event => {
    if (event.isComposing) return;
    if (event.key === 'Enter') results.querySelector('a')?.click();
    if (event.key === 'Escape') { field.value = ''; search(); }
});
document.addEventListener('keydown', event => {
    if (event.key !== '/' || event.ctrlKey || event.altKey || event.metaKey || event.target === field) return;
    event.preventDefault();
    field.focus();
    field.select();
});
window.addEventListener('hashchange', updateLocation);
updateLocation();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/manual/index.html",
                        help="output HTML file (default build/manual/index.html)")
    args = parser.parse_args()
    print(f"Wrote {build(ROOT, args.output)}")
