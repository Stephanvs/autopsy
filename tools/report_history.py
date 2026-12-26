"""Verify report-local visit history, including selections with unchanged URLs."""

FIXTURE = "syntax"

CHECKS = r"""
const dialog = el('history-dialog'), field = el('history-query'), list = el('history-list');
const visits = () => all('#history-list [data-visit]');
const here = () => one('#history-list [aria-current=location]');
const showHistory = () => press('v',true);
const closeHistory = () => click('#history-close');
const percent = () => all('#source .Punctuation').find(node => node.textContent === '%');
const compare = () => all('#assembly .Keyword').find(node => node.textContent === 'CMP');
function filterHistory(value) {
    field.value = value;
    field.dispatchEvent(new Event('input'));
}
function chooseScope(value) {
    el('history-scope').value = value;
    el('history-scope').dispatchEvent(new Event('change'));
}
function fits() {
    return dialog.scrollWidth <= dialog.clientWidth && list.scrollWidth <= list.clientWidth &&
        el('history-clear').getBoundingClientRect().bottom <= innerHeight;
}
showHistory();
check(dialog.open && document.activeElement === field && fits(), 'open a keyboard-accessible history list');
check(visits().length === 1 && here().querySelector('b').textContent === 'gcd' &&
    here().querySelector('code').textContent === '0x1001f40' &&
    all('#history-dialog .history-controls button:disabled').length === 4, 'only the initial location is available');
closeHistory();
const initial = location.hash;
percent().click();
percent().click();
compare().click();
showHistory();
check(visits().length === 3 && here().textContent.includes('CMP') && el('history-previous').disabled &&
    !el('history-back').disabled, 'record independent selections and suppress consecutive duplicates');
filterHistory('0X1001F55');
check(visits().length === 1 && list.textContent.includes('Pseudocode line') && list.textContent.includes('%'),
    'find a source selection by address');
filterHistory('missing');
check(!visits().length && list.textContent.includes('No matching'), 'an empty search clears the old results');
closeHistory();
click('#sync');
click('#source .fold');
check(percent().closest('.row').hidden, 'the selected code can be folded');
click('[data-layout=assembly]');
press('[',true);
check(location.hash === initial && !el('source').hidden && percent().closest('.row').offsetHeight &&
    percent().closest('.row').classList.contains('active') && !one('#assembly .active') &&
    reportHistory.currentAddress() === '0x1001f55', 'restore a folded, hidden line with synchronization off');
click('#sync');
press(']',true);
check(one('#assembly .active').textContent.includes('CMP') && one('#source .active').textContent.includes('while'),
    'forward restores a synchronized assembly selection on the same URL');
click('#source [data-bracket]');
await navigate(() => click('#next'));
click('#assembly .Keyword');
await navigate(() => press(',',true));
check(el('name').textContent === 'gcd' && one('.picked') && one('.partner'), 'previous function restores bracket pair');
await navigate(() => press('.',true));
check(el('name').textContent === 'classify' && !one('.active'), 'next function restores its entry');
showHistory();
check(visits().length === 6 && here() === visits()[4] && !el('history-forward').disabled &&
    el('history-next').disabled && fits(), 'function steps leave the recorded visits intact');
filterHistory('pseudocode line');
field.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown'}));
check(document.activeElement === visits()[0], 'focus first filtered visit');
await navigate(() => visits()[0].click());
check(!dialog.open && reportHistory.currentAddress() === '0x1001f55' &&
    one('#assembly .active').textContent.includes('DIV'), 'jump directly to a filtered selection');
click('#source .local');
showHistory();
check(visits().length === 3 && el('history-forward').disabled && el('history-next').disabled &&
    !list.textContent.includes('classify'), 'a fresh selection discards forward visits');
closeHistory();
click('#syntax');
el('syntax-query').value = 'Binary %';
el('syntax-query').dispatchEvent(new Event('input'));
click('#syntax-source');
compare().click();
press('[',true);
check(percent().classList.contains('marked') && el('status').textContent === '0x1001f55',
    'restore a precise syntax tree jump');
await navigate(() => {
    el('marks').selectedIndex = 1;
    el('marks').dispatchEvent(new Event('change'));
});
const bookmark = location.hash;
click('#strings');
search('%s%s');
await navigate(() => click('.use'));
const operand = location.hash;
showHistory();
check(here().textContent.includes('"%s%s"') && list.textContent.includes('Arithmetic / Remainder'),
    'include operand and bookmark labels');
await navigate(() => click('#history-back'));
check(location.hash === bookmark && one('#assembly .active').dataset.note === 'Arithmetic / Remainder',
    'revisit a bookmark at its instruction');
await navigate(() => press(']',true));
check(location.hash === operand && one('#assembly .active .marked').textContent === '"%s%s"',
    'restore the exact string operand');
await navigate(() => history.back());
showHistory();
check(location.hash === bookmark && here() === visits().at(-1) && here().textContent.includes('Remainder'),
    'ordinary browser navigation creates a fresh visit');
const length = history.length;
click('#history-clear');
check(!visits().length && el('history-clear').disabled && el('history-back').disabled &&
    el('history-forward').disabled && list.textContent.includes('No visits'), 'clear the entire report list');
closeHistory();
check(location.hash === bookmark && history.length === length && reportHistory.currentAddress() === '0x1001f55' &&
    one('#assembly .active').textContent.includes('DIV'), 'clearing preserves browser history and current selection');
await navigate(() => history.forward());
check(location.hash === operand, 'browser forward remains usable');
click('#sync');
const tokens = all('#assembly .Keyword').slice(0,2);
for (let i=0; i<501; i++) tokens[i%2].click();
showHistory();
check(visits().length === 50 && here() === visits()[49] && fits() &&
    one('#history-dialog .paging').textContent.includes('451–500 / 500'), 'bound visits and open on the current page');
click('#history-dialog .paging button:first-child');
check(visits()[0].dataset.visit === '400' && !here(), 'browse older pages without moving the cursor');
filterHistory('Function entry');
check(!visits().length, 'filter across the entire retained history');
click('#history-clear');
chooseScope('source');
check(!visits().length && el('history-clear').disabled && fits(), 'clear every scope together');
closeHistory();
await navigate(() => { location.hash = '#0x1001f40'; });
percent().click();
compare().click();
click('#source [data-bracket]');
showHistory();
check(el('history-scope').value === 'source' && visits().length === 3 && !list.textContent.includes('CMP') &&
    here().textContent.includes('Pseudocode'), 'a pane keeps its own selections and common jumps');
click('#history-back');
check(percent().closest('.row').classList.contains('active') && reportHistory.currentAddress() === '0x1001f55',
    'skip assembly visits while stepping through pseudocode');
showHistory();
chooseScope('assembly');
check(visits().length === 2 && here().textContent.includes('CMP') && !list.textContent.includes('Pseudocode') &&
    reportHistory.currentAddress() === '0x1001f55', 'changing scope preserves the actual address and other cursor');
click('#history-back');
check(!one('.active'), 'step back to the common function entry');
click('#assembly .Keyword');
showHistory();
check(el('history-scope').value === 'assembly' && el('history-forward').disabled &&
    !list.textContent.includes('CMP'), 'branch only in the selected code pane');
chooseScope('source');
check(here().textContent.includes('%') && !el('history-forward').disabled, 'preserve the other forward branch');
click('#history-forward');
check(one('.picked') && one('.partner'), 'replay the retained source selection');
showHistory();
chooseScope('shared');
check(list.textContent.includes('Pseudocode') && list.textContent.includes('Assembly'), 'return to combined visits');
closeHistory();
compare().click();
showHistory();
check(el('history-scope').value === 'shared' && here().textContent.includes('CMP') && fits(),
    'shared mode stays selected across panes');
closeHistory();
"""
