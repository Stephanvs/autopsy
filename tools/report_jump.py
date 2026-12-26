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
const generated = el('jump-generated');
check(generated.checked && !generated.disabled && report.generated_names.includes('0x1001f4a'),
      'address-derived names are searchable by default');
generated.click();
check(!rows().length && document.activeElement === field, 'hide the generated label and keep typing');
for (const name of ['gcd::place_1001f4a','gcd::place_1001f4a+0xb','place_1001f4a+0xb']) {
    type(name);
    check(!rows().length, 'hide generated name in ' + name);
}
type('0x1001f4a');
check(chosen()?.textContent.includes('Address') && el('jump-preview').textContent.includes('CMP'),
      'direct addresses remain available without generated names');
type('gcd::next');
check(chosen()?.textContent.includes('Variable in gcd'), 'keep explicit scopes');
type('gcd+0x15');
check(chosen()?.textContent.includes('0x1001f55'), 'keep offsets from named functions');
generated.click();
for (const text of ['0x1001f55','16785237','0o100017525','0b1000000000001111101010101','gcd+21','+0x15','$+21',
                    'gcd::place_1001f4a+0xb','file:0xf55','FILE: 3925']) {
    type(text);
    check(chosen()?.textContent.includes('0x1001f55'), 'address expression ' + text);
}
radix('0x');
type('file:f55');
check(chosen()?.textContent.includes('File offset in gcd') && el('jump-preview').textContent.includes('DIV'),
      'use the selected base for unprefixed file offsets');
type('1001f55');
check(el('jump-preview').textContent.includes('DIV'), 'hexadecimal as default');
radix('');
check(!rows().length, 'switch back to decimal');
for (const invalid of ['+0xffffffffffffffff','-0x1001f41','0x1001f42','0x10000000000000000','<img>',
                       'file:0xf42','file:0x1001f55','file:-1','file:0x10000000000000000','main::place_1001f4a+0xb']) {
    type(invalid);
    go();
    check(!rows().length && picker.open && !one('#jump-dialog img') && !location.hash, 'no target for ' + invalid);
}
const offsets = report.file_offsets;
delete report.file_offsets;
type('file:0xf55');
check(!rows().length, 'older exports have no file destinations');
const high = {start:'0x1001f53',last:'0x1001f55',file:'0xfffffffffffffffd'};
report.file_offsets = [high,high,{start:'0x1001f4a',last:'0x1001f4a',file:'0xffffffffffffffff'}];
type('file:0xffffffffffffffff');
check(rows().length === 2 && chosen().textContent.includes('0x1001f55'), 'preserve 64-bit offsets and distinct mappings');
key('ArrowDown');
check(el('jump-preview').textContent.includes('CMP'), 'preview an alternate mapping of the same file byte');
report.file_offsets = offsets;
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
click('[data-layout=source]');
press('g');
type('file:0xf55');
await navigate(go);
check(!el('assembly').hidden && one('#assembly .active')?.textContent.includes('DIV') &&
      reportHistory.currentAddress() === '0x1001f55', 'open the destination of a copied file offset');
press('g');
check(chosen().querySelector('strong')?.textContent === 'file:0xf55' && !chosen().querySelector('span') &&
      chosen().textContent.includes('0x1001f55'),
      'keep both the file query and resolved address in recent jumps');
click('#jump-close');
click('[data-layout=source]');
press('g');
type('file:0xf40');
await navigate(go);
check(!el('assembly').hidden && one('#assembly .active')?.textContent.includes('PUSH'),
      'reveal assembly when a file offset lands exactly at the entry');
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

GENERATED = r"""
const target = functions.find(f => f.at === '0x1001c20'), entry = functions.find(f => f.name === 'main');
check(report.generated_names.includes(target.at) && !report.generated_names.includes(entry.at),
      'stripped function and known entry point have different provenance');
// Simulate an explicit symbol with an address-like spelling before indexing the picker.
entry.name = 'function_12345678';
const field = el('jump-field'), include = el('jump-generated');
const chosen = () => one('#jump-list [aria-selected=true]');
function lookup(text) {
    field.value = text;
    field.dispatchEvent(new Event('input'));
    return chosen();
}
press('g');
check(lookup(target.name)?.textContent.includes('Function'), 'find a generated function');
const bodyText = entries[target.i].source.Recovered.text;
const type = bodyText.spans.find(s => s.ink === 'Type');
const name = decoder.decode(encoder.encode(bodyText.text).subarray(type.from,type.to));
const scoped = target.name + '::' + name;
check(lookup(scoped)?.textContent.includes('Type in ' + target.name), 'scope a type by generated name');
lookup(target.name + '+0');
await navigate(() => chosen().click());
press('g');
check(chosen().querySelector('strong')?.textContent === target.name + '+0', 'remember generated offset queries');
include.click();
check(!one('#jump-list strong') && !lookup(target.name) && !lookup(target.name + '+0') && !lookup(scoped),
      'hide generated recent jumps, names, expressions and qualifiers');
lookup(name);
check(all('#jump-list button').some(row => row.textContent.includes('Type in ' + target.name)),
      'an unqualified type remains searchable in an unnamed function');
check(lookup(entry.name)?.textContent.includes('Function') &&
      lookup(entry.name + '+0')?.textContent.includes(entry.at), 'keep explicit generated-looking function names');
check(lookup(target.at)?.textContent.includes('Address'), 'direct access to a generated function');
lookup('');
include.click();
check(chosen().querySelector('strong')?.textContent === target.name + '+0', 'restore hidden recent jumps');
"""

EXTRA_PROBES = {
    "jump-region": ("coverage-selected", REGION, "390,844"),
    "jump-comment": ("unicode", COMMENT),
    "jump-generated": ("stripped", GENERATED, "390,844"),
}
