"""Verify offline HTML exports with a built gut executable and a Chromium browser."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import cache
import html
from importlib import import_module
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import current_thread

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/bin/linux-x86_64/control_flow-O0"
STRIPPED = SAMPLE.with_name("control_flow-O2")
COMMENT = "測試 🦀 </ScRiPt><script>window.accidental=true</script> & <b> [(}"
DATA = '<script id="data" type="application/json">'
DEFAULT_JOBS = min(3, os.cpu_count() or 1)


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
check(el('strings').offsetHeight, 'string navigation is visible');
click('#strings');
search('%s%s');
check(one('.use').offsetHeight && el('functions').clientHeight >= one('.use').offsetHeight,
      'one complete use fits above the code');
await navigate(() => click('.use'));
check(el('name').textContent === 'copy_twice' && one('#assembly .active .marked')?.textContent === '"%s%s"',
      'find the format string on a narrow screen');
await navigate(() => all('#assembly a').find(a => a.textContent === '0x10022fb').click());
check(el('name').textContent === 'main' && one('#assembly .active')?.textContent.includes('CALL copy_twice'),
      'follow the caller of the referencing function');
click('#imports');
search('snprintf');
check(all('.import').length === 2 && one('.import small').textContent === 'libc.so.6',
      'recognize references even when stubs are outside the export');
await navigate(() => click('.import'));
check(el('name').textContent === 'copy_twice' && el('status').textContent === '0x100214f' &&
      one('#assembly .active .marked')?.textContent === 'snprintf', 'open an import use on a narrow screen');
"""

STRINGS = r"""
click('#strings');
check(el('strings').getAttribute('aria-pressed') === 'true' && all('.use').length > 20,
      'browse strings in the stripped export');
search('ld-linux');
check(!one('.use') && one('#functions .message').textContent.includes('No matching'), 'omit unused strings');
search('Moved PERMANENTLY');
check(all('.use').map(a => a.lastChild.textContent).join() === '0x1001a9d,0x1001e44',
      'keep both uses of a string');
click('[data-layout=source]');
await navigate(() => el('query').dispatchEvent(new KeyboardEvent('keydown', {key:'Enter'})));
check(el('assembly').offsetHeight && one('#assembly .active .marked')?.textContent === '"Moved Permanently"',
      'show the referenced string even from source-only layout');
check(el('name').textContent === 'function_1001a60' && el('status').textContent === '0x1001a9d',
      'select the actual instruction in an unnamed function');
await navigate(() => press('j'));
check(el('name').textContent === 'main' && el('status').textContent === '0x1001e44' && el('next').disabled,
      'next matching use');
await navigate(() => press('k'));
check(el('status').textContent === '0x1001a9d' && el('prev').disabled, 'previous matching use');
search('0x100054F');
check(all('.use').map(a => a.firstChild.textContent).join() === '"%s","%s%s"', 'two literals share storage');
search('0x1000551');
check(all('.use').length === 1 && one('.use span').textContent === '"%s"' && one('.use').title.includes('0x1000551'),
      'search by the operand address of a suffix');
await navigate(() => click('.use'));
check(el('status').textContent === '0x1001c5a' && one('#assembly .active .marked')?.textContent === '"%s"',
      'select the suffix independently');
search('0x1001c73');
check(all('.use').length === 1 && one('.use small').textContent === '0x100054f', 'search by use address');
await navigate(() => click('.use'));
check(el('name').textContent === 'function_1001c20' && one('#assembly .active')?.textContent.includes('LEA RDX'),
      'jump to a string reference');
await navigate(() => all('#assembly a').find(a => a.textContent === '0x1001f89').click());
check(el('name').textContent === 'main' && one('#assembly .active')?.textContent.includes('JMP function_1001c20'),
      'follow the tail jump in the stripped program');
await navigate(() => history.back());
check(one('.use[aria-current]') && one('#assembly .active .marked')?.textContent === '"%s%s"' &&
      el('query').value === '0x1001c73', 'return to the filtered result');
click('#names');
check(!one('.use') && one('.item[aria-current] span').textContent === 'function_1001c20',
      'return to the function list at the same place');
"""

IMPORTS = r"""
click('#imports');
check(el('imports').getAttribute('aria-pressed') === 'true' && all('.import').length === 40,
      'browse import uses in the stripped export');
search('not-a-library');
check(!one('.use') && one('#functions .message').textContent === 'No matching import uses', 'empty import search');
for (const term of ['LIBC.so.6', 'glibc_2.2.5']) {
    search(term);
    check(all('.import').length === 40, 'search by library or version');
}
search('__libc_start_main');
check(all('.import').length === 1 && one('.import').title.includes('external:0x1'), 'direct external target');
await navigate(() => click('.import'));
check(el('status').textContent === '0x1001954' &&
      one('#assembly .active .marked')?.textContent === '__libc_start_main', 'highlight the resolved indirect call');
search('0x1001a46');
await navigate(() => click('.import'));
check(one('#assembly .active')?.textContent.includes('JMP puts'), 'follow a tail jump to an import');
search('function_1001c20');
check(all('.import').length === 7, 'filter by user');
for (const term of ['SnPrInTf', 'external:0x4', '0x1002060']) {
    search(term);
    check(all('.import').map(a => a.lastChild.textContent).join() === '0x1001c6e,0x1001c8a,0x1002060',
          'group both callers with the stub by name, external address or local stub address');
}
check(all('.import')[2].textContent.includes('Stub') && one('.import').title.includes('GLIBC_2.2.5'),
      'distinguish the stub and display version metadata');
click('[data-layout=source]');
await navigate(() => el('query').dispatchEvent(new KeyboardEvent('keydown', {key:'Enter'})));
check(el('assembly').offsetHeight && one('#assembly .active .marked')?.textContent === 'snprintf' &&
      one('#source .active')?.textContent.includes('snprintf(v1'), 'open import in both panes');
await navigate(() => press('j'));
check(el('status').textContent === '0x1001c8a' && one('#source .active')?.textContent.includes('"%s%s"'),
      'next use in the same function');
await navigate(() => click('#assembly .active .marked'));
check(el('name').textContent === 'snprintf' && one('#assembly .code').textContent.includes('goes to snprintf'),
      'navigate to the stub from the highlighted operand');
await navigate(() => history.back());
check(one('.import[aria-current]')?.lastChild.textContent === '0x1001c8a' && el('query').value === '0x1002060',
      'return from the stub to the filtered result');
await navigate(() => all('#assembly a').find(a => a.textContent === '0x1001f89').click());
check(el('name').textContent === 'main' && one('#assembly .active')?.textContent.includes('JMP function_1001c20'),
      'follow the caller from an import use');
click('#strings');
check(!el('query').value && !one('.import') && one('.use'), 'switch to strings');
"""

IMPORT_PAGES = r"""
click('#imports');
check(all('.import').length === 100 && el('total').textContent === '101', 'bounded list of import uses');
click('#functions .paging button:last-child');
check(all('.import').length === 1 && one('.import span').textContent === '#42', 'ordinal on second page');
await navigate(() => click('.import'));
check(el('status').textContent === '0x1001fa4' && one('#assembly .active .marked')?.textContent === 'symbol_100',
      'select the last import on a later page');
await navigate(() => press('k'));
check(el('status').textContent === '0x1001fa3' && all('.import').length === 100, 'previous use crosses pages');
search('#42');
check(el('total').textContent === '101 / 101' && one('.import small').textContent === '測試 <img>' &&
      !one('#functions img'), 'ordinal filter and inert library metadata');
"""

STRING_PAGES = r"""
click('#strings');
check(all('.use').length === 100 && el('total').textContent === '101', 'bounded list and distinct use count');
click('#functions .paging button:last-child');
check(all('.use').length === 1 && one('.use span').textContent === '"item 100"', 'last page of uses');
search('測試');
check(all('.use').length === 2 && !one('#functions img'), 'deduplicate exact uses and render markup as text');
await navigate(() => click('.use'));
check(one('#assembly .active .marked')?.textContent === '"測試 <img>"' && el('status').textContent === '0x1001f40',
      'UTF-8 offsets and a use at the function entry');
await navigate(() => click('#next'));
check(el('status').textContent === '0x1001f41', 'identical text in a different location');
"""

NO_MARKS = """
check(all('.item').length === 1, 'one selected function');
check(el('marks').hidden && !one('[data-note]'), 'omit bookmarks by default');
check(JSON.parse(el('data').textContent).bookmarks === null, 'omit bookmark data');
check(el('coverage').hidden && JSON.parse(el('data').textContent).coverage === null, 'omit project coverage by default');
click('#strings');
check(!one('.use') && one('#functions .message').textContent.includes('in this export'), 'only the selected code');
click('#imports');
check(!one('.use') && one('#functions .message').textContent === 'No referenced imports in this export',
      'no import uses outside the selected code');
"""

EMPTY = """
check(el('name').textContent === 'Empty export', 'empty page title');
check(one('#functions .message').textContent === 'No functions on this page', 'empty function list');
"""

PAGE = """
check(all('.item').length === 3, 'limited page');
const cursor = JSON.parse(el('data').textContent).more;
check(cursor?.startsWith('0x') && !el('more').hidden &&
      one('#more code').textContent === 'gut export html --bookmarks --coverage --after ' + cursor,
      'continuation with bookmarks and coverage');
click('#coverage');
check(el('scope').textContent.includes('3 functions') && el('project-counts').textContent.includes('1888 executable bytes'),
      'paged functions retain project totals');
"""

COVERAGE = """
check(!el('coverage').hidden && !el('coverage-dialog').open, 'coverage available on demand');
click('[data-layout=source]');
click('#coverage');
check(el('coverage-dialog').open && el('scope').textContent.includes('entire project'), 'project coverage scope');
check(all('#project-counts .counts b').map(b => b.textContent).join() ===
      'In functions 1693 (88.9%),Padding 135,Data 0,Unknown 76', 'project byte counts');
check(all('#regions summary strong').map(s => s.textContent).join() === '.text,segment 3,.plt',
      'only executable regions');
const region = all('#regions details')[2];
region.querySelector('summary').click();
const gaps = Array.from(region.querySelectorAll('.gap'));
check(gaps.length === 7 && gaps[0].querySelector('b').textContent === '0x1002030 – 0x100203f · 16 bytes',
      'exact unexplained ranges with inclusive ends');
check(gaps[0].querySelector('small').textContent === 'ff 35 ca 11 00 00 ff 25 cc 11 00 00 0f 1f 40 00' &&
      gaps[0].querySelector('code').textContent === 'gut disassemble 0x1002030 --bytes --count 1',
      'byte preview and inspection command');
check(!gaps.at(-1).querySelector('a') && gaps[0].querySelector('a').textContent.includes('puts'),
      'adjacent links only for listed instructions');
const inspection = JSON.parse(el('data').textContent).coverage.regions[2].gaps[0].inspection;
const expected = [
    ['0x1002030', 'ff35ca110000', 'PUSH qword ptr [0x01003200]'],
    ['0x1002036', 'ff25cc110000', 'JMP qword ptr [0x01003208]'],
    ['0x100203c', '0f1f4000', 'NOP dword ptr [RAX]']
];
const decoded = inspection.instructions.map(({at, bytes, text}) => [at, bytes, text]);
check(JSON.stringify(decoded) === JSON.stringify(expected), 'decode only the bytes before puts');
const inspect = gaps[0].querySelector('button.inspect'), panel = gaps[0].querySelector('.inspection');
check(inspect.getAttribute('aria-expanded') === 'false' && el(inspect.getAttribute('aria-controls')) === panel &&
      panel.hidden, 'each range has a collapsed preview');
inspect.click();
check(inspect.getAttribute('aria-expanded') === 'true' && panel.offsetHeight &&
      all('#regions .inspection:not([hidden])').length === 1, 'open only the selected range');
const displayed = Array.from(panel.querySelectorAll('tbody tr'), row => Array.from(row.cells, c => c.textContent));
check(JSON.stringify(displayed) === JSON.stringify(expected), 'show addresses, encodings and raw operands');
const evidence = panel.querySelector('.evidence').textContent;
check(region.querySelector('.exclusion').textContent.includes('procedure linkage tables') &&
      inspection.instructions[1].flow === 'COMPUTED_JUMP' && panel.querySelector('.flow').textContent.includes('0x1002036 computed jump'),
      'distinguish region search policy from the control flow of the preview');
check(inspection.incoming_count === 0 && panel.querySelector('.incoming').textContent.includes('No recorded references'),
      'no entry references recorded on this sample');
check(inspection.known_code === false && inspection.prologue === false &&
      evidence.includes('No code marking') && evidence.includes('No function start pattern match'),
      'distinguish decoded instructions from evidence of a function');
check(inspection.stop.trim() && panel.querySelector('.stop').textContent.includes(inspection.stop) &&
      panel.querySelector('.caution').textContent.includes('by chance'), 'explain the stop and uncertainty');
press('j');
check(!location.hash, 'modal keeps keyboard focus');
inspect.click();
check(panel.hidden && inspect.getAttribute('aria-expanded') === 'false' && !location.hash,
      'collapse without changing the address');
await navigate(() => gaps[0].querySelector('a').click());
check(!el('coverage-dialog').open && el('name').textContent === 'puts' && el('assembly').offsetHeight &&
      el('status').textContent === '0x1002040' && one('#assembly .active')?.textContent.includes('JMP'),
      'jump from the gap to the following stub');
click('#coverage');
check(region.open, 'return to expanded region');
click('#close-coverage');
check(!el('coverage-dialog').open && el('name').textContent === 'puts', 'dismiss coverage without moving');
await navigate(() => press('j'));
check(el('name').textContent === 'malloc', 'resume keyboard navigation after closing coverage');
"""

SELECTED_COVERAGE = """
click('#coverage');
check(el('scope').textContent.includes('1 function.') && el('project-counts').textContent.includes('Unknown 86'),
      'project coverage in a single-function export');
all('#regions summary')[2].click();
check(all('#regions .gap code').length === 8 && !one('#regions a'), 'no dead links to omitted stubs');
click('#regions .gap button.inspect');
check(all('#regions .inspection tbody tr').length === 3 && one('#regions .inspection').offsetHeight,
      'inspect a gap even when its adjacent function was omitted');
const modal = el('coverage-dialog');
check(modal.scrollWidth <= modal.clientWidth && modal.getBoundingClientRect().right <= window.innerWidth,
      'coverage fits a narrow viewport');
"""

LIMITED_COVERAGE = """
click('#coverage');
check(el('region-limit').textContent.includes('gut list coverage --after 26'), 'region continuation');
check(all('#regions details').length === 25 && !one('#regions img'), 'bound region page and escape names');
click('#regions > .paging button:last-child');
check(all('#regions details').length === 1, 'last region page');
click('#regions summary');
check(one('#regions .limited').textContent.includes('26 of 27'), 'explicitly limited unknown ranges');
click('#regions .gap button.inspect');
check(one('#regions .inspection tbody').textContent.includes('測試 <img>') && !one('#regions img'),
      'render instruction text literally');
check(one('#regions .evidence').textContent.includes('Function start pattern matches'), 'matching pattern');
check(one('#regions .incoming').textContent.includes('12 references to the first byte. Showing the first 8.') &&
      all('#regions .sites li').length === 8 && all('#regions .sites a').length === 1,
      'show total references and only link sites with an exported instruction');
check(one('#regions .sites li').textContent.includes('Call from puts') &&
      all('#regions .sites li')[1].textContent.includes('Read from 0x7fff · operand 2'),
      'distinguish incoming calls and reads');
await navigate(() => click('#regions .sites a'));
check(!el('coverage-dialog').open && el('name').textContent === 'puts' && el('status').textContent === '0x1002040',
      'navigate to the referring instruction');
click('#coverage');
click('#regions details .paging button:last-child');
check(all('#regions .gap').length === 1 && one('#regions .gap b').textContent.includes('0x1002096'),
      'last range page');
click('#regions .gap button.inspect');
const evidence = one('#regions .evidence').textContent;
check(evidence.includes('Marked as code') && evidence.includes('Function start pattern unavailable'),
      'distinguish unavailable patterns from a failed match');
check(!one('#regions table') && one('#regions .stop').textContent.includes('No file bytes'),
      'explain an empty preview after paging');
check(one('#regions .incoming').textContent.includes('work limit'), 'incomplete lookup is not a negative result');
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
    return int(passed[1])


def browse_all(folder, browser, probes, jobs):
    def check(probe):
        # A thread can reuse its Chromium profile and cache once its previous browser exits.
        worker = folder / current_thread().name
        worker.mkdir(exist_ok=True)
        return browse(worker, browser, *probe)

    count = 0
    failures = []
    with ThreadPoolExecutor(max_workers=jobs, thread_name_prefix="browser") as pool:
        pending = [(probe[0], pool.submit(check, probe)) for probe in probes]
        # Report in declaration order even when Chromium finishes out of order.
        for name, task in pending:
            try:
                passed = task.result()
            except (RuntimeError, OSError, subprocess.SubprocessError) as error:
                failures.append(f"[{name}] {error}")
            else:
                print(f"{name} passed {passed} browser checks", flush=True)
                count += passed
    if failures:
        raise RuntimeError("\n".join(failures))
    return count


def with_source(page, source):
    """Put a synthetic edge case in a disposable copy of a verified export."""
    payload = page.split(DATA)[1].split("</script>", 1)[0]
    report = json.loads(payload)
    report["functions"][0]["source"]["Recovered"]["text"] = {"text": source, "spans": []}
    return page.replace(payload, json.dumps(report).replace("<", "\\u003c"), 1)


def with_uses(page):
    """Include a duplicate reference, shared text and full pages of string and import uses."""
    payload = page.split(DATA)[1].split("</script>", 1)[0]
    report = json.loads(payload)
    report["functions"] = report["functions"][:1]
    listing = report["functions"][0]["listing"]
    text, spans = bytearray(), []

    def token(value, ink, at, target, kind="Cover"):
        start = len(text)
        text.extend(value.encode())
        spans.append({"from": start, "to": len(text), "ink": ink, "at": at, "about": {kind: {"at": target}}})

    external, uses = "external:0x1", []
    for n in [0, *range(101)]:
        at = hex(int(listing["at"], 16) + n)
        token(at, "Address", at, at)
        text.extend(b"  ")
        token('"測試 <img>"' if n < 2 else f'"item {n}"', "Text", at, hex(0x2000 + n * 16))
        if n == len(uses):
            text.extend(b"  ")
            uses.append({"function": listing["at"], "site": at, "target": external, "from": len(text), "stub": False})
            token(f"symbol_{n}", "Name", at, external, "Name")
        text.extend(b"\n")
    report["imports"] = [{"at": external, "name": "", "uses": uses,
                          "origin": {"library": "測試 <img>", "ordinal": 42, "version": None}}]
    listing["text"] = {"text": text.decode(), "spans": spans}
    return page.replace(payload, json.dumps(report).replace("<", "\\u003c"), 1)


def with_coverage_pages(page):
    """Force both paging limits without generating a large executable."""
    payload = page.split(DATA)[1].split("</script>", 1)[0]
    report = json.loads(payload)
    coverage = report["coverage"]
    first, _, last = coverage["regions"]
    first["name"] = "測試 <img>"
    preview = last["gaps"][0]["inspection"]
    preview["instructions"][0]["text"] = "測試 <img>"
    preview["prologue"] = True
    preview["incoming_count"] = 12
    preview["incoming"] = [{"from": "0x1002040", "kind": "Call", "operand": 0}] + [
        {"from": hex(0x7fff + i), "kind": "Read", "operand": 2} for i in range(7)]
    last["gaps"][-1]["inspection"] = dict(known_code=True, prologue=None, instructions=[], stop="No file bytes",
                                           incoming_count=None, incoming=[])
    last["gaps"] = [last["gaps"][0]] * 25 + [last["gaps"][-1]]
    last["gap_count"] = 27
    coverage["regions"] = [first] * 25 + [last]
    coverage["region_count"] = 27
    return page.replace(payload, json.dumps(report).replace("<", "\\u003c"), 1)


FEATURE_PROBES = {}


def feature_probes():
    """Each report_NAME.py owns its checks, including any extra fixtures."""
    for path in sorted(Path(__file__).parent.glob("report_*.py")):
        module = import_module(path.stem)
        name = path.stem.removeprefix("report_").replace("_", "-")
        fixture = getattr(module, "FIXTURE", "functions")
        extra = getattr(module, "EXTRA_PROBES", {})
        FEATURE_PROBES[name] = (name, name + "-narrow", *extra)
        yield name, (fixture, module.CHECKS)
        yield name + "-narrow", (fixture, module.CHECKS, "390,844")
        yield from extra.items()


# Probe name -> (fixture, checks, optional viewport).
PROBES = {
    "functions": ("functions", BROWSE),
    "narrow": ("functions", NARROW, "390,844"),
    "string-pages": ("paged", STRING_PAGES),
    "import-pages": ("paged", IMPORT_PAGES, "810,800"),
    "literals": ("literals", LITERALS),
    "matching-limit": ("matching-limit", TOO_MANY),
    "no-marks": ("no-marks", NO_MARKS),
    "empty": ("empty", EMPTY),
    "limited": ("limited", PAGE),
    "coverage-selected": ("coverage-selected", SELECTED_COVERAGE, "390,844"),
    "unicode": ("unicode", UNICODE),
    "long-function": ("long-function", LONG_FUNCTION),
    "refusal": ("refusal", REFUSAL),
    "stripped": ("stripped", STRINGS),
    "imports": ("stripped", IMPORTS),
    "coverage": ("stripped", COVERAGE),
    "coverage-pages": ("coverage-pages", LIMITED_COVERAGE),
}
for name, probe in feature_probes():
    if name in PROBES or not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError(f"Duplicate or invalid report probe name: {name}")
    PROBES[name] = probe


def verify(folder, executable, browser, jobs=DEFAULT_JOBS, only=None, overlay=None):
    comparisons = 0

    def gut(*args):
        return run(folder, [executable, *args], GUT_LIBRARY=str(ROOT / "library"),
                   GUT_CACHE=str(folder / "cache"))

    def export(name, *args, project=None):
        nonlocal comparisons
        prefix = ("--project", project) if project else ()
        command = (*prefix, "export", "html", *args)
        page = gut(*command)
        expected = json.loads(gut("--json", *command))["Report"]["report"]
        if page.count(DATA) != 1 or page.count("</body>") != 1:
            raise RuntimeError(f"{name} has no unique report data or body")
        payload = page.split(DATA)[1].split("</script>", 1)[0]
        if "<" in payload:
            raise RuntimeError(f"{name} contains unescaped markup in the embedded data")
        if json.loads(payload) != expected:
            raise RuntimeError(f"{name} disagrees with the JSON export")
        if "--coverage" in args:
            coverage = expected["coverage"]
            rows = json.loads(gut("--json", *prefix, "list", "coverage"))["Table"]["table"]["rows"]
            actual = [[cell["text"] for cell in row["cells"]] for row in rows]
            counts = [(region["name"], region["counts"]) for region in coverage["regions"]]
            counts.append(("total", coverage["total"]))
            reported = [[label, f"{c['bytes']} bytes", f"{c['functions']} in functions ({c['percent']})",
                         f"{c['padding']} padding", f"{c['data']} data", f"{c['unknown']} unknown"]
                        for label, c in counts]
            if reported != actual:
                raise RuntimeError(f"{name} disagrees with gut list coverage")
            for region in coverage["regions"]:
                for gap in region["gaps"]:
                    lines = gap["inspection"]["instructions"]
                    start = at = int(gap["start"], 16)
                    end = min(start + 64, int(gap["last"], 16) + 1)
                    if len(lines) > 4:
                        raise RuntimeError(f"{name} has more than four preview instructions at {start:#x}")
                    for line in lines:
                        size = len(bytes.fromhex(line["bytes"]))
                        if line["at"] != hex(at) or not size or at + size > end:
                            raise RuntimeError(f"{name} has a broken instruction range at {at:#x}")
                        at += size
        comparisons += 1
        # Compare the real exports before substituting any presentation code.
        return overlay(name, page) if overlay else page

    @cache
    def open_sample(path):
        if not path.is_file():
            raise FileNotFoundError(f"Cannot find {path}")
        gut("open", path)
        if path == SAMPLE:
            gut("bookmark", "gcd+0x15", "Remainder", "--group", "Arithmetic")

    @cache
    def page(fixture):
        if fixture == "stripped":
            open_sample(STRIPPED)
            return export(fixture, "--coverage", project=STRIPPED.name + ".gut")
        if fixture == "coverage-pages":
            return with_coverage_pages(page("stripped"))

        open_sample(SAMPLE)
        if fixture == "functions":
            return export(fixture, "gcd", "main", "--callees", "--bookmarks")
        if fixture == "syntax":
            return export(fixture, "gcd", "main", "--callees", "--syntax", "--bookmarks")
        if fixture == "paged":
            return with_uses(page("functions"))
        if fixture == "find-long":
            return with_source(page("functions"), "}(]\n" * 405 + "測試")
        if fixture == "find-limit":
            return with_source(page("functions"), "a" * 4097 + "\n" * 2100 + "last row")
        if fixture == "literals":
            return with_source(page("functions"), FRAGMENT)
        if fixture == "matching-limit":
            return with_source(page("functions"), "()" * 4097)
        if fixture == "no-marks":
            return export(fixture, "gcd")
        if fixture == "empty":
            return export(fixture, "--after", "0xffffffffffffffff")
        if fixture == "limited":
            return export(fixture, "--limit", "3", "--bookmarks", "--coverage")
        if fixture == "coverage-selected":
            return export(fixture, "gcd", "--coverage")
        if fixture in ("unicode", "long-function"):
            if fixture == "unicode":
                gut("comment", "gcd", COMMENT)
            else:
                gut("comment", "gcd+0x15", "}(]\n" * 405 + "測試")
            result = export(fixture, "gcd")
            gut("undo")
            return result
        if fixture == "refusal":
            gut("retype", "classify", "double classify(void)")
            return export(fixture, "classify")
        raise ValueError(f"Unknown report fixture {fixture}")

    # Finish shared sample exports before the retype and the second project.
    # A probe can request any fixture regardless of module discovery order.
    selected = [(name, fixture, args) for name, (fixture, *args) in PROBES.items()
                if only is None or name in only]
    last = {"refusal": 1, "stripped": 2, "coverage-pages": 2}
    selected.sort(key=lambda item: last.get(item[1], 0))
    probes = [(name, page(fixture), *args) for name, fixture, args in selected]
    count = browse_all(folder, browser, probes, jobs)
    noun = "comparison" if comparisons == 1 else "comparisons"
    print(f"Passed {count} browser checks and {comparisons} HTML/JSON {noun}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, nargs="?", help="path to the built gut executable")
    parser.add_argument("browser", type=Path, nargs="?", help="path to Chrome or Chromium with headless support")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list", action="store_true", help="list probe names and exit")
    modes.add_argument("--only", choices=PROBES, nargs="+", action="extend", metavar="NAME",
                       help="run only the named probes (repeatable)")
    parser.add_argument("--overlay", choices=FEATURE_PROBES, action="append", default=[], metavar="MODULE",
                        help="test changed CSS/JS against an existing build, e.g. --overlay calls "
                             "(repeatable, runs that module's probes unless --only is supplied)")
    parser.add_argument("--overlay-new", choices=FEATURE_PROBES, action="append", default=[], metavar="MODULE",
                        help="insert a new raw CSS/JS pair before </style> and report startup in a temporary page "
                             "(repeatable in order, runs the named modules' probes). Example: --overlay commands "
                             "--overlay-new calculator --only calculator calculator-narrow")
    parser.add_argument("--overlay-base", metavar="REV",
                        help="Git revision of the original report modules in the build (default HEAD)")
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS,
                        help="maximum concurrent browsers (default up to 3, use 1 to run serially)")
    args = parser.parse_args()
    modules = args.overlay + args.overlay_new
    if args.overlay_base is not None and not modules:
        parser.error("--overlay-base requires --overlay or --overlay-new")
    if args.list:
        if modules:
            parser.error("overlay options cannot be combined with --list")
        print(*PROBES, sep="\n")
        return
    if not args.gut or not args.browser:
        parser.error("gut and browser are required unless you use --list")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    for path in (args.gut, args.browser):
        if not path.is_file():
            parser.error(f"Cannot find {path}")
    with TemporaryDirectory(prefix="gutted-report-") as temp:
        paths = Path(temp).resolve(), args.gut.resolve(), args.browser.resolve()
        only = list(dict.fromkeys(args.only)) if args.only else None
        if not modules:
            verify(*paths, args.jobs, only)
            return
        from overlay_report import OverlayError, prepare_overlay
        only = only or [probe for module in modules for probe in FEATURE_PROBES[module]]
        try:
            overlay = prepare_overlay(ROOT, args.overlay, args.overlay_base or "HEAD", args.overlay_new)
            verify(*paths, args.jobs, only, overlay)
        except OverlayError as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
