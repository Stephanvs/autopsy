"""Verify offline HTML exports with a built gut executable and a Chromium browser."""

import argparse
import html
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/bin/linux-x86_64/control_flow-O0"
COMMENT = "測試 🦀 </ScRiPt><script>window.accidental=true</script> & <b> [(}"
DATA = '<script id="data" type="application/json">'


def run(folder, args, **env):
    result = subprocess.run(
        args, cwd=folder, env={**os.environ, **env}, capture_output=True, timeout=60,
    )
    if result.returncode:
        error = (result.stderr or result.stdout).decode("utf-8", errors="replace")
        raise RuntimeError(f"{args} exited with {result.returncode}\n{error[-2000:]}")
    return result.stdout.decode("utf-8-sig")


# Chrome dumps the DOM of a disposable copy. The probe records a result only after
# the report has processed the last navigation event.
PROBE = r"""
<script>
(async () => {
    const body = document.body;
    let count = 0;
    function check(ok, description) {
        if (!ok) throw new Error(description);
        count++;
    }
    const el = id => document.getElementById(id);
    const one = selector => document.querySelector(selector);
    const all = selector => Array.from(document.querySelectorAll(selector));
    const click = selector => one(selector).click();
    const press = (key, altKey=false) => document.dispatchEvent(new KeyboardEvent('keydown', {key, altKey}));
    function search(value) {
        el('query').value = value;
        el('query').dispatchEvent(new Event('input'));
    }
    function navigate(action) {
        return new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(new Error('no hash change after ' + action)), 1500);
            window.addEventListener('hashchange', () => {
                clearTimeout(timer);
                resolve();
            }, {once: true});
            action();
        });
    }
    function fail(error) {
        body.dataset.result = 'FAIL after ' + count + ' checks, ' + error.message;
    }
    window.addEventListener('error', fail);
    window.addEventListener('unhandledrejection', event => fail(event.reason));
    try {
        /* checks */
        check(body.scrollWidth <= window.innerWidth, 'horizontal page overflow');
        if (!body.dataset.result) body.dataset.result = 'PASS ' + count;
    } catch (error) {
        fail(error);
    }
})();
</script>
"""

BROWSE = r"""
check(el('name').textContent === 'gcd', 'first function');
check(all('.item').length === 11, 'selection with callees');
check(one('#source .code').textContent.includes('a % b;'), 'pseudocode');
const source = JSON.parse(el('data').textContent).functions[0].source.Recovered.text.text;
const condition = all('#source [data-line="2"] [data-bracket]');
condition[0].click();
check(condition[0].classList.contains('picked') && condition[1].classList.contains('partner'),
      'nested parentheses');
check(all('#assembly .active').some(line => line.textContent.includes('CMP')), 'synchronize a paired line');
click('#match');
check(condition[1].classList.contains('picked'), 'jump to closing parenthesis');
press('u', true);
check(one('.picked').textContent === '{' && one('.partner').textContent === '}', 'enclosing function');
check(el('outer').disabled && !el('match').disabled, 'outermost pair');
press('m', true);
check(one('.picked').closest('.row').dataset.line === '8', 'matching brace shortcut');
check(all('#source .row').map(row => row.textContent).join('\n') === source, 'unchanged code text');
press('Escape');
check(el('pair').hidden && !one('.picked,.partner'), 'clear pair');
const percent = all('#source span').find(s => s.textContent === '%');
check(percent?.dataset.at === '0x1001f55', 'remainder origin');
percent.click();
check(one('#assembly .active')?.textContent.includes('DIV'), 'source to assembly');
all('#assembly .Keyword').find(s => s.textContent === 'CMP').click();
check(one('#source .active')?.textContent.includes('while'), 'assembly to source');
click('#sync');
percent.click();
check(!one('#assembly .active'), 'disable synchronization');
click('#sync');
click('#source .local');
check(all('.marked').length > 1, 'highlight local uses');
check(one('#assembly .bytes').offsetWidth === 0, 'hide bytes');
click('#bytes');
check(one('#assembly .bytes').offsetWidth > 0, 'show bytes');
click('[data-layout=source]');
check(!el('assembly').offsetHeight && el('source').offsetHeight, 'source only');
click('[data-layout=assembly]');
check(!el('source').offsetHeight && el('assembly').offsetHeight, 'assembly only');
click('[data-layout=both]');
check(el('source').offsetHeight && el('assembly').offsetHeight, 'split panes');
await navigate(() => click('#next'));
check(el('name').textContent === 'classify', 'next button');
await navigate(() => press('k'));
check(el('name').textContent === 'gcd', 'previous key');
search('0x10021A0');
check(all('.item').length === 1 && one('.item span').textContent === 'main', 'address filter');
await navigate(() => click('.item'));
check(el('name').textContent === 'main', 'sidebar jump');
const call = all('#source a').find(a => a.textContent === 'gcd');
check(call, 'callee link');
await navigate(() => call.click());
check(el('name').textContent === 'gcd' && all('.item').length === 11, 'follow callee');
const back = all('#assembly a').find(a => a.textContent === '0x1002267');
check(back, 'caller link');
await navigate(() => back.click());
check(el('name').textContent === 'main' && one('#assembly .active')?.textContent.includes('CALL'),
      'jump to call site');
await navigate(() => history.back());
check(el('name').textContent === 'gcd', 'browser history');
search('ZzZMissing');
check(!all('.item').length && el('next').disabled, 'empty filter');
press('Escape');
check(all('.item').length === 11 && !one('.active'), 'clear search and selection');
check(!document.body.innerText.includes('undefined'), 'undefined values on screen');
check(!el('marks').hidden && el('marks').options.length === 2, 'one bookmark');
await navigate(() => {
    el('marks').selectedIndex = 1;
    el('marks').dispatchEvent(new Event('change'));
});
check(one('#assembly .active')?.textContent.includes('DIV'), 'bookmark jump');
check(one('#assembly .active').dataset.note === 'Arithmetic / Remainder', 'bookmark label');
check(one('#source .active')?.textContent.includes('a % b'), 'bookmark origin');
"""

NARROW = """
check(window.innerWidth <= 560, 'narrow viewport');
check(el('source').offsetHeight && el('assembly').offsetHeight, 'visible panes');
check(el('source').getBoundingClientRect().bottom <= el('assembly').getBoundingClientRect().top,
      'stacked panes');
click('#source [data-bracket]');
check(!el('pair').hidden && el('outer').getBoundingClientRect().right <= window.innerWidth, 'pair controls fit');
"""

NO_MARKS = """
check(all('.item').length === 1, 'one selected function');
check(el('marks').hidden && !one('[data-note]'), 'omit bookmarks by default');
check(JSON.parse(el('data').textContent).bookmarks === null, 'omit bookmark data');
"""

EMPTY = """
check(el('name').textContent === 'Empty export', 'empty page title');
check(one('#functions .message').textContent === 'No functions on this page', 'empty function list');
"""

PAGE = """
check(all('.item').length === 3, 'limited page');
const cursor = JSON.parse(el('data').textContent).more;
check(cursor?.startsWith('0x') && !el('more').hidden &&
      one('#more code').textContent === 'gut export html --bookmarks --after ' + cursor,
      'continuation with bookmarks');
"""

UNICODE = """
check(el('name').textContent === 'gcd', 'commented function');
check(one('#source .code').textContent.includes(COMMENT), 'literal Unicode comment');
check(!window.accidental && all('script').length === 3, 'comment stays inert');
check(!one('.Comment [data-bracket]'), 'ignore comment brackets');
const percent = all('#source .Punctuation').find(s => s.textContent === '%');
check(percent?.dataset.at === '0x1001f55', 'byte offsets after Unicode comment');
""".replace("COMMENT", json.dumps(COMMENT).replace("<", "\\u003c"))

LONG_FUNCTION = """
check(all('#source .row').length === 400, 'first code page');
check(!one('.Comment [data-bracket]'), 'skip comment across pages');
const loop = all('#source [data-bracket]').filter(s => s.textContent === '{')[1];
loop.click();
check(!one('.partner') && !el('match').disabled, 'off-page partner');
click('#match');
check(one('.picked').textContent === '}' && Number(one('.picked').closest('.row').dataset.line) > 400,
      'jump to the second page');
click('#outer');
check(one('.picked').closest('.row').dataset.line === '1', 'jump back to the enclosing function');
click('#source .paging button:last-child');
check(el('pair').hidden && !one('.picked'), 'manual page change clears pair controls');
"""

# Exercise partial code and escaped literals independently of the compiler's spelling.
FRAGMENT = r'''{
    call("🦀 \"]})", items['}']); // [
    /* {
    }) */ values[(i + 1)] = '(';
}
([)'''

LITERALS = """
const symbols = all('#source [data-bracket]');
check(symbols.map(s => s.textContent).join('') === '{([])[()]}([)', 'ignore escaped strings, chars and comments');
symbols[2].click();
check(symbols[3].classList.contains('partner'), 'brackets after Unicode');
click('#outer');
check(symbols[1].classList.contains('picked') && symbols[4].classList.contains('partner'), 'same-line outer pair');
for (const symbol of symbols.slice(-3)) {
    symbol.click();
    check(el('match').disabled && !one('.partner') && el('status').textContent.includes('Unmatched'),
          'unmatched symbol');
}
"""

TOO_MANY = """
check(one('#source .warning').textContent.includes('Too many delimiters'), 'matching limit');
check(!one('[data-bracket]') && one('#source .code').textContent === '()'.repeat(4097), 'plain code at the limit');
"""

REFUSAL = """
check(one('#source .warning').textContent.includes('Could not decompile'), 'decompiler refusal');
check(one('#assembly .code').textContent.includes('PUSH'), 'assembly after refusal');
"""


def browse(folder, browser, name, page, checks, size="1450,800"):
    path = folder / f"{name}.html"
    probe = PROBE.replace("/* checks */", checks)
    path.write_text(page.replace("</body>", probe + "</body>"), encoding="utf-8")
    dom = run(folder, [
        browser, "--headless=new", "--disable-background-networking", "--no-default-browser-check",
        "--no-first-run", "--disable-extensions", "--disable-sync", "--disable-component-update",
        "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--host-resolver-rules=MAP * ~NOTFOUND",
        f"--user-data-dir={folder / 'profile'}", f"--disk-cache-dir={folder / 'browser-cache'}",
        f"--window-size={size}", "--virtual-time-budget=4000", "--dump-dom", path.as_uri(),
    ])
    match = re.search(r'<body\b[^>]* data-result="([^"]*)"', dom)
    result = html.unescape(match[1]) if match else "browser returned no test result"
    passed = re.fullmatch(r"PASS ([1-9]\d*)", result)
    if not passed:
        raise RuntimeError(f"{name} failed\n{result}")
    print(f"{name} passed {passed[1]} browser checks", flush=True)
    return int(passed[1])


def with_source(page, source):
    """Put a synthetic edge case in a disposable copy of a verified export."""
    payload = page.split(DATA)[1].split("</script>", 1)[0]
    report = json.loads(payload)
    report["functions"][0]["source"]["Recovered"]["text"] = {"text": source, "spans": []}
    return page.replace(payload, json.dumps(report).replace("<", "\\u003c"), 1)


def verify(folder, executable, browser):
    comparisons = 0

    def gut(*args):
        return run(folder, [executable, *args], GUT_LIBRARY=str(ROOT / "library"),
                   GUT_CACHE=str(folder / "cache"))

    def export(name, *args):
        nonlocal comparisons
        command = ("export", "html", *args)
        page = gut(*command)
        expected = json.loads(gut("--json", *command))["Report"]["report"]
        if page.count(DATA) != 1 or page.count("</body>") != 1:
            raise RuntimeError(f"{name} has no unique report data or body")
        payload = page.split(DATA)[1].split("</script>", 1)[0]
        if "<" in payload:
            raise RuntimeError(f"{name} contains unescaped markup in the embedded data")
        if json.loads(payload) != expected:
            raise RuntimeError(f"{name} disagrees with the JSON export")
        comparisons += 1
        return page

    gut("open", SAMPLE)
    gut("bookmark", "gcd+0x15", "Remainder", "--group", "Arithmetic")
    page = export("functions", "gcd", "main", "--callees", "--bookmarks")
    count = browse(folder, browser, "functions", page, BROWSE)
    count += browse(folder, browser, "narrow", page, NARROW, "390,844")
    count += browse(folder, browser, "literals", with_source(page, FRAGMENT), LITERALS)
    count += browse(folder, browser, "matching-limit", with_source(page, "()" * 4097), TOO_MANY)
    count += browse(folder, browser, "no-marks", export("no-marks", "gcd"), NO_MARKS)
    count += browse(folder, browser, "empty", export("empty", "--after", "0xffffffffffffffff"), EMPTY)
    count += browse(folder, browser, "limited", export("limited", "--limit", "3", "--bookmarks"), PAGE)
    gut("comment", "gcd", COMMENT)
    count += browse(folder, browser, "unicode", export("unicode", "gcd"), UNICODE)
    gut("undo")
    gut("comment", "gcd+0x15", "}(]\n" * 405 + "測試")
    count += browse(folder, browser, "long-function", export("long-function", "gcd"), LONG_FUNCTION)
    gut("undo")
    gut("retype", "classify", "double classify(void)")
    count += browse(folder, browser, "refusal", export("refusal", "classify"), REFUSAL)
    print(f"Passed {count} browser checks and {comparisons} HTML/JSON comparisons.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    parser.add_argument("browser", type=Path, help="path to Chrome or Chromium with headless support")
    args = parser.parse_args()
    for path in (args.gut, args.browser, SAMPLE):
        if not path.is_file():
            parser.error(f"Cannot find {path}")
    with TemporaryDirectory(prefix="gutted-report-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(), args.browser.resolve())


if __name__ == "__main__":
    main()
