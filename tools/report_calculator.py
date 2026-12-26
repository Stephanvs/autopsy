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
    {name:'foreign',at:'#deadbeef:0x1001f40'}];
functions.push(...aliases.map(f => ({i:0,...f})));
expect('"two words" - gcd',0);
functions.splice(-aliases.length);
reject('repeated','Ambiguous');
reject('foreign','main memory');
reject('GCD','Unknown');
reject('window.calculatorExecuted = 1','Unknown');
reject('"<img onerror=alert(1)>"','Unknown');
check(!window.calculatorExecuted && !one('#calculator-dialog img') && fits(), 'expressions never run as code or markup');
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
expect('2 + 3 * 4',14);
check(go.hidden, 'no invented destinations in an empty export');
"""

EXTRA_PROBES = {"calculator-empty": ("empty", EMPTY, "390,844")}
