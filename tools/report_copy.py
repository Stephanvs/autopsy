"""Exercise code copy and full screen with a private clipboard and a mock display."""

CHECKS = r"""
const written = [];
let denied = false;
Object.defineProperty(navigator,'clipboard',{value:{writeText: async text => {
    if (denied) throw Error('Clipboard unavailable');
    written.push(text);
}}});
const dialog = el('copy-dialog'), mode = el('copy-format'), output = el('copy-output');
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
    return dialog.scrollWidth <= dialog.clientWidth && output.getBoundingClientRect().right <= innerWidth &&
        one('.tools').scrollWidth <= one('.tools').clientWidth;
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
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'main').listing.at; });
click('#copy-code');
format('bare');
check(output.value.includes('CALL gcd') && output.value.includes('LEA RDI,[place_10009ce]') &&
    !output.value.includes('classify:') && !output.value.includes(';') && fits(),
    'exclude referenced strings and trailing comments from instructions');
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
"""
