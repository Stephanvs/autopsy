"""Exercise code copy and full screen with a private clipboard and a mock display."""

CHECKS = r"""
const written = [], formatted = [];
let denied = false;
// Keep the real ClipboardItem and Blob constructors, but capture their input.
// Sequential Blob.text() reads can outlive Chromium's virtual time budget.
const contents = new WeakMap();
window.Blob = class extends Blob {
    constructor(parts,options) {
        super(parts,options);
        contents.set(this,parts.join(''));
    }
};
Object.defineProperty(navigator,'clipboard',{value:{
    writeText: async text => {
        if (denied) throw Error('Clipboard unavailable');
        written.push(text);
    },
    write: async items => {
        if (denied) throw Error('Clipboard unavailable');
        formatted.push(items);
    }
}});
const dialog = el('copy-dialog'), mode = el('copy-format'), output = el('copy-output');
const colored = el('copy-colored');
const selected = el('copy-selected'), write = el('copy-write'), repeat = el('copy-again');
const status = el('copy-status'), selection = window.getSelection();
function format(name) {
    mode.value = name;
    mode.dispatchEvent(new Event('change'));
}
function selectRows(first,last=first) {
    selection.setBaseAndExtent(first,0,last,last.childNodes.length);
}
function fits() {
    return dialog.scrollWidth <= dialog.clientWidth && (output.hidden ? colored : output).getBoundingClientRect().right <= innerWidth &&
        one('.tools').scrollWidth <= one('.tools').clientWidth;
}
async function clipboardListing(expected) {
    const items = formatted.at(-1), item = items[0];
    check(items.length === 1 && item.types.length === 2 && item.types.includes('text/html') &&
        item.types.includes('text/plain'), 'write both formats together in one clipboard item');
    const markup = await item.getType('text/html'), text = await item.getType('text/plain');
    const html = contents.get(markup), plain = contents.get(text);
    check(markup.size === encoder.encode(html).length && text.size === encoder.encode(plain).length,
        'preserve both UTF-8 payload sizes');
    const doc = new DOMParser().parseFromString(html,'text/html');
    check(plain === expected && doc.body.textContent === expected && doc.body.children.length === 1 &&
        doc.body.firstChild.matches('pre'), 'plain and rich text carry the same listing, including whitespace');
    check(Array.from(doc.body.querySelectorAll('*')).every(node => node.matches('span,pre') &&
        Array.from(node.attributes).every(attr => attr.name === 'style')), 'export only inert text and inline styles');
    return html;
}
const original = entries[0].source.Recovered.text.text;
check(!dialog.open && repeat.disabled && !written.length, 'copy requires an explicit request');
press('c',true);
check(dialog.open && document.activeElement === mode && mode.value === 'source' && fits(),
    'Alt+C opens a focused format picker');
check(output.value === original && !written.length && output.readOnly,
    'whole pseudocode preserves indentation without line numbers or markup');
format('text');
check(write.disabled && !output.value, 'no invented selection');
format('name');
check(write.disabled && !output.value, 'no stale identifier');
format('location');
check(output.value === '0x1001f40' && selected.parentElement.hidden && fits(), 'default to the function entry');
format('relative');
check(output.value === 'gcd+0x0' && fits(), 'include a zero delta at function entry');
format('file');
check(output.value === 'file:0xf40' && !written.length && fits(), 'preview the entry file offset without copying');
format('source');
write.click();
await Promise.resolve();
check(written.length === 1 && written[0] === original && !repeat.disabled, 'write the complete function');
click('#copy-close');
const local = one('#source .local');
local.click();
click('#copy-code');
check(mode.value === 'name' && output.value === local.textContent, 'offer a clicked identifier');
click('#copy-close');
const percent = all('#source .Punctuation').find(node => node.textContent === '%');
const left = Array.from(percent.closest('.row').querySelectorAll('.local')).find(node => node.textContent === 'a');
selection.setBaseAndExtent(left.firstChild,0,percent.firstChild,1);
press('p',true);
el('commands-query').value = 'Copy code';
el('commands-query').dispatchEvent(new Event('input'));
click('#commands-list button');
check(dialog.open && mode.value === 'text' && output.value === 'a %', 'keep the exact selection through the command palette');
click('#copy-close');
const rows = all('#assembly .row');
selectRows(rows[1],rows[2]);
click('#copy-code');
check(mode.value === 'text' && output.value.includes('PUSH RBP') && !output.value.includes('4889e5'),
    'selected text omits hidden byte fields');
format('bare');
check(selected.checked && !selected.disabled && output.value === 'PUSH RBP\nMOV RBP,RSP', 'bare assembly on selected rows');
format('bytes');
check(output.value === '55\n4889e5' && status.textContent.includes('16 bytes'), 'byte column is available explicitly');
format('address');
check(output.value === '0x1001f40  PUSH RBP\n0x1001f41  MOV RBP,RSP', 'add instruction addresses without padding or notes');
format('bare');
selected.click();
check(output.value.endsWith('RET') && output.value.includes('JMP place_1001f4a') &&
    !output.value.includes('used by') && !output.value.includes('gcd:') && !output.value.includes('0x1001f40'),
    'all instructions omit labels and annotations but retain symbolic operands');
selected.click();
write.click();
await Promise.resolve();
check(written.at(-1) === 'PUSH RBP\nMOV RBP,RSP', 'remember the selected instruction format');
click('#copy-close');
const divide = rows.find(row => row.textContent.includes('DIV dword ptr'));
selectRows(divide);
press('r',true);
await Promise.resolve();
check(!dialog.open && written.at(-1) === 'DIV dword ptr [RBP + -0x8]', 'repeat on the current rows in the same format');
selection.removeAllRanges();
repeat.click();
check(dialog.open && write.disabled && !output.value && written.length === 3,
    'never widen a missing selection to the whole function');
click('#copy-close');
denied = true;
selectRows(rows[1]);
repeat.click();
await Promise.resolve();
check(dialog.open && document.activeElement === output && output.value === 'PUSH RBP' &&
    output.selectionStart === 0 && output.selectionEnd === output.value.length && written.length === 3,
    'select the new output for manual copying when clipboard access fails');
click('#copy-close');
selection.removeAllRanges();
denied = false;

click('#settings');
const keywordColor = el('settings-color-Keyword');
keywordColor.value = '#123456';
keywordColor.dispatchEvent(new Event('input'));
click('#settings-apply');
selectRows(rows[1],rows[2]);
const two = selection.toString();
click('#copy-code');
format('html');
check(selected.checked && !selected.disabled && !colored.hidden && output.hidden && fits() &&
    colored.textContent === two && !two.includes('4889e5') && !formatted.length && written.length === 3,
    'preview selected colored rows without writing or exposing hidden bytes');
const push = all('#copy-colored span').find(node => node.textContent === 'PUSH');
check(push.style.color === 'rgb(18, 52, 86)' && getComputedStyle(push).color ===
    getComputedStyle(rows[1].querySelector('.Keyword')).color, 'carry the custom keyword color into the preview');
write.click();
await Promise.resolve();
check(formatted.length === 1 && !repeat.disabled && repeat.title.includes('Colored listing'),
    'remember the colored format only after an explicit copy');
check((await clipboardListing(two)).includes('rgb(18, 52, 86)'), 'preserve inline syntax colors on the clipboard');
click('#copy-close');
click('#bytes');
selectRows(divide);
const fullRow = selection.toString();
press('r',true);
await Promise.resolve();
check(!dialog.open && formatted.length === 2 && fullRow.includes(divide.querySelector('.bytes').textContent.trim()),
    'repeat the colored copy with the new selection and current byte visibility');
await clipboardListing(fullRow);
selection.removeAllRanges();
repeat.click();
check(dialog.open && write.disabled && mode.value === 'html' && !colored.textContent && formatted.length === 2,
    'do not expand a missing repeated selection to the full listing');
click('#copy-close');
click('#bytes');
for (const unavailable of [false,true]) {
    const savedWrite = navigator.clipboard.write;
    if (unavailable) navigator.clipboard.write = undefined;
    denied = !unavailable;
    selectRows(rows[1],rows[2]);
    repeat.click();
    await Promise.resolve();
    check(dialog.open && document.activeElement === colored && selection.toString() === two &&
        status.textContent.includes('Ctrl+C') && formatted.length === 2 && written.length === 3,
        'select the colored preview for manual copying when rich clipboard access fails or is unavailable');
    click('#copy-close');
    selection.removeAllRanges();
    navigator.clipboard.write = savedWrite;
    denied = false;
}
click('#sync');
click('[data-layout=source]');
percent.click();
press('c',true);
format('location');
check(output.value === '0x1001f55', 'resolve a clicked pseudocode token without assembly synchronization');
format('relative');
check(output.value === 'gcd+0x15', 'show the exact offset from the function entry');
format('file');
check(output.value === 'file:0xf55' && !write.disabled, 'resolve the original file offset of an instruction');
write.click();
await Promise.resolve();
check(written.at(-1) === 'file:0xf55' && repeat.title.includes('Original file offset'), 'remember the file offset format');
click('#copy-close');
click('[data-layout=assembly]');
all('#assembly .Keyword').find(node => node.textContent === 'CMP').click();
press('r',true);
await Promise.resolve();
check(!dialog.open && written.at(-1) === 'file:0xf4a', 'repeat with a new instruction in assembly-only view');
const offsets = report.file_offsets;
delete report.file_offsets;
repeat.click();
check(dialog.open && write.disabled && !output.value && status.textContent.includes('No original file offset') &&
    written.length === 5, 'an older export without a file map cannot repeat a stale offset');
report.file_offsets = offsets;
click('#copy-close');
selectRows(divide);
click('#copy-code');
format('file');
check(output.value === 'file:0xf55' && selected.parentElement.hidden, 'selected assembly overrides the last visit');
click('#copy-close');
selection.removeAllRanges();
click('[data-layout=both]');
click('#sync');
selection.setBaseAndExtent(percent.firstChild,0,percent.firstChild,1);
click('#copy-code');
format('location');
check(output.value === '0x1001f55', 'prefer the selected source token over another origin on the same line');
click('#copy-close');
selection.removeAllRanges();
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'main').listing.at; });
click('#copy-code');
format('relative');
check(output.value === 'main+0x0', 'switch the address and function name on navigation');
format('bare');
check(output.value.includes('CALL gcd') && output.value.includes('LEA RDI,[place_10009ce]') &&
    !output.value.includes('classify:') && !output.value.includes(';') && fits(),
    'exclude referenced strings and trailing comments from instructions');
format('html');
check(colored.textContent.includes('CALL gcd') && colored.textContent.includes('main:') &&
    !colored.querySelector('a,[href],[data-at]') && status.textContent.includes('All assembly pages') && fits(),
    'include labels and call names as inert text when copying the entire listing');
format('bare');
check(colored.hidden && !colored.childElementCount && !output.hidden && output.value.includes('CALL gcd'),
    'return to plain formats without retaining stale markup');
click('#copy-close');
const link = all('#source a').find(node => node.textContent === 'gcd');
link.focus();
press('c',true);
check(output.value === 'gcd' && mode.value === 'name', 'copy a focused identifier without following its link');
format('source');
const saved = panes[0].lines;
panes[0].lines = Array.from({length:402},(_,i) => [{text:'line ' + i}]);
format('source');
check(output.value.endsWith('line 400\nline 401'), 'include lines beyond the displayed page');
panes[0].lines = [[{text:'測'.repeat(2800000)}]];
format('source');
check(!output.value && write.disabled && status.textContent.includes('8 MiB'), 'bound copies by UTF-8 bytes');
panes[0].lines = [];
format('source');
check(write.disabled && status.textContent.includes('unavailable'), 'handle missing pseudocode');
panes[0].lines = saved;
const assembly = panes[1].lines, truncated = entries[current].listing.truncated;
const literal = '測試 🦀 </pre><img onerror="unexpected()"> & <b>text</b>';
panes[1].lines = Array.from({length:401},() => [{text:'line'}]);
panes[1].lines.push([{text:'; ',span:{ink:'Comment'}},{text:literal,span:{ink:'Text'}},{text:' <tail>'}]);
entries[current].listing.truncated = true;
format('html');
const allLines = 'line\n'.repeat(401) + '; ' + literal + ' <tail>';
check(colored.textContent === allLines && !colored.querySelector('img,b,tail') &&
    status.textContent.includes('truncated') && formatted.length === 2, 'preview off-page literal text and truncation');
write.click();
await Promise.resolve();
const payload = await clipboardListing(allLines);
check(payload.includes('&lt;/pre&gt;&lt;img') && payload.includes('&amp;') && payload.includes('&lt;tail&gt;'),
    'escape both styled and unstyled listing data');
panes[1].lines = [[{text:'&'.repeat(1680000)}]];
format('html');
check(!colored.childElementCount && write.disabled && status.textContent.includes('8 MiB'),
    'apply the copy budget to escaped HTML, including formatting');
panes[1].lines = [];
format('html');
check(write.disabled && status.textContent.includes('No assembly'), 'handle an empty listing');
panes[1].lines = assembly;
entries[current].listing.truncated = truncated;
click('#copy-close');

const full = el('full-screen');
let enabled = true, active = null, calls = 0;
Object.defineProperties(document,{
    fullscreenEnabled:{get:() => enabled}, fullscreenElement:{get:() => active},
    exitFullscreen:{value:async () => { calls++; active=null; }}
});
Object.defineProperty(document.documentElement,'requestFullscreen',{value:async () => {
    calls++;
    if (denied) throw Error('Denied');
    active=document.documentElement;
}});
const changed = () => document.dispatchEvent(new Event('fullscreenchange'));
changed();
check(!full.hidden && full.getAttribute('aria-pressed') === 'false' &&
    one('header').scrollWidth <= one('header').clientWidth, 'show full screen when supported');
press('g',true);
await Promise.resolve();
check(calls === 1 && full.getAttribute('aria-pressed') === 'true', 'request full screen on the report');
full.click();
await Promise.resolve();
check(calls === 2 && !active && full.getAttribute('aria-pressed') === 'false', 'exit with the same control');
denied = true;
full.click();
await Promise.resolve();
check(el('status').textContent.includes('blocked') && !active, 'explain blocked requests');
enabled = false;
changed();
press('g',true);
check(full.hidden && calls === 3, 'hide unavailable controls and shortcuts');

// Keep a real dialog and replace only the address data to cover spaces and
// high bits that the tiny ELF fixture cannot exercise.
const entry = functions[current], base = entry.at, origins = panes[1].origins;
const currentAddress = reportHistory.currentAddress;
function previewSite(start,at,listed=true) {
    entry.at = start;
    panes[1].origins = new Map(listed ? [[at,[0]]] : []);
    reportHistory.currentAddress = () => at;
    click('#copy-code');
}
previewSite('0xfffffffffffffffe','0xffffffffffffffff');
format('relative');
check(output.value === 'main+0x1', 'preserve low address bits up to the last 64-bit offset');
report.file_offsets = [{start:entry.at,last:'0xffffffffffffffff',file:'0x20000000000001'}];
format('file');
check(output.value === 'file:0x20000000000002', 'include the range end and preserve large file offsets');
report.file_offsets[0].file = '0xffffffffffffffff';
format('file');
check(!output.value && write.disabled, 'reject a file offset that would overflow');
click('#copy-close');
previewSite('#deadbeef:0x20','#deadbeef:0x10');
format('location');
check(output.value === '#deadbeef:0x10', 'keep the address space on an instruction address');
format('relative');
check(output.value === 'main-0x10', 'handle a disjoint body before the entry in the same space');
report.file_offsets = [{start:'0x10',last:'0x20',file:'0x0'}];
format('file');
check(!output.value && write.disabled, 'do not reuse a main space offset from another address space');
entry.at = '0x20';
format('relative');
check(!output.value && write.disabled, 'reject subtraction across address spaces');
click('#copy-close');
previewSite('0x20','0x11',false);
for (const name of ['location','relative','file']) {
    format(name);
    check(!output.value && write.disabled, 'ignore addresses between exported instruction sites for ' + name);
}
click('#copy-close');
entry.at = base;
panes[1].origins = origins;
reportHistory.currentAddress = currentAddress;
report.file_offsets = offsets;
"""
