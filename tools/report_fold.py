"""Verify folding, search, navigation and copying in the standalone code browser."""

CHECKS = r"""
const code = one('#source .code'), text = () => all('#source .row').map(row => row.textContent).join('\n');
const line = n => one('#source .row[data-line="' + n + '"]');
const toggle = n => line(n).querySelector('button.fold');
const expanded = n => toggle(n).getAttribute('aria-expanded') === 'true';
const original = entries[0].source.Recovered.text.text;
const pref = el('settings-fold-declarations');
function command(label) {
    click('#commands');
    const action = all('#commands-list button').find(node => node.textContent === label);
    check(action, 'available command ' + label);
    action.click();
}
function find(value) {
    const field = el('find-text');
    field.value = '';
    click('#find-code');
    field.value = value;
    field.dispatchEvent(new Event('input'));
    const hit = Array.from(CSS.highlights.get('find-current') || [])[0];
    check(hit?.toString() === value && hit.getBoundingClientRect().width > 0,
        'find opens the exact text range for ' + value);
    click('#find-close');
}
function visit(name) {
    return navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === name).listing.at; });
}
check(expanded(1) && expanded(2) && !toggle(3) && !one('#assembly .fold') && text() === original,
    'start expanded and skip single declarations and assembly');
const loop = toggle(2);
loop.focus();
loop.click();
check(!expanded(2) && !line(2).hidden && line(3).hidden && line(6).hidden && !line(7).hidden &&
    document.activeElement === loop && loop.getAttribute('aria-label').includes('Unfold block') &&
    loop.getBoundingClientRect().right <= line(2).querySelector('.Keyword').getBoundingClientRect().left,
    'collapse the loop into its opener without covering code or losing focus');
check(text() === original && !one('#source .active'), 'gutter clicks leave source text and code selection alone');
click('#copy-code');
check(el('copy-output').value === original, 'whole function copy includes hidden rows without controls');
click('#copy-close');
toggle(1).click();
check(all('#source .row:not([hidden])').length === 1, 'collapse a whole function');
toggle(1).click();
check(!expanded(2) && !line(2).hidden && line(3).hidden, 'keep nested fold state');
find('a % b;');
check(expanded(2) && line(3).offsetHeight, 'find reveals a hidden expression across tokens');
toggle(2).click();
all('#assembly .Keyword').find(node => node.textContent === 'DIV').click();
check(expanded(2) && line(3).classList.contains('active'), 'assembly synchronization reveals a hidden origin');
toggle(1).click();
all('#source [data-line="1"] [data-bracket]').find(node => node.textContent === '{').click();
click('#match');
check(expanded(1) && line(8).querySelector('.picked')?.offsetWidth, 'jump to a folded closing brace');

await visit('copy_twice');
check(expanded(2) && line(2).querySelector('.declarations')?.offsetWidth && !line(4).hidden,
    'detect consecutive initialized and uninitialized locals');
toggle(2).click();
check(!expanded(2) && !line(2).querySelector('.declarations').offsetWidth && line(3).hidden &&
    line(4).hidden && !line(5).hidden && getComputedStyle(line(2),'::after').content.includes('3 local declarations'),
    'replace the declaration list with one summary');
const selection = window.getSelection();
selection.setBaseAndExtent(line(1),0,line(5),line(5).childNodes.length);
document.dispatchEvent(new Event('selectionchange'));
check(selection.toString() === line(1).textContent + '\n\n' + line(5).textContent &&
    el('selection-size').textContent === '3 addresses',
    'a summary contributes no declaration text or hidden initializer addresses to the selection');
selection.removeAllRanges();
find('malloc(64)');
check(expanded(2), 'a match on the summary line restores the first declaration');
command('Fold declarations');
check(!expanded(2), 'fold declarations with the palette');
command('Unfold declarations');
check(expanded(2), 'unfold declarations with the palette');
const branches = all('#source .row').filter(row => row.textContent.includes('} else {'));
const arm = Number(branches[0].dataset.line);
toggle(5).click();
check(line(6).hidden && !line(arm).hidden && !line(arm+1).hidden, 'keep the shared else opener');
toggle(arm).click();
toggle(5).click();
check(!line(6).hidden && !line(arm).hidden && line(arm+1).hidden, 'fold either branch independently');
command('Unfold all pseudocode');
check(!one('#source .row[hidden]') && text() === entries[current].source.Recovered.text.text,
    'restore every row without altering any text');
click('#settings');
check(!pref.checked, 'folding is opt-in');
pref.click();
click('#settings-cancel');
click('#settings');
check(!pref.checked && expanded(2), 'cancel keeps the original default');
pref.click();
click('#settings-apply');
check(!expanded(2), 'apply the default to the current function');
await visit('main');
check(!expanded(2) && line(3).hidden && !line(4).hidden && !toggle(4),
    'apply the default to arrays and pointers in the next function and stop before a cast');
click('#settings');
click('#settings-reset-fold');
click('#settings-apply');
check(expanded(2) && !line(3).hidden, 'reset opens declarations');

const long = ['void f() {','  /* { */','  puts("}");',...Array(401).fill('  work();'),'}'].join('\n');
panes[0] = pane('source',{text:long,spans:[]},'');
check(all('#source .fold').length === 1 && !toggle(2) && !toggle(3), 'ignore braces in comments and strings');
toggle(1).click();
click('#source .paging button:last-child');
check(line(401).offsetHeight && line(405).offsetHeight, 'paging into a long collapsed block reveals its contents');
click('#source .paging button:first-child');
check(expanded(1), 'returning to the first page reflects the reopened block');
toggle(1).click();
find('work();');
check(expanded(1), 'search reopens a block extending past the page');
const cross = ['void f() {','  if (a) {',...Array(398).fill('    work();'),
    '    target();','  }','  if (b) {','    visible();','  }','}'].join('\n');
panes[0] = pane('source',{text:cross,spans:[]},'');
toggle(2).click();
toggle(1).click();
find('visible();');
check(line(401).hidden && line(402).hidden && !line(403).hidden,
    'jumping past an inner fold opens only the enclosing block');
toggle(403).click();
check(line(401).hidden && line(404).hidden, 'an unrelated toggle preserves the previous page fold');
find('target();');
check(!line(401).hidden && line(404).hidden, 'reveal only the cross-page fold containing the match');
toggle(403).click();
click('#source .paging button:first-child');
check(expanded(2), 'the earlier page reflects the visible match');
toggle(2).click();
find('if (b)');
command('Unfold all pseudocode');
check(!one('#source .row[hidden]'), 'unfold all includes continuations from an earlier page');
panes[0] = pane('source',{text:'if (x) {\n  f();\n] }',spans:[]},'');
check(!one('#source .fold'), 'never fold across an unmatched delimiter');
"""
