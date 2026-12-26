"""Check the self-contained manual. Use --browser PATH for the offline UI probes."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from build_manual import ROOT, articles, build, destination, render


class Inventory(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.ids, self.links, self.paths = [], [], []
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if "href" in values:
            self.links.append(values["href"])
        if tag == "article":
            self.paths.append(values["data-path"])


class ManualTests(unittest.TestCase):
    def test_public_guides_and_relative_sections_are_linked(self):
        page = render(ROOT)
        inventory = Inventory(page)
        expected = {"README.md", "docs/roadmap.md", "docs/cli.md", "samples/README.md"}
        expected.update(path.relative_to(ROOT).as_posix() for path in (ROOT / "docs").rglob("README.md"))
        self.assertTrue(expected <= set(inventory.paths))
        self.assertEqual(len(inventory.ids), len(set(inventory.ids)))
        self.assertEqual(len(inventory.paths), len(set(inventory.paths)))
        self.assertFalse(set(inventory.links) - {"#" + name for name in inventory.ids})
        self.assertNotIn("<script src=", page)
        self.assertIn("default-src 'none'", page)
        self.assertIn('<a href="#guide-docs-search--jump-to-code">', page)
        self.assertIn("<code>gut export html", page)
        self.assertIn("<table>", page)

    def test_markdown_links_reach_the_named_heading(self):
        guides = articles(ROOT)
        for source, article in guides.items():
            text = (ROOT / source).read_text(encoding="utf-8")
            for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if not link.startswith("#") and not link.partition("#")[0].endswith(".md"):
                    continue
                target = destination(guides, article, link)
                self.assertIsNotNone(target, (source, link))
                if "#" in link:
                    self.assertTrue(target.endswith("--" + link.partition("#")[2]), (source, link))

    def test_render_code_tables_lists_unicode_and_duplicate_headings(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text("# Home\n\n[Next](docs/a/#caf%C3%A9-1)", encoding="utf-8")
            chapter = root / "docs/a/README.md"
            chapter.parent.mkdir(parents=True)
            for name in ("a--café.md", "a-café.md"):
                (root / "docs" / name).write_text("# Another article", encoding="utf-8")
            chapter.write_text(r"""# Article

## Café
[Back](../../README.md) and [First](#café). [Home](../../)

| Input | Meaning |
| --- | :---: |
| `x\|y` | **union** |

## Café
- one
- two

3. Three

~~~sh
# Not a heading
echo 'x < y && y > 0'
~~~

[unknown syntax]: preserve these words
""", encoding="utf-8")
            target = root / "export/manual.html"
            self.assertEqual(build(root, target), target)
            page = target.read_text(encoding="utf-8")
            self.assertEqual(page, render(root))
            self.assertIn('<a href="#guide-docs-a--café-1">Next</a>', page)
            self.assertIn('<a href="#guide-docs-a--café">First</a>', page)
            self.assertIn('<a href="#guide-readme">Back</a>', page)
            self.assertIn('<a href="#guide-readme">Home</a>', page)
            ids = Inventory(page).ids
            self.assertEqual(len(ids), len(set(ids)))
            self.assertIn("<td><code>x|y</code></td>", page)
            self.assertIn("<td><strong>union</strong></td>", page)
            self.assertIn('<ol start="3"><li>Three</li>', page)
            self.assertIn("<ul><li>one</li>\n<li>two</li></ul>", page)
            self.assertIn("# Not a heading\necho &#x27;x &lt; y &amp;&amp; y &gt; 0&#x27;", page)
            self.assertNotIn("not-a-heading", page)
            self.assertIn("preserve these words", page)

    def test_source_can_neither_inject_markup_nor_add_external_requests(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text("""# A <b onclick="bad()">title</b>
<img src="x" onerror="bad()"> [unsafe](javascript:bad)
[external](https://example.test/) [not bundled](secret.md)

```
</script><script>unexpected()</script>
```
""", encoding="utf-8")
            (root / "secret.md").write_text("Private text", encoding="utf-8")
            page = render(root)
            self.assertEqual(page.count("<script>"), 1)
            self.assertNotIn("<img", page)
            self.assertNotIn('href="javascript:', page)
            self.assertNotIn('href="https:', page)
            self.assertNotIn("Private text", page)
            self.assertIn("&lt;/script&gt;&lt;script&gt;unexpected()", page)
            self.assertIn("&lt;b onclick=&quot;bad()&quot;&gt;", page)


BROWSER = r"""
const input = el('manual-search'), results = el('results'), chapters = el('chapters');
function type(text) {
    input.value = text;
    input.dispatchEvent(new Event('input'));
}
check(!input.hidden && results.hidden && !chapters.hidden, 'search starts with the article list');
check(all('article').length === all('#chapters a').length, 'every article is in the contents');
check(all('a').every(a => a.hash && el(decodeURIComponent(a.hash.slice(1)))), 'every link has a local destination');
press('/');
check(document.activeElement === input, 'keyboard shortcut focuses search');
type('GUT   DUMP gcd');
const first = one('#results a');
check(chapters.hidden && !results.hidden && first && first.querySelector('mark').textContent.toLowerCase() === 'gut dump gcd',
    'code appears in a case-insensitive search excerpt');
check(first.getBoundingClientRect().right <= innerWidth && el('navigation').scrollWidth <= el('navigation').clientWidth,
    'search results fit the sidebar');
await navigate(() => input.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter'})));
check(location.hash === first.hash && document.querySelector(':target').closest('article') &&
    one('#chapters a[aria-current]').hash === '#' + one(':target').closest('article').getAttribute('aria-labelledby'),
    'Enter follows the first matching section and records the selected chapter');
press('/');
type('jump to code');
check(one('#results a').hash === '#guide-docs-search--jump-to-code', 'headings rank above incidental matches');
type('0x1001f55 remainder');
check(all('#results li').length > 0 && one('#results small').textContent.includes('0x1001f55'),
    'combine search terms in one section');
type('<img src=x onerror=bad>');
check(!results.children.length && el('count').textContent === 'No matching sections' && !one('img'),
    'unknown queries are inert and leave no stale results');
input.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
check(!input.value && results.hidden && !chapters.hidden, 'Escape restores the contents');
await navigate(() => click('a[href="#guide-docs-cli--inspect-program-and-file-bytes"]'));
check(one(':target').textContent.includes('Inspect program and file bytes'), 'follow a cross-guide anchor');
check(all('pre,.table').every(node => node.getBoundingClientRect().right <= innerWidth + 1),
    'long commands and tables stay in their reading column');
"""


def check_browser(browser):
    from check_report import browse

    page = render(ROOT)
    count = 0
    for size in ("1450,900", "390,844"):
        with TemporaryDirectory(prefix="gutted-manual-") as temp:
            count += browse(Path(temp), browser.resolve(), "manual", page, BROWSER, size)
    print(f"Passed {count} manual browser checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", type=Path, help="path to Chrome or Chromium")
    args = parser.parse_args()
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(ManualTests)
    if not unittest.TextTestRunner().run(tests).wasSuccessful():
        raise SystemExit(1)
    if args.browser:
        check_browser(args.browser)
