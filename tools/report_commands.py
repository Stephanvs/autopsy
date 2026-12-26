"""Verify command search, recent actions and panel focus in the offline report."""

CHECKS = r"""
const palette = el('commands-dialog'), field = el('commands-query'), list = el('commands-list');
const source = one('#source .code'), asm = one('#assembly .code');
const resultsFocused = () => document.activeElement.matches('#functions .item, #query');
const split = () => source.offsetHeight && asm.offsetHeight;
const actions = () => all('#commands-list button').filter(button =>
    button.offsetWidth && !button.disabled && button.getAttribute('aria-disabled') !== 'true');
const named = name => actions().find(button => button.textContent.includes(name));
function find(value) {
    field.value = value;
    field.dispatchEvent(new Event('input',{bubbles:true}));
}
function key(key, modifiers={}) {
    document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...modifiers}));
}
const alt = keyName => key(keyName,{altKey:true});
click('#commands');
check(palette.open && document.activeElement === field, 'open and focus command search');
check(palette.scrollWidth <= palette.clientWidth && list.scrollWidth <= list.clientWidth,
    'commands fit within the dialog');
check(named('Browse imports') && named('Sort results') && !named('Project coverage'),
    'offer actions available in this export');
find('NoSuchCommandHere');
key('ArrowDown');
key('Enter');
check(!actions().length && palette.open && split(), 'empty command search cannot run a stale action');
click('#commands-close');
check(!palette.open && split(), 'close without running a command');
alt('p');
check(palette.open && !field.value && document.activeElement === field, 'Alt+P opens a fresh search');
find('oNlY');
check(actions().length === 2 && named('Show assembly only') && named('Show pseudocode only'),
    'case-insensitive layout search');
const secondIsAssembly = actions()[1] === named('Show assembly only');
key('ArrowDown');
key('Enter');
check(!palette.open && (secondIsAssembly ? !source.offsetHeight && asm.offsetHeight :
    source.offsetHeight && !asm.offsetHeight), 'down and enter execute the second matching action');
alt('1');
check(resultsFocused(), 'Alt+1 focuses results');
key('F6');
check(document.activeElement === (secondIsAssembly ? asm : source), 'skip a hidden panel');
key('F6',{shiftKey:true});
check(resultsFocused(), 'reverse past a hidden panel');
alt(secondIsAssembly ? '2' : '3');
check(split() && document.activeElement === (secondIsAssembly ? source : asm),
    'numbered shortcut reveals and focuses a hidden panel');
alt('p');
find('only');
const firstIsAssembly = actions()[0] === named('Show assembly only');
key('ArrowDown');
key('ArrowUp');
key('Enter');
check(!palette.open && (firstIsAssembly ? !source.offsetHeight && asm.offsetHeight :
    source.offsetHeight && !asm.offsetHeight), 'up returns to the first match');
alt('p');
find('split');
named('Show split view').click();
check(!palette.open && split(), 'click a command to restore split view');
alt('2');
check(document.activeElement === source, 'Alt+2 focuses pseudocode');
key('F6');
check(document.activeElement === asm, 'F6 advances to assembly');
key('F6');
check(resultsFocused(), 'F6 wraps to results');
key('F6',{shiftKey:true});
check(document.activeElement === asm, 'Shift+F6 wraps back to assembly');
alt('1');
alt('3');
check(document.activeElement === asm, 'Alt+3 focuses assembly');
alt('4');
check(resultsFocused(), 'return to last panel');
alt('4');
check(document.activeElement === asm, 'alternate between last two panels');
const initialSize = getComputedStyle(asm).fontSize;
alt('=');
check(getComputedStyle(asm).fontSize !== initialSize, 'zoom the focused panel');
alt('0');
check(document.activeElement === asm && getComputedStyle(asm).fontSize === initialSize,
    'Alt+0 remains reserved for zoom reset');
key('?');
find('larger text');
check(named('Larger text')?.querySelector('kbd').textContent === 'Alt+=', 'list shortcut and command together');
key('Enter');
check(getComputedStyle(asm).fontSize !== initialSize, 'palette shares the shortcut action');
alt('0');
alt('p');
find('settings');
key('Enter');
check(!palette.open && el('settings-dialog').open, 'run another dialog from the palette');
alt('p');
alt('1');
key('F6');
check(!palette.open && document.activeElement === el('settings-query'), 'respect other modal dialogs');
click('#settings-cancel');
alt('p');
check(actions()[0] === named('Settings'), 'most recent available command is first');
key('Enter');
check(!palette.open && el('settings-dialog').open, 'repeat the most recent action');
click('#settings-cancel');
alt('p');
find('browse imports');
named('Browse imports').click();
check(!palette.open && el('imports').getAttribute('aria-pressed') === 'true', 'switch result lists');
alt('p');
find('browse functions');
key('Enter');
check(!palette.open && el('names').getAttribute('aria-pressed') === 'true' &&
    el('name').textContent === 'gcd' && all('.item').length === 11, 'return to the same function and results');
"""
