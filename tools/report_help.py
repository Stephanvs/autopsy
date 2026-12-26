"""Verify offline context help, dialog stacking and keyboard focus."""

FIXTURE = "syntax"

COMMON = r"""
const help = el('help-dialog'), title = el('help-title'), close = el('help-close');
const content = help.querySelector('.content');
function key(key,options={}) {
    return !document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...options}));
}
function show(topic,tip) {
    check(key('F1') && help.open && document.activeElement === close, 'open modal help for ' + topic);
    check(title.textContent === 'Help · ' + topic && help.innerText.includes(tip), 'show the relevant task for ' + topic);
    check(help.scrollWidth <= help.clientWidth && content.scrollWidth <= content.clientWidth &&
          close.getBoundingClientRect().right <= innerWidth && !content.scrollTop, 'fit the viewport for ' + topic);
}
function verify(node,topic,tip) {
    node.focus();
    show(topic,tip);
    check(key('Escape') && !help.open && document.activeElement === node, 'return to ' + topic);
}
"""

CHECKS = COMMON + r"""
const source = one('#source .code'), asm = one('#assembly .code'), queryField = el('query');
check(help.getAttribute('aria-labelledby') === title.id && help.getAttribute('aria-describedby') === 'help-intro' &&
      content.tabIndex === 0 && !help.open, 'name the dialog and make its scrollable content reachable');
source.focus();
for (const options of [{altKey:true},{ctrlKey:true},{shiftKey:true},{metaKey:true},{isComposing:true}]) {
    check(!key('F1',options) && !help.open, 'leave modified keys and composition alone');
}
key('Home');
const selected = one('#source .active'), glyph = CSS.highlights.get('code-cursor'), hash = location.hash;
show('Pseudocode','Alt+M');
check(key('F1',{repeat:true}) && all('dialog[open]').length === 1 && title.textContent === 'Help · Pseudocode',
      'repeating F1 does not stack a second help dialog');
check(!help.querySelector('a,iframe,img,script,form'), 'help has no external content or actions');
close.click();
check(document.activeElement === source && selected && one('#source .active') === selected &&
      CSS.highlights.get('code-cursor') === glyph && location.hash === hash, 'preserve location and keyboard cursor');
verify(asm,'Assembly','Bytes');
verify(one('#assembly a'),'Assembly','Alt+C');
verify(one('#functions .item'),'Functions','J / K');
search('gcd');
queryField.focus();
queryField.setSelectionRange(1,3);
verify(queryField,'Functions','main');
check(queryField.value === 'gcd' && queryField.selectionStart === 1 && queryField.selectionEnd === 3 &&
      all('#functions .item').length === 1, 'keep the list filter, selection and results intact');
search('');
click('#strings');
verify(one('#functions .item'),'String uses','Storage');
click('#imports');
verify(queryField,'Import uses','printf');
click('#names');
click('#find-code');
verify(el('find-text'),'Find in code','Shift+Enter');
check(!el('find-bar').hidden, 'Escape leaves the underlying search open');
click('#find-close');
click('#calls');
verify(el('calls-tree'),'Call tree','Shift+Enter');
check(!el('calls-panel').hidden, 'Escape leaves the underlying tree open');
click('#calls-close');

click('#settings');
const settings = el('settings-dialog'), field = el('settings-query');
field.value = 'motion';
field.dispatchEvent(new Event('input'));
const reduce = el('settings-reduce-motion'), original = reduce.checked;
reduce.click();
verify(reduce,'Settings','assembly font');
check(settings.open && reduce.checked !== original && field.value === 'motion', 'leave the settings draft untouched');
click('#settings-cancel');
click('#commands');
const palette = el('commands-dialog'), searchCommand = el('commands-query');
function command(value) {
    searchCommand.value = value;
    searchCommand.dispatchEvent(new Event('input'));
}
command('calculator');
const option = searchCommand.getAttribute('aria-activedescendant');
verify(searchCommand,'Calculator','~15');
check(palette.open && searchCommand.value === 'calculator' && searchCommand.getAttribute('aria-activedescendant') === option &&
      !el('calculator-dialog').open, 'explain the selected command without running it or losing the choice');
command('no-such-command');
verify(searchCommand,'Commands','Alt+P');
command('calculator');
key('Enter');
verify(el('calculator-expression'),'Calculator','0x');
click('#calculator-close');
for (const [button,topic,tip,exit] of [
    ['address','Go to','+0x10','jump-close'], ['filter-options','Filter options','get*','filter-cancel'],
    ['sort','Sort results','Original order','sort-cancel'], ['share','Copy results','4-6','share-close'],
    ['syntax','Syntax tree','descendants','syntax-close'], ['highlights','Pinned highlights','color','highlights-close'],
    ['copy-code','Copy code','Alt+R','copy-close']
]) {
    el(button).click();
    const modal = one('dialog[open]');
    check(modal?.contains(document.activeElement), 'dialog has focus before help for ' + topic);
    verify(document.activeElement,topic,tip);
    check(modal.open, 'return to the open dialog for ' + topic);
    el(exit).click();
}
key('v',{altKey:true});
verify(el('history-query'),'Visit history','Alt+[');
click('#history-close');
openPrintListing();
verify(el('print-pane'),'Print listing','Selected rows');
click('#print-cancel');
asm.focus();
el('commands').focus();
click('#commands');
command('help for current view');
check(one('#commands-list [aria-selected=true] kbd')?.textContent === 'F1', 'list Help with its shortcut');
key('Enter');
check(help.open && !palette.open && title.textContent === 'Help · Assembly', 'use the last focused pane from Commands');
close.click();
check(document.activeElement === el('commands'), 'return focus to the Commands button');
"""

EXTRA_PROBES = {
    "help-coverage": ("coverage-selected", COMMON + r"""
click('#coverage');
verify(el('close-coverage'),'Project coverage','Unknown bytes');
check(el('coverage-dialog').open, 'return to project coverage');
""", "390,844"),
}
