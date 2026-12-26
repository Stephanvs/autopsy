"""Verify keyboard navigation and minimum scrolling in a standalone report."""

CHECKS = r"""
const code = one('#source .code'), asm = one('#assembly .code'), selection = window.getSelection();
const at = n => one('#source .row[data-line="' + n + '"]');
const position = () => Number(one('#source .active')?.dataset.line);
const character = () => Array.from(CSS.highlights.get('code-cursor') ?? [])[0];
function key(key,options={},target=document.activeElement) {
    return !target.dispatchEvent(new KeyboardEvent('keydown',{key,...options,bubbles:true,cancelable:true}));
}
function within(target,box=code) {
    const r = target.getBoundingClientRect(), b = box.getBoundingClientRect();
    return r.left >= b.left && r.right <= b.left+box.clientWidth && r.top >= b.top && r.bottom <= b.top+box.clientHeight;
}
const original = entries[0].source.Recovered.text.text;
const ctrl = {ctrlKey:true};
press('2',true);
check(document.activeElement === code && key('ArrowDown') && position() === 1,
    'start at the first visible line of the focused pane');
const top = code.scrollTop;
key('ArrowDown');
check(position() === 2 && document.activeElement === code && code.scrollTop === top &&
    all('#assembly .active').some(row => row.textContent.includes('CMP')), 'sync a visible line without moving the view');
key('End');
check(character().toString() === '{' && within(character()), 'jump to the last character of a code line');
key('Home');
check(character().toString() === at(2).textContent[0] && el('status').textContent.startsWith('Line 2 · Column 1'),
    'return to the start of the actual text without counting the fold control or gutter');
at(2).querySelector('.fold').click();
key('ArrowDown');
check(position() === 7 && at(3).hidden, 'skip a closed loop going down');
key('ArrowUp');
check(position() === 2 && at(3).hidden, 'return to the folded opener going up');
key('End',ctrl);
check(position() === 8 && at(3).hidden && within(character()), 'jump to the last line without changing the fold');
key('Home',ctrl);
check(position() === 1 && within(character()) && !key('ArrowDown',{shiftKey:true}) &&
    !key('ArrowLeft',ctrl), 'leave modified selection and word keys to the browser');
check(key('a',ctrl) && code.contains(selection.anchorNode) && code.contains(selection.focusNode) &&
    selection.toString().includes('while') && !selection.toString().includes('a % b'),
    'select all displayed source text without the other pane or hidden lines');
const chosen = selection.toString();
check(!key('ArrowDown') && !key('c',ctrl) && selection.toString() === chosen && document.activeElement === code,
    'preserve an existing text selection and its native shortcuts');
selection.removeAllRanges();
at(2).querySelector('.fold').click();
check(key('a',{metaKey:true}) && selection.toString().trimEnd() === original.trimEnd(),
    'Cmd+A selects the fully expanded source');
selection.removeAllRanges();
press('Escape');
check(!character() && !one('.active'), 'clearing a selection also clears the keyboard cursor');
press('3',true);
key('Home',ctrl);
key('ArrowDown');
check(document.activeElement === asm && one('#assembly .active').dataset.line === '2', 'move in the assembly pane');
key('a',ctrl);
check(selection.toString().includes('MOV RBP,RSP') && !selection.toString().includes('4889e5') &&
    !selection.toString().includes('a % b'), 'assembly page selection respects hidden bytes');
selection.removeAllRanges();
const link = one('#assembly a');
link.focus();
check(!key('ArrowDown') && document.activeElement === link && !key('a',ctrl,el('query')),
    'do not intercept links or the filter box');
click('#sync');
panes[0] = pane('source',{text:'x🦀e\u0301z\na\nabcde\n\n'+ 'b'.repeat(260),spans:[]},'');
code.focus();
key('Home',ctrl);
key('ArrowRight');
check(character().toString() === '🦀' && selection.isCollapsed, 'move one Unicode character at a time');
key('ArrowRight');
check(character().toString() === 'e\u0301', 'keep a combining mark with its base');
key('ArrowDown');
check(position() === 2 && character().toString() === 'a', 'clamp to a shorter line');
key('ArrowDown');
check(position() === 3 && character().toString() === 'c', 'restore the intended column on a longer line');
key('ArrowLeft');
check(character().toString() === 'b', 'step left');
key('ArrowDown');
check(position() === 4 && !character(), 'allow an empty line');
key('End',ctrl);
check(position() === 5 && code.scrollLeft > 0 && within(character()), 'scroll just enough to expose a distant character');
const left = code.scrollLeft, y = code.scrollTop;
key('ArrowLeft');
check(code.scrollLeft === left && code.scrollTop === y, 'leave a fully visible character in place');
key('Home');
check(code.scrollLeft < left && within(character()), 'expose the first column without moving the entire document');

const long = Array.from({length:810},(_,n) => 'row ' + (n+1)).join('\n');
panes[0] = pane('source',{text:long,spans:[]},'');
key('Home',ctrl);
key('PageDown');
const page = position();
check(page > 1 && page < 400 && within(character()), 'advance by the visible pane height');
key('PageUp');
check(position() === 1, 'reverse a screen step');
code.scrollTop = 216;
const start = code.scrollTop;
key('ArrowDown',ctrl);
const bottom = position();
check(bottom > page && within(character()) && code.scrollTop === start, 'jump to the lower visible edge');
key('ArrowUp',ctrl);
check(position() > 1 && position() < bottom && within(character()) && code.scrollTop === start,
    'jump to the upper visible edge without scrolling');
at(400).click();
key('ArrowDown');
check(position() === 401 && panes[0].start === 400 && document.activeElement === code && within(character()),
    'cross a rendered page boundary and retain keyboard focus');
key('a',ctrl);
check(selection.toString().startsWith('row 401') && selection.toString().trimEnd().endsWith('row 800'),
    'select exactly the rendered page');
selection.removeAllRanges();
key('ArrowUp');
check(position() === 400 && panes[0].start === 0 && within(character()), 'return to the previous rendered page');
key('End',ctrl);
check(position() === 810 && within(character()), 'reach the last row of the final partial page');
key('ArrowDown');
check(position() === 810 && document.activeElement === code, 'clamp at the listing end');
const folded = ['if (ok) {',...Array(401).fill('  work();'),'}','next();'].join('\n');
panes[0] = pane('source',{text:folded,spans:[]},'');
key('Home',ctrl);
at(1).querySelector('.fold').click();
key('ArrowDown');
check(position() === 404 && at(401).hidden && at(403).hidden && within(character()),
    'skip a closed span across a page boundary');
key('ArrowUp');
check(position() === 1 && at(2).hidden && document.activeElement === code,
    'return to the closed opener without expanding the intervening page');
render(panes[0],401);
check(!at(402).hidden && !panes[0].folds.get(0).closed, 'an explicit jump into the folded code reveals it');
panes[0] = pane('source',undefined,'Unavailable');
check(!key('ArrowDown') && !key('a',ctrl), 'leave empty pane shortcuts alone');
"""
