"""Verify arithmetic, symbol resolution and navigation in the offline calculator."""

SETUP = r"""
const picker = el('calculator-dialog'), field = el('calculator-expression'), go = el('calculator-go');
const error = el('calculator-error'), hex = el('calculator-hex'), decimal = el('calculator-decimal');
const high = el('calculator-high'), low = el('calculator-low');
function open() {
    press('p',true);
    el('commands-query').value = 'Calculator';
    el('commands-query').dispatchEvent(new Event('input'));
    click('#commands-list button');
    check(picker.open && document.activeElement === field && field.selectionStart === 0 &&
        field.selectionEnd === field.value.length, 'open and select the expression through Commands');
}
function type(source) {
    field.value = source;
    field.dispatchEvent(new Event('input'));
}
function expect(source,value) {
    type(source);
    check(error.hidden && field.getAttribute('aria-invalid') === 'false' &&
        decimal.textContent === String(value), source + ' should yield ' + value + ', found ' +
        (error.textContent || decimal.textContent));
}
function reject(source,reason) {
    type(source);
    check(!error.hidden && error.textContent.includes(reason) && field.getAttribute('aria-invalid') === 'true' &&
        !decimal.textContent && !hex.textContent && !high.textContent && !low.textContent && go.hidden,
        'clear output and explain ' + source + ', found ' + error.textContent);
}
function fits() {
    return picker.scrollWidth <= picker.clientWidth && field.getBoundingClientRect().right <= innerWidth;
}
open();
"""

CHECKS = SETUP + r"""
check(field.value === '$' && hex.textContent === '0x1001f40' && !go.hidden && fits(), 'start at the program counter');
expect('0x10 + 0b10 * 0o10',32);
expect('16 - 4 - 2',10);
expect('(1 + 2) * 7 / 4',5);
expect('-11 / 4',-2);
expect('17 % 5 + +3',5);
expect('1 << 3 + 2',32);
expect('0x20 | 0x11 ^ 0x18 & 0x10',33);
expect('~0 >> 63',1);
expect('0xffffffffffffffff << 1',18446744073709551614n);
expect('0x20000000000001 - 0x20000000000000',1);
expect('-9223372036854775808',-9223372036854775808n);
check(hex.textContent === '0x8000000000000000' && high.textContent === '\\x80' + '\\x00'.repeat(7) &&
      low.textContent === '\\x00'.repeat(7) + '\\x80' && fits(), 'show negative two’s complement bytes in either order');
expect("'AB'",16706);
check(hex.textContent === '0x4142' && high.textContent === 'AB' && low.textContent === 'BA', 'packed ASCII');
expect('0x41001b5c',0x41001b5c);
check(high.textContent === 'A\\x00\\x1b\\\\' && low.textContent === '\\\\\\x1b\\x00A', 'escape control bytes and backslashes');
expect("'<' << 32 | 'img>'",0x3c696d673e);
check(high.textContent === '<img>' && !one('#calculator-dialog img'), 'display characters as inert text');
expect('0',0);
check(low.textContent === '\\x00' && high.textContent === '\\x00', 'zero has one byte');
for (const [source,reason] of [
    ['', 'Expected'], ['1 +', 'Expected'], ['20 30','Unexpected'], ['(2 * 7','closing parenthesis'],
    ['10 / 0','divide by zero'], ['2 % (5 - 5)','divide by zero'], ['1 << 64','Shift'], ['1 >> -1','Shift'],
    ['0xffffffffffffffff + 1','64-bit'], ['-9223372036854775809','64-bit'], ['0x10000000000000000','64-bit'],
    ['1 << 999999999999999999','Shift'], ['('.repeat(40) + '1' + ')'.repeat(40),'nested'],
    ['9'.repeat(257),'256'], ["'123456789'",'ASCII'], ['0b12','Unexpected']
]) reject(source,reason);
// Exercise ambiguous and unusual symbols alongside the real fixture, before the lazy index is built.
const aliases = [{name:'two words',at:'0x1001f40'}, {name:'repeated',at:'0x1'}, {name:'repeated',at:'0x2'},
    {name:'foreign',at:'#deadbeef:0x1001f40'}, {name:'odd "name" <img>',at:'0x1001f40'},
    {name:'42nd',at:'0x2a'}, {name:'測試',at:'0x3'}, {name:'X'.repeat(242),at:'0x42'},
    ...Array.from({length:20},(_,i) => ({name:'many_' + i,at:'0x1'}))];
functions.push(...aliases.map(f => ({i:0,...f})));
expect('"two words" - gcd',0);
functions.splice(-aliases.length);
reject('repeated','Ambiguous');
reject('foreign','main memory');
reject('GCD','Unknown');
reject('window.calculatorExecuted = 1','Unknown');
reject('"<img onerror=alert(1)>"','Unknown');
check(!window.calculatorExecuted && !one('#calculator-dialog img') && fits(), 'expressions never run as code or markup');
const list = el('calculator-list'), suggestions = () => all('#calculator-list [role=option]');
const active = () => el(field.getAttribute('aria-activedescendant'));
const dismissed = () => list.hidden && !list.childElementCount && field.getAttribute('aria-expanded') === 'false' &&
    !field.hasAttribute('aria-activedescendant');
function typeAt(value,caret) {
    field.value = value;
    field.setSelectionRange(caret,caret);
    field.dispatchEvent(new Event('input'));
}
function key(key,modifiers={}) {
    return !field.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...modifiers}));
}
check(dismissed() && field.getAttribute('role') === 'combobox' && field.getAttribute('aria-autocomplete') === 'list' &&
    field.getAttribute('aria-controls') === list.id && list.getAttribute('role') === 'listbox',
    'no stale completions and an accessible name picker');
typeAt('2 * (GCx + 1)',7);
check(!list.hidden && field.getAttribute('aria-expanded') === 'true' && active() === suggestions()[0] &&
    active().getAttribute('aria-selected') === 'true' && active().firstChild.textContent === 'gcd' &&
    active().lastChild.textContent === '0x1001f40' && fits(), 'match before the caret and preserve exported case');
check(key('ArrowDown') && active() === suggestions()[1] && key('ArrowUp') && active() === suggestions()[0] &&
    one('#calculator-list [aria-selected=true]') === active() && document.activeElement === field,
    'choose with arrows without moving text focus');
check(key('Enter') && dismissed() && field.value === '2 * (gcd + 1)' && field.selectionStart === 8 &&
    field.selectionEnd === 8 && decimal.textContent === String(2 * (0x1001f40 + 1)),
    'replace only the partial name, place the caret after the insertion and evaluate');
type('gcd::place_1001f4');
check(key('Enter') && field.value === 'gcd::place_1001f4a' && hex.textContent === '0x1001f4a' &&
    !go.hidden && picker.open && !location.hash, 'accept a scoped label without jumping');
type('odd');
check(!one('#calculator-list img') && active().firstChild.textContent.includes('<img>'),
    'never interpret a suggested name as markup');
check(!active().dispatchEvent(new MouseEvent('mousedown',{bubbles:true,cancelable:true})),
    'pressing an option keeps focus in the expression');
active().click();
check(dismissed() && field.value === '"odd ""name"" <img>"' && hex.textContent === '0x1001f40' &&
    document.activeElement === field && !location.hash, 'pointer insertion quotes spaces and doubles embedded quotes');
typeAt('1 + "two w" - gcd',10);
check(key('Enter') && field.value === '1 + "two words" - gcd' && decimal.textContent === '1',
    'replace a quoted name without losing its surrounding expression');
type('"42');
check(key('Enter') && field.value === '"42nd"' && decimal.textContent === '42', 'complete a leading digit inside quotes');
type('測');
check(key('Enter') && field.value === '測試' && decimal.textContent === '3', 'complete a Unicode name');
for (const prefix of ['repe','fore']) {
    type(prefix);
    check(!suggestions().some(row => ['repeated','foreign'].includes(row.firstChild.textContent)),
        'skip ambiguous and non-main addresses');
}
type('many_');
check(suggestions().length === 8 && key('ArrowUp') && active() === suggestions().at(-1) && fits(),
    'bound the suggestion list and wrap the selection');
check(key('Escape') && dismissed() && picker.open && field.value === 'many_' && !key('Enter'),
    'Escape dismisses only the list, leaving no stale action');
type('xx');
check(fits() && list.scrollWidth <= list.clientWidth, 'wrap long names inside the picker');
type(' '.repeat(20) + 'xx');
check(dismissed(), 'never insert an expression too long to evaluate');
type('gc');
field.setSelectionRange(0,0);
check(!key('Enter') && dismissed() && field.value === 'gc', 'moving the caret invalidates old completions');
field.setSelectionRange(2,2);
field.dispatchEvent(new InputEvent('input',{isComposing:true}));
check(dismissed() && !key('Enter',{isComposing:true}), 'leave input method composition alone');
for (const source of ["'gc", "'gc'", '0x', '0x1', '$', 'gc + ', 'gc'.repeat(129)]) {
    type(source);
    check(dismissed(), 'no symbol suggestions for ' + source.slice(0,16));
}
reject('"gcdd','Expected');
expect('gcd::place_1001f4a - gcd',10);
expect('place_1001f4a + 11',0x1001f55);
expect('gcd + 2',0x1001f42);
check(go.hidden && !location.hash, 'byte inside an instruction is not a destination');
expect('$ + 0x15',0x1001f55);
check(!go.hidden && !location.hash, 'defer the jump until requested');
await navigate(() => go.click());
check(!picker.open && one('#assembly .active')?.textContent.includes('DIV'), 'go to an exported instruction');
open();
check(field.value === '$ + 0x15' && hex.textContent === '0x1001f6a', 'reevaluate the retained expression at the new location');
expect('$ - gcd',21);
expect('main',BigInt(entries.find(e => e.listing.name === 'main').listing.at));
await navigate(() => go.click());
check(el('name').textContent === 'main', 'go to another function by name');
open();
click('#calculator-close');
check(!picker.open && el('name').textContent === 'main', 'close without navigating');
"""

EMPTY = SETUP + r"""
check(field.value === '0' && go.hidden && fits(), 'an empty export still has a calculator');
reject('$','no current address');
reject('main','Unknown');
check(el('calculator-list').hidden && field.getAttribute('aria-expanded') === 'false', 'empty exports have no suggestions');
expect('2 + 3 * 4',14);
check(go.hidden, 'no invented destinations in an empty export');
"""

EXTRA_PROBES = {"calculator-empty": ("empty", EMPTY, "390,844")}
