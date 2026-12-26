"""Verify linked destinations, numeric input, previews and reuse of relative jumps."""

CHECKS = r"""
const picker = el('jump-dialog'), field = el('jump-field'), base = el('jump-base');
const rows = () => all('#jump-list button');
const chosen = () => one('#jump-list [aria-selected=true]');
const key = key => field.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true}));
const go = () => key('Enter');
function type(text) {
    field.value = text;
    field.dispatchEvent(new Event('input'));
}
function radix(prefix) {
    base.value = prefix;
    base.dispatchEvent(new Event('change'));
}
press('g');
check(picker.open && document.activeElement === field && rows().length > 10, 'open jump picker with G');
check(picker.scrollWidth <= picker.clientWidth && el('jump-list').scrollWidth <= el('jump-list').clientWidth,
      'jump controls fit the available width');
type('maIN');
check(chosen().textContent.includes('main') && el('jump-preview').textContent.includes('main(') &&
      el('name').textContent === 'gcd' && !location.hash, 'preview the matching function without navigating');
type('snprintf');
check(rows().length >= 2 && rows().some(b => b.textContent.includes('Import in copy_twice')), 'import use sites');
key('ArrowDown');
check(chosen() === rows()[1] && el('jump-preview').textContent.includes('snprintf'), 'keyboard previews uses');
key('ArrowUp');
check(chosen() === rows()[0], 'previous candidate');
type('%s%s');
check(chosen().textContent.includes('String in copy_twice') && chosen().textContent.includes('0x1002165'),
      'string site rather than string storage');
type('Remainder');
check(chosen().textContent.includes('Bookmark in gcd') && el('jump-preview').textContent.includes('DIV'),
      'bookmark and assembly preview');
type('place_1001f4a');
check(chosen().textContent.includes('Label in gcd') && el('jump-preview').textContent.includes('CMP'), 'label');
for (const text of ['0x1001f55','16785237','0o100017525','0b1000000000001111101010101','gcd+21','+0x15','$+21']) {
    type(text);
    check(chosen()?.textContent.includes('0x1001f55'), 'address expression ' + text);
}
radix('0x');
type('1001f55');
check(el('jump-preview').textContent.includes('DIV'), 'hexadecimal as default');
radix('');
check(!rows().length, 'switch back to decimal');
for (const invalid of ['+0xffffffffffffffff','-0x1001f41','0x1001f42','0x10000000000000000','<img>']) {
    type(invalid);
    go();
    check(!rows().length && picker.open && !one('#jump-dialog img') && !location.hash, 'no target for ' + invalid);
}
type('gcd+0x15');
await navigate(go);
check(!picker.open && one('#assembly .active')?.textContent.includes('DIV') &&
      one('#source .active')?.textContent.includes('%'), 'jump into both panes');
click('#address');
check(chosen().textContent.includes('gcd+0x15') && chosen().textContent.includes('0x1001f55'),
      'reuse a typed expression with its resolved address');
type('-2');
await navigate(go);
check(one('#assembly .active').textContent.includes('XOR'), 'negative relative to last jump');
click('#sync');
all('#assembly .Keyword').find(node => node.textContent === 'CMP').click();
click('#address');
type('+4');
check(el('jump-preview').textContent.includes('JZ'), 'anchor at selected instruction with synchronization off');
type('main');
await navigate(go);
click('#address');
check(rows().length === 3 && chosen().textContent.includes('main'), 'recent jumps newest first');
await navigate(() => rows()[1].click());
check(el('name').textContent === 'gcd' && one('#assembly .active').textContent.includes('XOR'),
      'replay a relative jump at its original destination');
click('#address');
click('#jump-clear');
check(el('jump-clear').disabled && !one('#jump-list strong') && rows().length > 10, 'clear recent jumps');
click('#jump-close');
check(!picker.open && one('#assembly .active').textContent.includes('XOR'), 'cancel leaves selection intact');
click('#source [data-line="2"] .fold');
click('#address');
type('gcd::next');
check(rows().length === 1 && chosen().textContent.includes('Variable in gcd') &&
      el('jump-preview').textContent.includes('unsigned next ='), 'preview a local inside one function');
await navigate(go);
check(one('#source .active .marked')?.textContent === 'next' && one('#source .active').offsetHeight,
      'a source jump opens the enclosing fold');
press('g');
type('unsigned');
check(rows().filter(b => b.textContent.includes('Type in gcd')).length === 1,
      'one match per function using a type');
await navigate(go);
check(one('#source .active .marked')?.textContent === 'unsigned', 'highlight a type without an instruction address');
await navigate(() => press('[',true));
check(one('#source .active .marked')?.textContent === 'next', 'history restores a source token by UTF-8 offset');
"""

REGION = r"""
press('g');
el('jump-field').value = '.text';
el('jump-field').dispatchEvent(new Event('input'));
check(one('#jump-list button')?.textContent.includes('Region in gcd') &&
      el('jump-preview').textContent.includes('unsigned gcd('), 'region points to the first included function');
await navigate(() => click('#jump-list button'));
check(location.hash === '#0x1001f40' && el('name').textContent === 'gcd', 'stay within a partial export');
"""

COMMENT = r"""
press('g');
el('jump-field').value = '測試';
el('jump-field').dispatchEvent(new Event('input'));
const result = one('#jump-list button');
check(result?.textContent.includes('Comment in gcd') && result.textContent.includes('🦀') &&
      !one('#jump-list script') && !window.accidental, 'Unicode comment rendered as plain text');
await navigate(() => result.click());
check(one('#assembly .active')?.textContent.includes('PUSH'), 'header comment opens the first instruction');
"""

EXTRA_PROBES = {"jump-region": ("coverage-selected", REGION, "390,844"), "jump-comment": ("unicode", COMMENT)}
