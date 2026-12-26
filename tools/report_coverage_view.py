"""Check function entry evidence in the offline Coverage dialog."""

FIXTURE = "stripped"

CHECKS = r"""
const box = () => el('entry-evidence');
const heading = () => one('#entry-evidence summary').textContent;
const fits = () => [el('coverage-dialog'), box()].every(node => node.scrollWidth <= node.clientWidth) &&
    el('coverage-dialog').getBoundingClientRect().right <= window.innerWidth;
click('#coverage');
check(!box().open && one('#entry-evidence summary strong').textContent === 'Function entry evidence' &&
      heading().includes('entry · 0x1001930'), 'start with the active function and a collapsed disclosure');
click('#entry-evidence summary');
check(one('#entry-evidence .entry-author').textContent === 'Recorded by elf' &&
      one('#entry-evidence .entry-empty').textContent.includes('No incoming calls or pointers') &&
      !one('#entry-evidence .entry-unavailable'), 'distinguish an empty incoming list from missing evidence');
click('#discovery summary');
click('#close-coverage');
await navigate(() => click('.item[href="#0x1001cc0"]'));
click('[data-layout=source]');
click('#coverage');
check(box().open && el('discovery').open && all('#entry-evidence').length === 1 &&
      heading().includes('main · 0x1001cc0') && !one('#entry-evidence .entry-empty'),
      'update the active entry without resetting the project decisions');
check(one('#entry-evidence .entry-author').textContent === 'Recorded by constants' &&
      /^1 reference\b\D+1\b.*claim/.test(one('#entry-evidence .entry-counts').textContent),
      'show the analysis that recorded main and the number of supporting claims');
const rows = all('#entry-evidence li.entry-reference');
check(rows.length === 1 && rows[0].textContent.includes('also claimed entry') &&
      rows[0].textContent.includes('function 0x1001930 · operand 0'), 'identify the claiming unit and operand');
const link = rows[0].querySelector('.entry-site a');
check(link.textContent === 'Pointer from entry · 0x100194d' && link.hash === '#0x1001930/0x100194d' && fits(),
      'link the pointer to the exact exported instruction and fit the dialog');
await navigate(() => link.click());
check(!el('coverage-dialog').open && el('name').textContent === 'entry' && el('assembly').offsetHeight &&
      el('status').textContent === '0x100194d' && one('#assembly .active').textContent.includes('LEA RDI,[main]'),
      'close Coverage and select the pointer instruction even from source-only layout');
click('#coverage');
check(box().open && heading().includes('entry · 0x1001930') && one('#entry-evidence .entry-empty') &&
      !one('#entry-evidence .entry-reference') && fits(), 'replace the previous references on return');
"""

SELECTION = r"""
click('#coverage');
click('#entry-evidence summary');
const row = one('#entry-evidence .entry-reference');
check(one('#entry-evidence summary').textContent.includes('gcd · 0x1001f40') &&
      /^1 reference\b\D+0\b.*claim/.test(one('#entry-evidence .entry-counts').textContent),
      'an incoming call alone does not establish an entry claim');
check(row.querySelector('.entry-site span').textContent === 'Call from 0x1002267' &&
      row.textContent.includes('Site outside this export') && !row.querySelector('a'),
      'show the omitted caller as text without a dead link');
check(row.textContent.includes('flow') && row.textContent.includes('reference only') &&
      row.textContent.includes('function 0x10021a0 · operand 0'), 'retain the omitted caller’s provenance');
"""

LIMITS = r"""
const literal = '測試 <img src=x>\u202e' + 'x'.repeat(180);
const escaped = '測試 <img src=x>\\u202e';
report.functions[0].evidence = {
    at:'0x1001930', author:literal, trace_truncated:true,
    decision:{at:'0x1001930', accepted:true, reason:literal},
    claims:1, total:11, more:'2',
    rows:[
        {from:'0x101', operand:1, kind:'Call', author:literal, unit:'Whole', claims_entry:true},
        {from:'0x102', operand:2, kind:'Pointer', author:'flow', unit:{Place:{at:'0x100'}}, claims_entry:false}
    ]
};
report.functions[1].evidence = null;
click('#coverage');
click('#entry-evidence summary');
const box = el('entry-evidence'), list = box.querySelector('ul');
const rows = all('#entry-evidence .entry-reference');
check(/^11 references\b\D+1\b.*claim/.test(box.querySelector('.entry-counts').textContent) && rows.length === 2 &&
      box.querySelector('.limited').textContent.includes('Showing 2 of 11 references.') &&
      box.querySelector('.limited code').textContent === 'gut entry-evidence 0x1001930 --after 2',
      'retain whole counts and the continuation command for a partial page');
check(box.querySelector('.entry-trial').textContent.includes('Leftover code trial · Accepted') &&
      box.querySelector('.entry-trace').textContent.includes('not retained'),
      'distinguish a recorded trial from incomplete discovery history');
check([box.querySelector('.entry-author'), box.querySelector('.entry-trial'), rows[0]]
      .every(node => node.textContent.includes(escaped)) && !box.querySelector('img'),
      'render markup literally and expose direction controls in authors and reasons');
check(rows[0].textContent.includes('whole program · operand 1') &&
      rows[1].textContent.includes('region piece 0x100 · operand 2'), 'distinguish program and region evidence');
check(list.tabIndex === 0 && list.getAttribute('aria-label') === 'Incoming calls and pointers' &&
      [el('coverage-dialog'), box, list].every(node => node.scrollWidth <= node.clientWidth),
      'keep long labels within the focusable list on narrow screens');
click('#close-coverage');
await navigate(() => click('#next'));
click('#coverage');
check(one('#entry-evidence summary').textContent.includes('0x1001960') &&
      one('#entry-evidence .entry-unavailable').textContent.includes('unavailable') &&
      !one('#entry-evidence :is(.entry-empty, .entry-counts, .entry-trial, .entry-trace, .limited, ul)'),
      'missing evidence replaces stale counts, trials and references without implying zero');
"""

EXTRA_PROBES = {
    "coverage-entry-selection": ("coverage-selected", SELECTION, "390,844"),
    "coverage-entry-limits": (FIXTURE, LIMITS, "390,844"),
}
