"""Verify margin markers without changing code tokens, search, pins or opt-in bookmarks."""

CHECKS = r"""
await Promise.resolve();
const markers = el('markers'), dialog = el('markers-dialog'), source = one('#source .code');
const marked = (scope,kind) => all(scope + ' .row[data-margin~="' + kind + '"]');
const has = (row,kind) => row.matches('[data-margin~="' + kind + '"]');
const icons = row => (getComputedStyle(row).backgroundImage.match(/gradient/g) ?? []).length;
const note = one('#assembly .row[data-note]'), related = one('#source .row[data-line="3"]');
const text = source.textContent, children = Array.from(related.childNodes);
check(markers.offsetWidth && !dialog.open && markers.getAttribute('aria-haspopup') === 'dialog',
      'offer margin options beside code');
check(marked('#assembly','bookmark').length === 1 && has(note,'bookmark') && has(related,'bookmark') &&
      note.textContent.includes('DIV') && related.textContent.includes('a % b') && icons(related) === 1,
      'flag an exported bookmark on its instruction and linked source line');
check(!marked('#source','warning').length && !marked('#assembly','warning').length &&
      !marked('#panes','find').length && !marked('#panes','pin').length, 'do not invent other findings');
const loop = one('#source [data-line="2"] .fold');
check(loop.getBoundingClientRect().left - source.getBoundingClientRect().left >= 20,
      'reserve space before the fold control');
loop.click();
check(related.hidden && !related.offsetHeight, 'fold a marked line with its marker');
loop.click();
check(!related.hidden && has(related,'bookmark') && icons(related) === 1, 'reveal the same mark when reopened');
const local = related.querySelector('[data-local]');
local.click();
click('#highlights');
click('#highlight-apply');
click('#highlights-close');
await Promise.resolve();
check(local.dataset.highlight && has(related,'pin') && marked('#source','pin').length > 1,
      'show each use of a pinned local');
click('#find-code');
const input = el('find-text');
function find(value) {
    input.value = value;
    input.dispatchEvent(new Event('input'));
}
find('a % b');
await Promise.resolve();
const match = Array.from(CSS.highlights.get('find-current'))[0];
check(has(related,'find') && icons(related) === 3 && marked('#source','find').length === 1 &&
      related.getAttribute('aria-description') === 'Bookmark · Find match · Pinned name',
      'show distinct overlapping markers and describe them without relying on color');
const warnings = entries[current].source.Recovered.warnings;
warnings.push({at:0x1001f55,what:'Incomplete operation'});
find('a % b');
await Promise.resolve();
check(has(note,'warning') && has(related,'warning') && icons(related) === 4 &&
      marked('#assembly','warning').length === 1, 'map a decompiler warning to its exact instruction');
const activeHit = Array.from(CSS.highlights.get('find-current'))[0];
source.focus();
source.dispatchEvent(new KeyboardEvent('keydown',{key:'Home',bubbles:true,cancelable:true}));
const cursor = CSS.highlights.get('code-cursor');
markers.focus();
markers.click();
check(dialog.open && dialog.scrollWidth <= dialog.clientWidth && all('#markers-dialog label').length === 4 &&
      all('#markers-dialog .symbol').every(icon => icons(icon) === 1) &&
      all('#markers-dialog input').every(box => box.checked && box.labels[0].innerText.length > 10),
      'explain each shape, color and meaning in a narrow legend');
for (const [index,kind] of ['warning','find','pin','bookmark'].entries()) {
    el('markers-' + kind).click();
    check(!marked('#panes',kind).length && icons(related) === 3-index, 'hide only the ' + kind + ' markers');
}
check(!related.hasAttribute('aria-description') && note.dataset.note === 'Arithmetic / Remainder' &&
      local.dataset.highlight && String(match) === 'a % b' && Array.from(CSS.highlights.get('find-current'))[0] === activeHit &&
      cursor && CSS.highlights.get('code-cursor') === cursor, 'preserve bookmark labels, pins, search and cursor ranges');
click('#markers-close');
check(!dialog.open && document.activeElement === markers && !one('.row[data-margin]'), 'keep choices after closing');
click('#markers');
check(all('#markers-dialog input').every(box => !box.checked), 'remember each choice in the tab');
click('#markers-reset');
click('#markers-close');
check(icons(related) === 4 && source.textContent === text && children.every((node,i) => related.childNodes[i] === node),
      'restore all markers without changing the source or its nodes');
warnings.pop();
click('#find-close');
click('#highlights');
click('#highlight-clear');
click('#highlights-close');
await Promise.resolve();
check(icons(related) === 1 && has(related,'bookmark') && !marked('#panes','warning').length,
      'remove stale markers after clearing finds and pins');
for (const layout of ['assembly','source','both']) {
    click('[data-layout=' + layout + ']');
    const header = markers.closest('.bar');
    check(markers.offsetWidth && header.scrollWidth <= header.clientWidth, 'reach marker controls in layout ' + layout);
}
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'main').listing.at; });
check(!marked('#panes','bookmark').length, 'remove a previous function’s marks');
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'gcd').listing.at; });
check(marked('#assembly','bookmark').length === 1, 'decorate the reopened function');

const code = 'x\n'.repeat(400) + 'unavailable\nnext';
panes[0] = pane('source',{text:code,spans:[{ink:'Warning',from:800,to:811}]},'');
await Promise.resolve();
check(!marked('#source','warning').length, 'do not attach later warnings to the first page');
click('#source .paging button:last-child');
await Promise.resolve();
const caution = marked('#source','warning')[0];
check(caution.dataset.line === '401' && icons(caution) === 1, 'show a warning token on the next page');
const selection = window.getSelection();
selection.selectAllChildren(caution);
el('markers-warning').click();
check(selection.toString() === 'unavailable' && icons(caution) === 0, 'marker visibility preserves native selection');
selection.removeAllRanges();
"""

EXTRA_PROBES = {
    "markers-private": ("no-marks", r"""
await Promise.resolve();
click('#markers');
check(report.bookmarks === null && !el('markers-bookmark') && !one('[data-note]') &&
      !one('.row[data-margin~="bookmark"]') && !el('markers-dialog').innerText.includes('Bookmark'),
      'an export without bookmarks exposes no bookmark legend or marker');
click('#markers-reset');
check(!one('.row[data-margin~="bookmark"]'), 'Show all cannot reveal omitted bookmarks');
""", "390,844"),
}
